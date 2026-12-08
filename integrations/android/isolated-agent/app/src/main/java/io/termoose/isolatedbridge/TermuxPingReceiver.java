package io.termoose.isolatedbridge;

import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.PackageManager;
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
 * Explicit, ordered-broadcast entry point for Termux. Android 14's sender UID
 * is checked before the receiver binds the app-private isolated probe service.
 */
public final class TermuxPingReceiver extends BroadcastReceiver {
    public static final String ACTION_PING = "io.termoose.isolatedbridge.PING";
    private static final String TERMUX_PACKAGE = "com.termux";
    private static final long TIMEOUT_SECONDS = 3;

    @Override
    public void onReceive(Context context, Intent intent) {
        if (Build.VERSION.SDK_INT < 34 || !isOrderedBroadcast()
                || intent == null || !ACTION_PING.equals(intent.getAction())
                || (intent.getExtras() != null && !intent.getExtras().isEmpty())) {
            setResultCode(1);
            setResultData("rejected_request");
            return;
        }

        // Must be captured during onReceive, before work moves to another thread.
        final int senderUid = getSentFromUid();
        final String senderRejection = termuxUidRejection(context, senderUid);
        if (senderRejection != null) {
            setResultCode(1);
            setResultData(senderRejection);
            return;
        }

        final PendingResult pending = goAsync();
        new Thread(() -> performPing(context, pending, senderUid),
                "termoose-isolated-ping").start();
    }

    /**
     * Return a finite, non-sensitive rejection code; never disclose the raw UID
     * or package list through the broadcast result.
     */
    private static String termuxUidRejection(Context context, int uid) {
        if (uid <= 0) {
            return "sender_uid_unavailable";
        }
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
        if (packages.length != 1) {
            return "sender_uid_shared";
        }
        if (!TERMUX_PACKAGE.equals(packages[0])) {
            return "sender_package_mismatch";
        }
        return null;
    }

    private static void performPing(Context context, PendingResult pending, int senderUid) {
        HandlerThread callbackThread = new HandlerThread("termoose-isolated-reply");
        callbackThread.start();
        CountDownLatch connected = new CountDownLatch(1);
        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<Messenger> target = new AtomicReference<>();
        AtomicReference<Bundle> reply = new AtomicReference<>();
        AtomicReference<Boolean> disconnected = new AtomicReference<>(false);

        Handler callbackHandler = new Handler(callbackThread.getLooper()) {
            @Override
            public void handleMessage(Message message) {
                if (message.what == IsolatedProbeService.MSG_PING_RESULT) {
                    reply.set(message.getData());
                    completed.countDown();
                }
            }
        };
        Messenger replyTo = new Messenger(callbackHandler);
        ServiceConnection connection = new ServiceConnection() {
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

        boolean bound = false;
        try {
            Intent serviceIntent = new Intent(context, IsolatedProbeService.class);
            bound = context.bindService(serviceIntent, connection, Context.BIND_AUTO_CREATE);
            if (!bound || !connected.await(TIMEOUT_SECONDS, TimeUnit.SECONDS)
                    || target.get() == null || disconnected.get()) {
                throw new IllegalStateException("isolated_service_unavailable");
            }

            Message request = Message.obtain(null, IsolatedProbeService.MSG_PING);
            request.replyTo = replyTo;
            target.get().send(request);
            if (!completed.await(TIMEOUT_SECONDS, TimeUnit.SECONDS)
                    || reply.get() == null || disconnected.get()) {
                throw new IllegalStateException("isolated_service_timeout");
            }

            Bundle isolated = reply.get();
            int isolatedUid = isolated.getInt("isolated_uid", -1);
            int isolatedPid = isolated.getInt("isolated_pid", -1);
            int protocolVersion = isolated.getInt("protocol_version", 0);
            int hostUid = Process.myUid();
            if (isolatedUid < 99000 || isolatedUid > 99999
                    || isolatedUid == senderUid || isolatedUid == hostUid
                    || isolatedPid <= 0 || protocolVersion != 1) {
                throw new IllegalStateException("isolated_identity_check_failed");
            }

            Bundle result = new Bundle();
            result.putInt("sender_uid", senderUid);
            result.putInt("host_uid", hostUid);
            result.putInt("isolated_uid", isolatedUid);
            result.putInt("isolated_pid", isolatedPid);
            result.putInt("protocol_version", protocolVersion);
            result.putBoolean("uid_is_distinct", true);
            result.putBoolean("uid_is_android_isolated_range", true);
            pending.setResultCode(0);
            pending.setResultData("isolated_ping_ok");
            pending.setResultExtras(result);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            fail(pending, "isolated_ping_interrupted");
        } catch (RemoteException | RuntimeException exception) {
            fail(pending, "isolated_ping_failed");
        } finally {
            if (bound) {
                try {
                    context.unbindService(connection);
                } catch (IllegalArgumentException ignored) {
                    // The system may already have removed the connection.
                }
            }
            callbackThread.quitSafely();
            pending.finish();
        }
    }

    private static void fail(PendingResult pending, String reason) {
        pending.setResultCode(1);
        pending.setResultData(reason);
        pending.setResultExtras(null);
    }
}
