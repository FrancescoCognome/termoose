package io.termoose.isolatedbridge;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;

/**
 * Receives the one-shot result PendingIntent sent by Termux after RUN_COMMAND completes.
 * Only bounded command diagnostics are forwarded to the foreground activity.
 */
public final class TermuxCommandResultReceiver extends BroadcastReceiver {
    public static final String ACTION_RECEIVE =
            "io.termoose.isolatedbridge.TERMUX_COMMAND_RESULT_RECEIVED";
    public static final String ACTION_ACTIVITY_RESULT =
            "io.termoose.isolatedbridge.TERMUX_COMMAND_RESULT";

    private static final String RESULT_BUNDLE = "result";
    private static final int MAX_DIAGNOSTIC_CHARS = 2_000;

    @Override
    public void onReceive(Context context, Intent intent) {
        if (intent == null || !ACTION_RECEIVE.equals(intent.getAction())) {
            return;
        }

        Bundle result = intent.getBundleExtra(RESULT_BUNDLE);
        Intent response = new Intent(ACTION_ACTIVITY_RESULT);
        response.setPackage(context.getPackageName());
        response.putExtra("phase", intent.getStringExtra("phase"));
        response.putExtra("request_id", intent.getStringExtra("request_id"));
        if (result == null) {
            response.putExtra("result_bundle_missing", true);
        } else {
            response.putExtra("exit_code", result.getInt("exitCode", Integer.MIN_VALUE));
            response.putExtra("termux_error_code", result.getInt("err", Integer.MIN_VALUE));
            response.putExtra("termux_error_message",
                    bounded(result.getString("errmsg", "")));
            response.putExtra("stdout", bounded(result.getString("stdout", "")));
            response.putExtra("stderr", bounded(result.getString("stderr", "")));
        }
        context.sendBroadcast(response);
    }

    private static String bounded(String value) {
        if (value == null) {
            return "";
        }
        if (value.length() <= MAX_DIAGNOSTIC_CHARS) {
            return value;
        }
        return value.substring(0, MAX_DIAGNOSTIC_CHARS) + "…[truncated]";
    }
}
