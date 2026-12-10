package io.termoose.isolatedbridge;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Message;
import android.os.Messenger;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/**
 * One-shot Termux bridge entry point. The companion app initiates Termux's
 * permission-protected RunCommandService and supplies a short-lived capability.
 */
public final class TermuxPingReceiver extends BroadcastReceiver {
    public static final String ACTION_PING = "io.termoose.isolatedbridge.PING";
    public static final String ACTION_PROBE_RESULT = "io.termoose.isolatedbridge.PROBE_RESULT";
    public static final String EXTRA_REQUEST_TOKEN = "io.termoose.isolatedbridge.REQUEST_TOKEN";
    private static final String TERMUX_PACKAGE = "com.termux";
    private static final long TIMEOUT_SECONDS = 3;

    @Override
    public void onReceive(Context context, Intent intent) {
        Bundle extras = intent == null ? null : intent.getExtras();
        if (!isOrderedBroadcast() || intent == null || !ACTION_PING.equals(intent.getAction())
                || extras == null || extras.size() != 1
                || !extras.containsKey(EXTRA_REQUEST_TOKEN)) {
            reject(context, "rejected_request");
            return;
        }

        // Android may withhold sender identity for shell-originated broadcasts.
        // In that case the one-use token proves this request was initiated by our
        // foreground companion app through Termux's permission-protected service.
        final int senderUid = Build.VERSION.SDK_INT >= 34
                ? getSentFromUid() : Process.INVALID_UID;
        if (senderUid > 0) {
            String senderRejection = termuxUidRejection(context, senderUid);
            if (senderRejection != null) {
                reject(context, senderRejection);
                return;
            }
        }

        String requestToken = extras.getString(EXTRA_REQUEST_TOKEN);
        if (!BridgeRequestRegistry.consume(requestToken)) {
            reject(context, "request_token_invalid_or_expired");
            return;
        }

        final PendingResult pending = goAsync();
        new Thread(() -> performPing(context, pending, senderUid),
                "termoose-isolated-ping").start();
    }

    /**
     * When Android exposes a positive sender UID, require it to belong to the
     * Termux shared-UID group in the same Android user. Official Termux add-ons
     * share this UID, so package count alone is not a rejection criterion.
     */
    private static String termuxUidRejection(Context context, int uid) {
        if (uid == Process.SHELL_UID || uid == Process.ROOT_UID) {
            return "sender_privileged_uid";
        }
        if (!UserHandle.getUserHandleForUid(uid).equals(Process.myUserHandle())) {
            return "sender_user_mismatch";
        }

        final String[] packages;
        try {
            packages = context.getPackageManager().getPackagesForUid(uid);
        } catch (RuntimeException exception) {
            return "sender_package_lookup_failed";
        }
        if (packages == null || packages.length == 0) {
            return "sender_uid_unmapped";
        }
        for (String packageName : packages) {
            if (TERMUX_PACKAGE.equals(packageName)) {
                return null;
            }
        }
        return "sender_package_mismatch";
    }

