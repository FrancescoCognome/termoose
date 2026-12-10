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
import android.util.Base64;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONException;
import org.json.JSONObject;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

/**
 * User-facing probe and fixed read-only TAB bridge endpoint.
 * External requests accept only a versioned operation, request ID, nonce and
 * short expiry; no task payload, command or filesystem path is accepted.
 */
public final class TermuxRunCommandActivity extends Activity {
    public static final String ACTION_BRIDGE_REQUEST =
            "io.termoose.isolatedbridge.BRIDGE_REQUEST";
    public static final String EXTRA_REQUEST_ID =
            "io.termoose.isolatedbridge.REQUEST_ID";
    public static final String EXTRA_NONCE =
            "io.termoose.isolatedbridge.NONCE";
    public static final String EXTRA_OPERATION =
            "io.termoose.isolatedbridge.OPERATION";
    public static final String EXTRA_EXPIRES_AT =
            "io.termoose.isolatedbridge.EXPIRES_AT";

    private static final String TERMUX_PACKAGE = "com.termux";
    private static final String RUN_COMMAND_PERMISSION = "com.termux.permission.RUN_COMMAND";
    private static final int REQUEST_RUN_COMMAND_PERMISSION = 41;
    private static final long RESULT_TIMEOUT_MILLIS = 8_000L;
    private static final int BRIDGE_PROTOCOL_VERSION = 1;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView statusView;
    private String pendingToken;
    private boolean receiverRegistered;
    private boolean termuxResultReceived;
    private boolean bridgeResultReceived;
    private boolean bridgeProbeSucceeded;
    private int bridgeProbeUid = -1;
    private int bridgeProbePid = -1;
    private int termuxExitCode = Integer.MIN_VALUE;
    private int termuxErrorCode = Integer.MIN_VALUE;
    private String termuxErrorMessage = "";
    private String termuxStdout = "";
    private String termuxStderr = "";

