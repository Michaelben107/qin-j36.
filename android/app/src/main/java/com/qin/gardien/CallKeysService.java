package com.qin.gardien;

import android.accessibilityservice.AccessibilityService;
import android.content.Context;
import android.media.AudioManager;
import android.os.Handler;
import android.os.Looper;
import android.telecom.TelecomManager;
import android.util.Log;
import android.view.KeyEvent;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityWindowInfo;

import java.util.List;
import java.util.Locale;

/**
 * Touches du clavier physique pendant un appel.
 *
 * Sur le Qin J36, pendant un appel, les touches 0-9, * et # ne vont pas à
 * l'écran d'appel : impossible de répondre à un serveur vocal (« tapez 1 »).
 * Ce service, actif seulement pendant un appel, transforme chaque appui en
 * appui sur le pavé numérique de l'écran d'appel (qu'il ouvre si besoin).
 * En dehors des appels, il ne fait rien.
 */
public class CallKeysService extends AccessibilityService {

    private static final String[] DIALPAD_WORDS = {
            "dialpad", "keypad", "clavier", "pavé", "numérique", "מקלדת", "לוח מקשים", "键盘", "拨号盘",
    };

    private static final String TAG = "QinCallKeys";
    private final Handler handler = new Handler(Looper.getMainLooper());

    @Override
    protected void onServiceConnected() {
        Log.i(TAG, "service actif");
    }

