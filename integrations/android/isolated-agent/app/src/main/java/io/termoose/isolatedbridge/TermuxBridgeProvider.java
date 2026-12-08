package io.termoose.isolatedbridge;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Binder;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Message;
import android.os.Messenger;
import android.os.Process;
import android.os.RemoteException;
import android.os.UserHandle;

import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class TermuxBridgeProvider extends ContentProvider {
    private static final String TERMUX_PACKAGE = "com.termux";
    private static final long PING_TIMEOUT_SECONDS = 5;

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public Bundle call(String method, String arg, Bundle extras) {
        final int callerUid = Binder.getCallingUid();
        enforceTermuxCaller(callerUid);
        if (!"ping".equals(method)) {
            throw new IllegalArgumentException("unsupported bridge method");
        }
        return ping(callerUid);
    }

    private void enforceTermuxCaller(int callerUid) {
        if (callerUid <= 0 || !UserHandle.getUserHandleForUid(callerUid).equals(Process.myUserHandle())
                || callerUid == Process.SHELL_UID || callerUid == Process.ROOT_UID) {
            throw new SecurityException("caller UID is not an allowed Termux app UID");
        }
        Context context = getContext();
        if (context == null) {
            throw new SecurityException("provider context is unavailable");
        }
        PackageManager packageManager = context.getPackageManager();
        String[] packages = packageManager.getPackagesForUid(callerUid);
        if (packages == null || packages.length != 1 || !Arrays.asList(packages).contains(TERMUX_PACKAGE)) {
            throw new SecurityException("caller UID is not owned by com.termux");
        }
    }

    private Bundle ping(int callerUid) {
        Context context = getContext();
        if (context == null) {
            throw new IllegalStateException("provider context is unavailable");
        }

        HandlerThread callbackThread = new HandlerThread("termux-bridge-ping");
        callbackThread.start();
        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<Bundle> replyBundle = new AtomicReference<>();
        AtomicReference<RuntimeException> failure = new AtomicReference<>();

        Handler callbackHandler = new Handler(callbackThread.getLooper()) {
            @Override
            public void handleMessage(Message message) {
                if (message.what == IsolatedProbeService.MSG_PING_RESULT) {
                    replyBundle.set(message.getData());
                    completed.countDown();
                }
            }
        };
        Messenger replyMessenger = new Messenger(callbackHandler);
        AtomicReference<Messenger> serviceMessenger = new AtomicReference<>();
        CountDownLatch connected = new CountDownLatch(1);

        ServiceConnection connection = new ServiceConnection() {
            @Override
            public void onServiceConnected(ComponentName name, IBinder binder) {
                serviceMessenger.set(new Messenger(binder));
                connected.countDown();
            }

            @Override
            public void onServiceDisconnected(ComponentName name) {
                failure.compareAndSet(null, new IllegalStateException("isolated service disconnected"));
                connected.countDown();
                completed.countDown();
            }
        };

        boolean bound = false;
        try {
            Intent intent = new Intent(context, IsolatedProbeService.class);
            bound = context.bindService(intent, connection, Context.BIND_AUTO_CREATE);
            if (!bound) {
                throw new IllegalStateException("could not bind isolated service");
            }
            if (!connected.await(PING_TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                throw new IllegalStateException("isolated service bind timed out");
            }
            Messenger target = serviceMessenger.get();
            if (target == null) {
                throw new IllegalStateException("isolated service binder is unavailable");
            }
            Message request = Message.obtain(null, IsolatedProbeService.MSG_PING);
            request.replyTo = replyMessenger;
            target.send(request);

            if (!completed.await(PING_TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                throw new IllegalStateException("isolated service ping timed out");
            }
            if (failure.get() != null) {
                throw failure.get();
            }
            Bundle isolated = replyBundle.get();
            if (isolated == null) {
                throw new IllegalStateException("isolated service returned no response");
            }

            int isolatedUid = isolated.getInt("isolated_uid", -1);
            Bundle result = new Bundle();
            result.putInt("caller_uid", callerUid);
            result.putInt("host_uid", Process.myUid());
            result.putInt("isolated_uid", isolatedUid);
            result.putInt("isolated_pid", isolated.getInt("isolated_pid", -1));
            result.putInt("protocol_version", isolated.getInt("protocol_version", 0));
            result.putBoolean("uid_is_distinct", isolatedUid >= 0
                    && isolatedUid != callerUid && isolatedUid != Process.myUid());
            result.putBoolean("uid_is_android_isolated_range",
                    isolatedUid >= 99000 && isolatedUid <= 99999);
            return result;
        } catch (InterruptedException exc) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("isolated service ping interrupted", exc);
        } catch (RemoteException exc) {
            throw new IllegalStateException("isolated service IPC failed", exc);
        } finally {
            if (bound) {
                context.unbindService(connection);
            }
            callbackThread.quitSafely();
        }
    }

    @Override
    public Cursor query(Uri uri, String[] projection, String selection,
                        String[] selectionArgs, String sortOrder) {
        throw new UnsupportedOperationException("query is not exposed");
    }

    @Override
    public String getType(Uri uri) {
        return null;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        throw new UnsupportedOperationException("insert is not exposed");
    }

    @Override
    public int delete(Uri uri, String selection, String[] selectionArgs) {
        throw new UnsupportedOperationException("delete is not exposed");
    }

    @Override
    public int update(Uri uri, ContentValues values, String selection,
                      String[] selectionArgs) {
        throw new UnsupportedOperationException("update is not exposed");
    }
}
