package io.termoose.isolatedbridge;

import android.os.SystemClock;

import java.security.SecureRandom;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

/**
 * Short-lived, one-use capability tokens for a probe explicitly initiated by
 * the companion app through Termux's permission-protected RunCommandService.
 */
final class BridgeRequestRegistry {
    private static final long TOKEN_TTL_MILLIS = 30_000L;
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final ConcurrentMap<String, Long> TOKENS = new ConcurrentHashMap<>();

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

    static void revoke(String token) {
        if (token != null) {
            TOKENS.remove(token);
        }
    }
}