    private String pendingRequestId;
    private String pendingNonce;
    private String pendingOperation;
    private boolean bridgeResponseWritten;
    private String pendingResponseWriterRequestId;
    private final Runnable responseWriterTimeoutRunnable = () -> {
        if (pendingResponseWriterRequestId != null) {
            statusView.setText("Timeout in attesa del callback del response writer. Request ID: "
                    + pendingResponseWriterRequestId);
            pendingResponseWriterRequestId = null;
        }
    };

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
            pendingToken = null;
            String status = intent.getStringExtra("status");
            if ("isolated_ping_ok".equals(status)) {
                bridgeProbeSucceeded = true;
                bridgeProbeUid = intent.getIntExtra("isolated_uid", -1);
                bridgeProbePid = intent.getIntExtra("isolated_pid", -1);
                statusView.setText("Bridge operativo. Processo Android isolato verificato.\nUID: "
                        + bridgeProbeUid + "\nPID: " + bridgeProbePid);
            } else {
                bridgeProbeSucceeded = false;
                statusView.setText("Probe non riuscito: " + (status == null ? "unknown_error" : status));
            }
            if (pendingRequestId == null) {
                handler.removeCallbacks(timeoutRunnable);
            } else if (termuxResultReceived) {
                handler.removeCallbacks(timeoutRunnable);
                publishBridgeResponse(bridgeProbeSucceeded, bridgeProbeUid, bridgeProbePid);
            }
        }
    };

    private final Runnable timeoutRunnable = () -> {
        BridgeRequestRegistry.revoke(pendingToken);
        pendingToken = null;
        if (bridgeResultReceived && termuxResultReceived) {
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
        publishBridgeResponse(false, -1, -1);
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
        handleBridgeRequest(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        handleBridgeRequest(intent);
    }

    private void handleBridgeRequest(Intent intent) {
        if (intent == null || !ACTION_BRIDGE_REQUEST.equals(intent.getAction())) {
            return;
        }
        if (pendingRequestId != null && !bridgeResponseWritten) {
            return;
        }
        Bundle extras = intent.getExtras();
        if (extras == null || extras.size() != 4
                || !extras.containsKey(EXTRA_REQUEST_ID)
                || !extras.containsKey(EXTRA_NONCE)
                || !extras.containsKey(EXTRA_OPERATION)
                || !extras.containsKey(EXTRA_EXPIRES_AT)) {
            return;
        }

        Object requestIdValue;
        Object nonceValue;
        Object operationValue;
        Object expiresAtValue;
        try {
            requestIdValue = extras.get(EXTRA_REQUEST_ID);
            nonceValue = extras.get(EXTRA_NONCE);
            operationValue = extras.get(EXTRA_OPERATION);
            expiresAtValue = extras.get(EXTRA_EXPIRES_AT);
        } catch (RuntimeException exception) {
            return;
        }
        if (!(requestIdValue instanceof String)
                || !(nonceValue instanceof String)
                || !(operationValue instanceof String)
                || !(expiresAtValue instanceof Integer)) {
            return;
        }
        String requestId = (String) requestIdValue;
        String nonce = (String) nonceValue;
        String operation = (String) operationValue;
        int expiresAt = (Integer) expiresAtValue;
        if (!isLowerHex(requestId, 32) || !isLowerHex(nonce, 64)
                || !("status".equals(operation) || "isolated_probe".equals(operation))
                || expiresAt <= 0
                || !BridgeRequestRegistry.consumeExternalRequest(requestId, nonce, expiresAt)) {
            return;
        }

        pendingRequestId = requestId;
        pendingNonce = nonce;
        pendingOperation = operation;
        bridgeResponseWritten = false;
        requestPermissionOrStart();
    }

    private static boolean isLowerHex(String value, int expectedLength) {
        if (value == null || value.length() != expectedLength) {
            return false;
        }
        for (int i = 0; i < value.length(); i++) {
            char character = value.charAt(i);
            if (!((character >= '0' && character <= '9')
                    || (character >= 'a' && character <= 'f'))) {
                return false;
            }
        }
        return true;
    }

    private void requestPermissionOrStart() {
        try {
            getPackageManager().getPackageInfo(TERMUX_PACKAGE, 0);
        } catch (PackageManager.NameNotFoundException exception) {
            statusView.setText("Termux non risulta installato nel profilo Android corrente.");
            publishBridgeResponse(false, -1, -1);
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
            publishBridgeResponse(false, -1, -1);
        }
    }

    private void startTermuxCommand() {
        if (pendingToken != null) {
            BridgeRequestRegistry.revoke(pendingToken);
        }
        pendingToken = BridgeRequestRegistry.issue();
        termuxResultReceived = false;
        bridgeResultReceived = false;
        bridgeProbeSucceeded = false;
        bridgeProbeUid = -1;
        bridgeProbePid = -1;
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
            publishBridgeResponse(false, -1, -1);
        } catch (RuntimeException exception) {
            BridgeRequestRegistry.revoke(pendingToken);
            pendingToken = null;
            statusView.setText("Impossibile avviare RUN_COMMAND: " + exception.getClass().getSimpleName());
            publishBridgeResponse(false, -1, -1);
        }
    }

    private void handleTermuxCommandResult(Intent intent) {
        if ("response_writer".equals(intent.getStringExtra("phase"))) {
            handleResponseWriterResult(intent);
            return;
        }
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

        if (termuxErrorCode != Integer.MIN_VALUE && termuxErrorCode != Activity.RESULT_OK) {
            handler.removeCallbacks(timeoutRunnable);
            statusView.setText("Termux ha segnalato un errore interno.\n" + termuxDiagnostics());
            publishBridgeResponse(false, -1, -1);
        } else if (termuxExitCode != 0) {
            handler.removeCallbacks(timeoutRunnable);
            statusView.setText("Il comando Termux non è terminato correttamente.\n"
                    + termuxDiagnostics());
            publishBridgeResponse(false, -1, -1);
        } else if (bridgeResultReceived) {
            handler.removeCallbacks(timeoutRunnable);
            publishBridgeResponse(bridgeProbeSucceeded, bridgeProbeUid, bridgeProbePid);
        } else {
            statusView.setText("Comando Termux completato (exit 0); attendo la risposta "
                    + "del bridge Android…");
        }
    }

    private void publishBridgeResponse(boolean success, int isolatedUid, int isolatedPid) {
        if (pendingRequestId == null || pendingNonce == null || bridgeResponseWritten) {
            return;
        }
        bridgeResponseWritten = true;

        JSONObject result = new JSONObject();
        JSONObject response = new JSONObject();
        try {
            if (success) {
                if ("status".equals(pendingOperation)) {
                    result.put("bridge_state", "ready");
                } else {
                    result.put("isolated_uid", isolatedUid);
                    result.put("isolated_pid", isolatedPid);
                    result.put("service_protocol_version", BRIDGE_PROTOCOL_VERSION);
                }
            }
            response.put("protocol_version", BRIDGE_PROTOCOL_VERSION);
            response.put("request_id", pendingRequestId);
            response.put("nonce", pendingNonce);
            response.put("status", success ? "ok" : "error");
            response.put("result", result);
        } catch (JSONException exception) {
            pendingRequestId = null;
            pendingNonce = null;
            pendingOperation = null;
            return;
        }

        String responseRequestId = pendingRequestId;
        String payload = Base64.encodeToString(
                response.toString().getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
        String script = responseWriterScript(responseRequestId, payload);
        pendingRequestId = null;
        pendingNonce = null;
        pendingOperation = null;

        Intent writeResponse = new Intent("com.termux.RUN_COMMAND");
        writeResponse.setClassName(TERMUX_PACKAGE, "com.termux.app.RunCommandService");
        writeResponse.putExtra("com.termux.RUN_COMMAND_PATH", "$PREFIX/bin/bash");
        writeResponse.putExtra("com.termux.RUN_COMMAND_ARGUMENTS", new String[]{"-s"});
        writeResponse.putExtra("com.termux.RUN_COMMAND_STDIN", script);
        writeResponse.putExtra("com.termux.RUN_COMMAND_WORKDIR", "~/");
        writeResponse.putExtra("com.termux.RUN_COMMAND_BACKGROUND", true);
        writeResponse.putExtra("com.termux.RUN_COMMAND_LABEL", "Termoose bridge response");
        writeResponse.putExtra("com.termux.RUN_COMMAND_DESCRIPTION",
                "Writes one bounded read-only bridge response to the private Termux cache.");

        Intent writerCallbackIntent = new Intent(this, TermuxCommandResultReceiver.class);
        writerCallbackIntent.setAction(TermuxCommandResultReceiver.ACTION_RECEIVE);
        writerCallbackIntent.setData(Uri.parse(
                "termoose://termux-response-writer/" + UUID.randomUUID()));
        writerCallbackIntent.putExtra("phase", "response_writer");
        writerCallbackIntent.putExtra("request_id", responseRequestId);
        int writerCallbackFlags = PendingIntent.FLAG_ONE_SHOT;
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            writerCallbackFlags |= PendingIntent.FLAG_MUTABLE;
        }
        PendingIntent writerResultPendingIntent = PendingIntent.getBroadcast(
                this, 0, writerCallbackIntent, writerCallbackFlags);
        writeResponse.putExtra("com.termux.RUN_COMMAND_PENDING_INTENT",
                writerResultPendingIntent);
        pendingResponseWriterRequestId = responseRequestId;
        try {
            startService(writeResponse);
            handler.removeCallbacks(responseWriterTimeoutRunnable);
            handler.postDelayed(responseWriterTimeoutRunnable, 10_000L);
        } catch (RuntimeException exception) {
            handler.removeCallbacks(responseWriterTimeoutRunnable);
            pendingResponseWriterRequestId = null;
            statusView.setText("Impossibile restituire la risposta al worker TAB: "
                    + exception.getClass().getSimpleName());
        }
    }

    private void handleResponseWriterResult(Intent intent) {
        String requestId = intent.getStringExtra("request_id");
        if (pendingResponseWriterRequestId == null
                || !pendingResponseWriterRequestId.equals(requestId)) {
            return;
        }
        pendingResponseWriterRequestId = null;
        handler.removeCallbacks(responseWriterTimeoutRunnable);
        if (intent.getBooleanExtra("result_bundle_missing", false)) {
            statusView.setText("Termux non ha restituito il bundle di completamento del response writer.");
            return;
        }
        int exitCode = intent.getIntExtra("exit_code", Integer.MIN_VALUE);
        int errorCode = intent.getIntExtra("termux_error_code", Integer.MIN_VALUE);
        String errorMessage = intent.getStringExtra("termux_error_message");
        String stderr = intent.getStringExtra("stderr");
        String stdout = intent.getStringExtra("stdout");
        boolean success = exitCode == 0
                && (errorCode == Integer.MIN_VALUE || errorCode == Activity.RESULT_OK);
        if (success) {
            statusView.setText("Response writer completato (exit 0). Request ID: " + requestId);
            return;
        }
        StringBuilder details = new StringBuilder("Response writer fallito.");
        if (exitCode != Integer.MIN_VALUE) details.append("\nExit code: ").append(exitCode);
        if (errorCode != Integer.MIN_VALUE) details.append("\nCodice errore Termux: ").append(errorCode);
        appendDiagnostic(details, "Errore", errorMessage);
        appendDiagnostic(details, "stderr", stderr);
        appendDiagnostic(details, "stdout", stdout);
        statusView.setText(details.toString());
    }

    private static String responseWriterScript(String requestId, String payload) {
        return "python - <<'PY'\n"
                + "import base64, os, stat\n"
                + "from pathlib import Path\n"
                + "request_id = \"" + requestId + "\"\n"
                + "payload = base64.b64decode(\"" + payload + "\", validate=True)\n"
                + "home = Path.home()\n"
                + "directories = [home / \".cache\", home / \".cache\" / \"termoose\", "
                + "home / \".cache\" / \"termoose\" / \"android-bridge\", "
                + "home / \".cache\" / \"termoose\" / \"android-bridge\" / \"responses\"]\n"

                + "for index, directory in enumerate(directories):\n"
                + "    try:\n"
                + "        directory.mkdir(mode=0o700)\n"
                + "    except FileExistsError:\n"
                + "        pass\n"
                + "    info = directory.lstat()\n"
                + "    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) "
                + "or info.st_uid != os.getuid() or info.st_mode & 0o022:\n"
                + "        raise SystemExit(4)\n"
                + "    if index >= 2 and info.st_mode & 0o077:\n"
                + "        raise SystemExit(5)\n"
                + "marker = directories[-1] / (request_id + \".writer-started\")\n"
                + "marker_fd = os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, \"O_NOFOLLOW\", 0), 0o600)\n"
                + "def mark(stage):\n"
                + "    os.lseek(marker_fd, 0, os.SEEK_SET)\n"
                + "    os.ftruncate(marker_fd, 0)\n"
                + "    os.write(marker_fd, stage.encode(\"ascii\")[:120])\n"
                + "    os.fsync(marker_fd)\n"
                + "stage = \"temporary_create\"\n"
                + "mark(\"writer_started\")\n"
                + "try:\n"
                + "    target = directories[-1] / (request_id + \".json\")\n"
                + "    temporary = directories[-1] / (request_id + \".tmp\")\n"
                + "    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, \"O_NOFOLLOW\", 0)\n"
                + "    descriptor = os.open(temporary, flags, 0o600)\n"
                + "    mark(\"temporary_created\")\n"
                + "    stage = \"payload_write\"\n"
                + "    with os.fdopen(descriptor, \"wb\") as stream:\n"
                + "        stream.write(payload)\n"
                + "        stream.flush()\n"
                + "        os.fsync(stream.fileno())\n"
                + "    mark(\"payload_fsynced\")\n"
                + "    stage = \"publish_link\"\n"
                + "    if os.path.lexists(target):\n"
                + "        raise FileExistsError(\"response target already exists\")\n"
                + "    os.rename(temporary, target)\n"
                + "    mark(\"response_published\")\n"
                + "    stage = \"temporary_cleanup\"\n"
                + "    temporary.unlink()\n"
                + "except Exception as error:\n"
                + "    mark(\"error:\" + stage + \":\" + type(error).__name__ + \":\" + str(getattr(error, \"errno\", 0) or 0))\n"
                + "    raise\n"
                + "finally:\n"
                + "    os.close(marker_fd)\n"
                + "PY\n";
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
        handler.removeCallbacks(responseWriterTimeoutRunnable);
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
