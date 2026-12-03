package com.qin.gardien;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;
import java.util.regex.Pattern;

/** Logique pure (sans Android) : testable sur PC avec JUnit. */
final class Pin {
    private Pin() {}

    private static final Pattern PIN = Pattern.compile("[0-9]{4,12}");
    private static final Pattern PACKAGE = Pattern.compile("[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z0-9_]+)+");

    static final int MAX_FAILS = 5;
    static final long BLOCK_MS = 5 * 60_000L;

    static boolean isValid(String pin) {
        return pin != null && PIN.matcher(pin).matches();
    }

    static boolean isPackage(String p) {
        return p != null && PACKAGE.matcher(p).matches();
    }

    static String newSalt() {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        return Base64.getEncoder().encodeToString(salt);
    }

    static String hash(String salt, String pin) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            byte[] out = md.digest((salt + ":" + pin).getBytes(StandardCharsets.UTF_8));
            for (int i = 0; i < 9999; i++) out = md.digest(out);
            return Base64.getEncoder().encodeToString(out);
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    static boolean matches(String salt, String expectedHash, String pin) {
        if (salt == null || expectedHash == null || pin == null) return false;
        return MessageDigest.isEqual(expectedHash.getBytes(StandardCharsets.UTF_8),
                hash(salt, pin).getBytes(StandardCharsets.UTF_8));
    }

    /** Liste « a,b , c » → [a, b, c] (noms de paquets valides uniquement). */
    static List<String> packages(String arg) {
        List<String> out = new ArrayList<>();
        if (arg == null) return out;
        for (String p : arg.split(",")) {
            p = p.trim();
            if (isPackage(p) && !out.contains(p)) out.add(p);
        }
        return out;
    }

    /** Compteur d'erreurs de PIN : retourne le nouvel état {erreurs, bloquéJusquà}. */
    static long[] registerFailure(int fails, long now) {
        fails++;
        if (fails >= MAX_FAILS) return new long[]{0, now + BLOCK_MS};
        return new long[]{fails, 0};
    }
}