    private static void log(String msg) {
        if (BuildConfig.DEBUG) Log.i(TAG, msg);
    }
    /** Touches dont on a « avalé » l'appui : on avale aussi leur relâchement, et seulement elles. */
    private final java.util.Set<Integer> consumed = new java.util.HashSet<>();

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        // Rien à observer : on agit seulement sur les touches.
    }

    @Override
    public void onInterrupt() {
    }

    @Override
    protected boolean onKeyEvent(KeyEvent e) {
        String digit = digitFor(e.getKeyCode());
        if (digit == null) return false;
        boolean call = inCall();
        // Journal seulement dans la version de test, et seulement pendant un appel
        // (jamais les touches tapées ailleurs, comme le PIN).
        if (call && e.getAction() == KeyEvent.ACTION_DOWN) log("touche " + digit);
        if (e.getAction() == KeyEvent.ACTION_UP) return consumed.remove(e.getKeyCode());
        if (!call || e.getAction() != KeyEvent.ACTION_DOWN) return false;
        if (e.getRepeatCount() > 0) return consumed.contains(e.getKeyCode());
        if (press(digit)) {
            log("pavé : " + digit);
            consumed.add(e.getKeyCode());
            return true;
        }
        // Pavé fermé : on l'ouvre, puis on réessaie (le pavé met un instant à s'afficher).
        if (openDialpad()) {
            log("pavé ouvert");
            retryPress(digit, 0);
            consumed.add(e.getKeyCode());
            return true;
        }
        log("écran d'appel introuvable");
        return false;
    }

    private void retryPress(String digit, int attempt) {
        handler.postDelayed(() -> {
            boolean ok = press(digit);
            log("pavé (après ouverture) : " + digit + " essai " + attempt + " " + ok);
            if (!ok && attempt < 5) retryPress(digit, attempt + 1);
        }, 150L * (attempt + 1));
    }

    static String digitFor(int keyCode) {
        if (keyCode >= KeyEvent.KEYCODE_0 && keyCode <= KeyEvent.KEYCODE_9) {
            return String.valueOf(keyCode - KeyEvent.KEYCODE_0);
        }
        if (keyCode >= KeyEvent.KEYCODE_NUMPAD_0 && keyCode <= KeyEvent.KEYCODE_NUMPAD_9) {
            return String.valueOf(keyCode - KeyEvent.KEYCODE_NUMPAD_0);
        }
        if (keyCode == KeyEvent.KEYCODE_STAR || keyCode == KeyEvent.KEYCODE_NUMPAD_MULTIPLY) return "*";
        if (keyCode == KeyEvent.KEYCODE_POUND) return "#";
        return null;
    }

    private boolean inCall() {
        AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        int mode = am == null ? AudioManager.MODE_NORMAL : am.getMode();
        return mode == AudioManager.MODE_IN_CALL || mode == AudioManager.MODE_IN_COMMUNICATION;
    }

    private String dialerPackage() {
        TelecomManager tm = getSystemService(TelecomManager.class);
        return tm == null ? null : tm.getDefaultDialerPackage();
    }

    /** Clique sur la touche « digit » du pavé de l'écran d'appel. */
    private boolean press(String digit) {
        AccessibilityNodeInfo root = callRoot();
        if (root == null) return false;
        AccessibilityNodeInfo key = findKey(root, digit);
        return key != null && click(key);
    }

    private boolean openDialpad() {
        AccessibilityNodeInfo root = callRoot();
        if (root == null) return false;
        AccessibilityNodeInfo toggle = findDialpadToggle(root);
        if (toggle == null) return false;
        if ((toggle.isCheckable() && toggle.isChecked()) || toggle.isSelected()) {
            return true;  // déjà ouvert : surtout ne pas le refermer
        }
        return click(toggle);
    }

    /** La fenêtre de l'écran d'appel (la plus grande fenêtre de l'appli Téléphone). */
    private AccessibilityNodeInfo callRoot() {
        String dialer = dialerPackage();
        AccessibilityNodeInfo best = null;
        int bestArea = -1;
        List<AccessibilityWindowInfo> windows = getWindows();
        if (windows != null) {
            for (AccessibilityWindowInfo w : windows) {
                AccessibilityNodeInfo r = w.getRoot();
                if (r == null || r.getPackageName() == null) continue;
                String pkg = r.getPackageName().toString();
                if ((dialer != null && dialer.equals(pkg)) || pkg.contains("incallui") || pkg.contains("dialer")) {
                    r.refresh();
                    android.graphics.Rect b = new android.graphics.Rect();
                    w.getBoundsInScreen(b);
                    int area = b.width() * b.height();
                    if (area > bestArea) {
                        best = r;
                        bestArea = area;
                    }
                }
            }
        }
        if (best != null) return best;
        AccessibilityNodeInfo r = getRootInActiveWindow();
        if (r != null) r.refresh();
        return r;
    }

    private static AccessibilityNodeInfo findKey(AccessibilityNodeInfo n, String digit) {
        if (n == null || !n.isVisibleToUser()) return null;
        CharSequence t = n.getText();
        CharSequence d = n.getContentDescription();
        if ((t != null && digit.contentEquals(t.toString().trim()))
                || (d != null && d.toString().trim().startsWith(digit) && d.length() <= 12 && isKeyId(n))) {
            return n;
        }
        for (int i = 0; i < n.getChildCount(); i++) {
            AccessibilityNodeInfo r = findKey(n.getChild(i), digit);
            if (r != null) return r;
        }
        return null;
    }

    private static boolean isKeyId(AccessibilityNodeInfo n) {
        String id = n.getViewIdResourceName();
        return id != null && (id.contains("one") || id.contains("two") || id.contains("three") || id.contains("four")
                || id.contains("five") || id.contains("six") || id.contains("seven") || id.contains("eight")
                || id.contains("nine") || id.contains("zero") || id.contains("star") || id.contains("pound")
                || id.contains("key"));
    }

    private static AccessibilityNodeInfo findDialpadToggle(AccessibilityNodeInfo n) {
        if (n == null || !n.isVisibleToUser()) return null;
        String id = n.getViewIdResourceName() == null ? "" : n.getViewIdResourceName().toLowerCase(Locale.ROOT);
        String desc = n.getContentDescription() == null ? "" : n.getContentDescription().toString().toLowerCase(Locale.ROOT);
        String text = n.getText() == null ? "" : n.getText().toString().toLowerCase(Locale.ROOT);
        if (id.contains("dialpad") && !id.contains("key") && !id.contains("digits")) return n;
        for (String w : DIALPAD_WORDS) {
            if (desc.contains(w) || text.contains(w)) return n;
        }
        for (int i = 0; i < n.getChildCount(); i++) {
            AccessibilityNodeInfo r = findDialpadToggle(n.getChild(i));
            if (r != null) return r;
        }
        return null;
    }

    private static boolean click(AccessibilityNodeInfo n) {
        AccessibilityNodeInfo cur = n;
        for (int i = 0; i < 4 && cur != null; i++) {
            if (cur.isClickable() && cur.isEnabled()) return cur.performAction(AccessibilityNodeInfo.ACTION_CLICK);
            cur = cur.getParent();
        }
        return n.performAction(AccessibilityNodeInfo.ACTION_CLICK);
    }
}