    private static void performPing(Context context, PendingResult pending, int senderUid) {
        HandlerThread callbackThread = null;
        ServiceConnection connection = null;
        Context appContext = context.getApplicationContext();
        boolean bound = false;
        String stage = "prepare_callbacks";
        try {
            callbackThread = new HandlerThread("termoose-isolated-reply");
            callbackThread.start();
            CountDownLatch connected = new CountDownLatch(1);
            CountDownLatch completed = new CountDownLatch(1);
            AtomicReference<Messenger> target = new AtomicReference<>();
            AtomicReference<Bundle> reply = new AtomicReference<>();
            AtomicReference<Boolean> disconnected = new AtomicReference<>(false);

            stage = "create_callback_handler";
            Handler callbackHandler = new Handler(callbackThread.getLooper()) {
            @Override
            public void handleMessage(Message message) {
                if (message.what == IsolatedProbeService.MSG_PING_RESULT) {
                    reply.set(message.getData());
                    completed.countDown();
                }
            }
            };
            stage = "create_reply_messenger";
            Messenger replyTo = new Messenger(callbackHandler);
            stage = "create_service_connection";
            connection = new ServiceConnection() {
            @Override
            public void onServiceConnected(ComponentName name, IBinder binder) {
                target.set(new Messenger(binder));
                connected.countDown();
            }

            @Override
            public void onServiceDisconnected(ComponentName name) {
                disconnected.set(true);
                connected.countDown();
                completed.countDown();
            }

            @Override
            public void onBindingDied(ComponentName name) {
                disconnected.set(true);
                connected.countDown();
                completed.countDown();
            }

            @Override
            public void onNullBinding(ComponentName name) {
                disconnected.set(true);
                connected.countDown();
                completed.countDown();
            }
        };

            stage = "create_service_intent";
            Intent serviceIntent = new Intent(appContext, IsolatedProbeService.class);
            stage = "bind_service";
            // BroadcastReceiver contexts prohibit service binding. Use the process-wide
            // application context even though this work continues after goAsync().
            bound = appContext.bindService(serviceIntent, connection, Context.BIND_AUTO_CREATE);
            stage = "await_bind";
            if (!bound) {
                fail(context, pending, "isolated_service_bind_rejected");
                return;
            }
            if (!connected.await(TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                fail(context, pending, "isolated_service_bind_timeout");
                return;
            }
            if (disconnected.get()) {
                fail(context, pending, "isolated_service_disconnected_before_ping");
                return;
            }
            if (target.get() == null) {
                fail(context, pending, "isolated_service_null_binder");
                return;
            }

            stage = "send_ping";
            Message request = Message.obtain(null, IsolatedProbeService.MSG_PING);
            request.replyTo = replyTo;
            target.get().send(request);

            stage = "await_ping_reply";
            if (!completed.await(TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                fail(context, pending, "isolated_service_ping_timeout");
                return;
            }
            if (disconnected.get()) {
                fail(context, pending, "isolated_service_disconnected_during_ping");
                return;
            }
            if (reply.get() == null) {
                fail(context, pending, "isolated_service_empty_reply");
                return;
            }

            stage = "validate_identity";
            Bundle isolated = reply.get();
            int isolatedUid = isolated.getInt("isolated_uid", -1);
            int isolatedPid = isolated.getInt("isolated_pid", -1);
            int protocolVersion = isolated.getInt("protocol_version", 0);
            int hostUid = Process.myUid();
            if (isolatedUid < 99000 || isolatedUid > 99999
                    || isolatedUid == senderUid || isolatedUid == hostUid
                    || isolatedPid <= 0 || protocolVersion != 1) {
                fail(context, pending, "isolated_identity_check_failed");
                return;
            }

            Bundle result = new Bundle();
            result.putInt("sender_uid", senderUid);
            result.putBoolean("sender_uid_available", senderUid > 0);
            result.putInt("host_uid", hostUid);
            result.putInt("isolated_uid", isolatedUid);
            result.putInt("isolated_pid", isolatedPid);
            result.putInt("protocol_version", protocolVersion);
            result.putBoolean("uid_is_distinct", true);
            result.putBoolean("uid_is_android_isolated_range", true);
            pending.setResultCode(0);
            pending.setResultData("isolated_ping_ok");
            pending.setResultExtras(result);
            notifyProbeResult(context, "isolated_ping_ok", isolatedUid, isolatedPid);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            fail(context, pending, "isolated_ping_interrupted");
        } catch (SecurityException exception) {
            fail(context, pending, "isolated_service_" + stage + "_security_exception");
        } catch (RemoteException exception) {
            fail(context, pending, "isolated_service_" + stage + "_ipc_error");
        } catch (RuntimeException exception) {
            // Expose only the exception class, never its message or stack trace.
            // This distinguishes framework failures without leaking device details.
            String exceptionType = exception.getClass().getSimpleName();
            fail(context, pending, "isolated_service_" + stage + "_runtime_exception_"
                    + (exceptionType.isEmpty() ? "unknown" : exceptionType));
        } finally {
            if (bound && connection != null) {
                try {
                    appContext.unbindService(connection);
                } catch (IllegalArgumentException ignored) {
                    // The system may already have removed the connection.
                }
            }
            if (callbackThread != null) {
                callbackThread.quitSafely();
            }
            pending.finish();
        }
    }

    private void reject(Context context, String reason) {
        if (isOrderedBroadcast()) {
            setResultCode(1);
            setResultData(reason);
            setResultExtras(null);
        }
        notifyProbeResult(context, reason, -1, -1);
    }

    private static void fail(Context context, PendingResult pending, String reason) {
        pending.setResultCode(1);
        pending.setResultData(reason);
        pending.setResultExtras(null);
        notifyProbeResult(context, reason, -1, -1);
    }

    private static void notifyProbeResult(Context context, String status, int uid, int pid) {
        if (context == null) {
            return;
        }
        Intent result = new Intent(ACTION_PROBE_RESULT);
        result.setPackage(context.getPackageName());
        result.putExtra("status", status);
        if (uid >= 0) {
            result.putExtra("isolated_uid", uid);
            result.putExtra("isolated_pid", pid);
        }
        context.sendBroadcast(result);
    }
}
