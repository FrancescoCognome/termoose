package io.termoose.isolatedbridge;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.UUID;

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
    private boolean termuxResultReceived;
    private boolean bridgeResultReceived;
    private int termuxExitCode = Integer.MIN_VALUE;
    private int termuxErrorCode = Integer.MIN_VALUE;
    private String termuxErrorMessage = "";
    private String termuxStdout = "";
    private String termuxStderr = "";

    private final BroadcastReceiver resultReceiver = new BroadcastReceiver() {
        @Override
        public void onReceive(Context context, Intent intent) {
            if (intent == null) {
                return;
            }
            if (TermuxCommandResultReceiver.ACTION_ACTIVITY_RESULT.equals(intent.getAction())) {
                handleTermuxCommandResult(intent);
                return;
            }
            if (!TermuxPingReceiver.ACTION_PROBE_RESULT.equals(intent.getAction())) {
                return;
            }

            bridgeResultReceived = true;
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
        if (bridgeResultReceived) {
            return;
        }
        if (termuxResultReceived) {
            statusView.setText("Termux ha restituito l'esito del comando, ma l'APK non ha ricevuto "
                    + "la risposta del bridge.\n" + termuxDiagnostics());
        } else {
            statusView.setText("Nessun esito restituito da Termux entro il timeout. Il servizio "
                    + "potrebbe non aver completato il comando. Verifica anche le restrizioni "
                    + "batteria/background di Termux.");
        }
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
        filter.addAction(TermuxCommandResultReceiver.ACTION_ACTIVITY_RESULT);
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
        termuxResultReceived = false;
        bridgeResultReceived = false;
        termuxExitCode = Integer.MIN_VALUE;
        termuxErrorCode = Integer.MIN_VALUE;
        termuxErrorMessage = "";
        termuxStdout = "";
        termuxStderr = "";

        String component = getPackageName() + "/" + TermuxPingReceiver.class.getName();
        String shellScript = "/system/bin/am broadcast --user 0 --receiver-foreground -a "
                + TermuxPingReceiver.ACTION_PING + " -n " + component
                + " --es " + TermuxPingReceiver.EXTRA_REQUEST_TOKEN + " " + pendingToken
                + " </dev/null\n";

        Intent callbackIntent = new Intent(this, TermuxCommandResultReceiver.class);
        callbackIntent.setAction(TermuxCommandResultReceiver.ACTION_RECEIVE);
        callbackIntent.setData(Uri.parse("termoose://termux-command-result/" + UUID.randomUUID()));
        int callbackFlags = PendingIntent.FLAG_ONE_SHOT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            callbackFlags |= PendingIntent.FLAG_MUTABLE;
        }
        PendingIntent resultPendingIntent = PendingIntent.getBroadcast(
                this, 0, callbackIntent, callbackFlags);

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
        runCommand.putExtra("com.termux.RUN_COMMAND_PENDING_INTENT", resultPendingIntent);

        try {
            startService(runCommand);
            statusView.setText("Richiesta inviata a Termux. Attendo l'esito del comando e la "
                    + "risposta del processo isolato…");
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

    private void handleTermuxCommandResult(Intent intent) {
        termuxResultReceived = true;
        if (intent.getBooleanExtra("result_bundle_missing", false)) {
            termuxErrorMessage = "Termux ha inviato un risultato senza il bundle previsto.";
        } else {
            termuxExitCode = intent.getIntExtra("exit_code", Integer.MIN_VALUE);
            termuxErrorCode = intent.getIntExtra("termux_error_code", Integer.MIN_VALUE);
            termuxErrorMessage = intent.getStringExtra("termux_error_message");
            termuxStdout = intent.getStringExtra("stdout");
            termuxStderr = intent.getStringExtra("stderr");
        }

        if (bridgeResultReceived) {
            return;
        }
        if (termuxErrorCode != Integer.MIN_VALUE && termuxErrorCode != Activity.RESULT_OK) {
            statusView.setText("Termux ha segnalato un errore interno.\n" + termuxDiagnostics());
        } else if (termuxExitCode != 0) {
            statusView.setText("Il comando Termux non è terminato correttamente.\n"
                    + termuxDiagnostics());
        } else {
            statusView.setText("Comando Termux completato (exit 0); attendo la risposta "
                    + "del bridge Android…");
        }
    }

    private String termuxDiagnostics() {
        StringBuilder details = new StringBuilder();
        if (termuxErrorCode != Integer.MIN_VALUE) {
            details.append("Codice errore Termux: ").append(termuxErrorCode).append('\n');
        }
        if (termuxExitCode != Integer.MIN_VALUE) {
            details.append("Exit code: ").append(termuxExitCode).append('\n');
        }
        appendDiagnostic(details, "Errore", termuxErrorMessage);
        appendDiagnostic(details, "stderr", termuxStderr);
        appendDiagnostic(details, "stdout", termuxStdout);
        return details.toString().trim();
    }

    private static void appendDiagnostic(StringBuilder target, String label, String value) {
        if (value != null && !value.isEmpty()) {
            target.append(label).append(": ").append(value).append('\n');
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
