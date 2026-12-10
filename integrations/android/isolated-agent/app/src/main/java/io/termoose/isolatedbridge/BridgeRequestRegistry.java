package io.termoose.isolatedbridge;

import android.os.SystemClock;

import java.security.SecureRandom;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Short-lived, one-use capabilities for companion-app initiated probes and
 * external, read-only TAB protocol requests.
 */
final class BridgeRequestRegistry {
    private static final long TOKEN_TTL_MILLIS = 30_000L;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final ConcurrentMap<String, Long> TOKENS = new ConcurrentHashMap<>();
    private static final ConcurrentMap<String, Long> EXTERNAL_REQUESTS = new ConcurrentHashMap<>();
    private static final long MIN_EXTERNAL_INTERVAL_MILLIS = 1_000L;
    private static final AtomicLong LAST_EXTERNAL_ACCEPTED = new AtomicLong(0L);

    private BridgeRequestRegistry() {
    }

    static String issue() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        char[] hex = new char[bytes.length * 2];
        final char[] alphabet = "0123456789abcdef".toCharArray();
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 0xff;
            hex[i * 2] = alphabet[value >>> 4];
            hex[i * 2 + 1] = alphabet[value & 0x0f];
        }
        String token = new String(hex);
        TOKENS.put(token, SystemClock.elapsedRealtime() + TOKEN_TTL_MILLIS);
        return token;
    }

    static boolean consume(String token) {
        if (token == null || token.length() != 64) {
            return false;
        }
        for (int i = 0; i < token.length(); i++) {
            char value = token.charAt(i);
            if (!((value >= '0' && value <= '9') || (value >= 'a' && value <= 'f'))) {
                return false;
            }
        }
        Long expiresAt = TOKENS.remove(token);
        return expiresAt != null && expiresAt >= SystemClock.elapsedRealtime();
    }

    /**
     * Accept one externally initiated read-only request ID/nonce pair.
     * Expiry is supplied as Unix seconds; replay state uses monotonic time.
     */
    static boolean consumeExternalRequest(String requestId, String nonce, long expiresAtEpochSeconds) {
        if (!isLowerHex(requestId, 32) || !isLowerHex(nonce, 64)) {
            return false;
        }
        long nowEpochSeconds = System.currentTimeMillis() / 1000L;
        if (expiresAtEpochSeconds <= nowEpochSeconds
                || expiresAtEpochSeconds > nowEpochSeconds + 30L) {
            return false;
        }

        long nowElapsed = SystemClock.elapsedRealtime();
        EXTERNAL_REQUESTS.entrySet().removeIf(entry -> entry.getValue() < nowElapsed);
        String key = requestId + ":" + nonce;
        if (EXTERNAL_REQUESTS.containsKey(key)) {
            return false;
        }
        while (true) {
            long previous = LAST_EXTERNAL_ACCEPTED.get();
            if (previous != 0L && nowElapsed - previous < MIN_EXTERNAL_INTERVAL_MILLIS) {
                return false;
            }
            if (LAST_EXTERNAL_ACCEPTED.compareAndSet(previous, nowElapsed)) {
                break;
            }
        }
        long remainingMillis = (expiresAtEpochSeconds - nowEpochSeconds) * 1000L;
        return EXTERNAL_REQUESTS.putIfAbsent(key, nowElapsed + remainingMillis) == null;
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

    static void revoke(String token) {
        if (token != null) {
            TOKENS.remove(token);
        }
    }
}
