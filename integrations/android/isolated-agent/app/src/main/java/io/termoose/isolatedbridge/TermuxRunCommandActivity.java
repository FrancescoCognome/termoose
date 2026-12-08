package io.termoose.isolatedbridge;

import android.app.Activity;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

/**
 * User-facing entry point for the Termux RunCommand bridge probe.
 * It sends only a fixed bash command and a short-lived one-use capability.
 */
public final class TermuxRunCommandActivity extends Activity {
    private static final String TERMUX_PACKAGE = "com.termux";
    private static final String RUN_COMMAND_PERMISSION = "com.termux.permission.RUN_COMMAND";
    private static final int REQUEST_RUN_COMMAND_PERMISSION = 41;
    private static final long RESULT_TIMEOUT_MILLIS = 15_000L;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView statusView;
    private String pendingToken;
    private boolean receiverRegistered;

    private final BroadcastReceiver resultReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null || !TermuxPingReceiver.ACTION_PROBE_RESULT.equals(intent.getAction())) {
                return;
            }
            handler.removeCallbacks(timeoutRunnable);
            pendingToken = null;
            String status = intent.getStringExtra("status");
            if ("isolated_ping_ok".equals(status)) {
                int uid = intent.getIntExtra("isolated_uid", -1);
                int pid = intent.getIntExtra("isolated_pid", -1);
                statusView.setText("Bridge operativo. Processo Android isolato verificato.\nUID: "
                        + uid + "\nPID: " + pid);
            } else {
                statusView.setText("Probe non riuscito: " + (status == null ? "unknown_error" : status));
            }
        }
    };

    private final Runnable timeoutRunnable = () -> {
        BridgeRequestRegistry.revoke(pendingToken);
        pendingToken = null;
        statusView.setText("Nessuna risposta dal bridge. Verifica che Termux sia installato, che "
                + "RUN_COMMAND sia autorizzato e che allow-external-apps=true sia configurato.");
    };

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        int padding = (int) (24 * getResources().getDisplayMetrics().density);
        layout.setPadding(padding, padding, padding, padding);

        TextView title = new TextView(this);
        title.setText("Termoose — bridge Android");
        title.setTextSize(22);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        layout.addView(title, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView description = new TextView(this);
        description.setText("Questo probe avvia un comando fisso tramite il servizio ufficiale "
                + "RUN_COMMAND di Termux e verifica il processo Android isolato. Non avvia Goose "
                + "e non esegue task.");
        description.setTextSize(16);
        LinearLayout.LayoutParams descriptionParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        descriptionParams.topMargin = padding / 2;
        layout.addView(description, descriptionParams);

        Button startButton = new Button(this);
        startButton.setText("Verifica collegamento Termux");
        LinearLayout.LayoutParams buttonParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        buttonParams.topMargin = padding;
        layout.addView(startButton, buttonParams);

        statusView = new TextView(this);
        statusView.setText("Prerequisiti: Termux installato, permesso RUN_COMMAND concesso e "
                + "allow-external-apps=true in ~/.termux/termux.properties.");
        statusView.setTextSize(14);
        LinearLayout.LayoutParams statusParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        statusParams.topMargin = padding;
        layout.addView(statusView, statusParams);

        setContentView(layout);

        IntentFilter filter = new IntentFilter(TermuxPingReceiver.ACTION_PROBE_RESULT);
        if (Build.VERSION.SDK_INT >= 33) {
            registerReceiver(resultReceiver, filter, Context.RECEIVER_NOT_EXPORTED);
        } else {
            registerReceiver(resultReceiver, filter);
        }
        receiverRegistered = true;

        startButton.setOnClickListener(view -> requestPermissionOrStart());
    }

    private void requestPermissionOrStart() {
        try {
            getPackageManager().getPackageInfo(TERMUX_PACKAGE, 0);
        } catch (PackageManager.NameNotFoundException exception) {
            statusView.setText("Termux non risulta installato nel profilo Android corrente.");
            return;
        }

        if (Build.VERSION.SDK_INT >= 23
                && checkSelfPermission(RUN_COMMAND_PERMISSION) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{RUN_COMMAND_PERMISSION}, REQUEST_RUN_COMMAND_PERMISSION);
            statusView.setText("Concedi a Termoose il permesso aggiuntivo RUN_COMMAND di Termux.");
            return;
        }
        startTermuxCommand();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQUEST_RUN_COMMAND_PERMISSION) {
            return;
        }
        if (grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED) {
            startTermuxCommand();
        } else {
            statusView.setText("Permesso non concesso. Apri Impostazioni Android → App → "
                    + "Termoose → Autorizzazioni aggiuntive e abilita RUN_COMMAND.");
        }
    }

    private void startTermuxCommand() {
        if (pendingToken != null) {
            BridgeRequestRegistry.revoke(pendingToken);
        }
        pendingToken = BridgeRequestRegistry.issue();
        String component = getPackageName() + "/" + TermuxPingReceiver.class.getName();
        String shellScript = "/system/bin/am broadcast --receiver-foreground -a "
                + TermuxPingReceiver.ACTION_PING + " -n " + component
                + " --es " + TermuxPingReceiver.EXTRA_REQUEST_TOKEN + " " + pendingToken
                + " </dev/null\\n";

        Intent runCommand = new Intent("com.termux.RUN_COMMAND");
        runCommand.setClassName(TERMUX_PACKAGE, "com.termux.app.RunCommandService");
        runCommand.putExtra("com.termux.RUN_COMMAND_PATH", "$PREFIX/bin/bash");
        runCommand.putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"-s"});
        runCommand.putExtra("com.termux.RUN_COMMAND_STDIN", shellScript);
        runCommand.putExtra("com.termux.RUN_COMMAND_WORKDIR", "~/");
        runCommand.putExtra("com.termux.RUN_COMMAND_BACKGROUND", true);
        runCommand.putExtra("com.termux.RUN_COMMAND_LABEL", "Termoose isolated bridge probe");
        runCommand.putExtra("com.termux.RUN_COMMAND_DESCRIPTION",
                "Runs a fixed one-shot Android bridge connectivity probe.");

        try {
            startService(runCommand);
            statusView.setText("Richiesta inviata a Termux. Attendo la risposta del processo isolato…");
            handler.removeCallbacks(timeoutRunnable);
            handler.postDelayed(timeoutRunnable, RESULT_TIMEOUT_MILLIS);
        } catch (SecurityException exception) {
            BridgeRequestRegistry.revoke(pendingToken);
            pendingToken = null;
            statusView.setText("Termux ha rifiutato RUN_COMMAND. Verifica il permesso aggiuntivo "
                    + "RUN_COMMAND e allow-external-apps=true.");
        } catch (RuntimeException exception) {
            BridgeRequestRegistry.revoke(pendingToken);
            pendingToken = null;
            statusView.setText("Impossibile avviare RUN_COMMAND: " + exception.getClass().getSimpleName());
        }
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(timeoutRunnable);
        if (pendingToken != null) {
            BridgeRequestRegistry.revoke(pendingToken);
            pendingToken = null;
        }
        if (receiverRegistered) {
            unregisterReceiver(resultReceiver);
            receiverRegistered = false;
        }
        super.onDestroy();
    }
}
