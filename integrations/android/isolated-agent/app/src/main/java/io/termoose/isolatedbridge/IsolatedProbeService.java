package io.termoose.isolatedbridge;

import android.app.Service;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.Process;
import android.os.RemoteException;

public final class IsolatedProbeService extends Service {
    static final int MSG_PING = 1;
    static final int MSG_PING_RESULT = 2;

    private final Messenger messenger = new Messenger(
            new Handler(Looper.getMainLooper()) {
                @Override
                public void handleMessage(Message message) {
                    if (message.what != MSG_PING || message.replyTo == null) {
                        return;
                    }
                    Bundle result = new Bundle();
                    result.putInt("isolated_uid", Process.myUid());
                    result.putInt("isolated_pid", Process.myPid());
                    result.putInt("protocol_version", 1);
                    Message reply = Message.obtain(null, MSG_PING_RESULT);
                    reply.setData(result);
                    try {
                        message.replyTo.send(reply);
                    } catch (RemoteException ignored) {
                        // The caller disappeared; this probe has no persistent state.
                    }
                }
            });

    @Override
    public IBinder onBind(Intent intent) {
        return messenger.getBinder();
    }
}
