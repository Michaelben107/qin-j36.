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

    /** Identifiants des touches du pavé dans les applis Téléphone courantes (AOSP, MTK, Google). */
    private static final String[] KEY_IDS = {
            "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    };
    private static final String[] TOGGLE_IDS = {
            "incall_dialpad_button", "dialpad_button", "dialpadButton", "dialpad", "toggle_dialpad", "keypad",
    };

    /** Clique sur la touche « digit » du pavé de l'écran d'appel. */
    private boolean press(String digit) {
        for (AccessibilityNodeInfo root : callRoots()) {
            String pkg = root.getPackageName() == null ? "" : root.getPackageName().toString();
            // 1) par identifiant de bouton (le plus sûr)
            String id = idFor(digit);
            if (id != null) {
                for (AccessibilityNodeInfo n : root.findAccessibilityNodeInfosByViewId(pkg + ":id/" + id)) {
                    if (n.isVisibleToUser() && click(n)) return true;
                }
            }
            // 2) par texte exact « 1 », « * », « # »
            for (AccessibilityNodeInfo n : root.findAccessibilityNodeInfosByText(digit)) {
                CharSequence t = n.getText();
                if (t != null && digit.contentEquals(t.toString().trim()) && n.isVisibleToUser() && click(n)) {
                    return true;
                }
            }
        }
        return false;
    }

    private static String idFor(String digit) {
        if ("*".equals(digit)) return "star";
        if ("#".equals(digit)) return "pound";
        return KEY_IDS[digit.charAt(0) - '0'];
    }

    private boolean openDialpad() {
        for (AccessibilityNodeInfo root : callRoots()) {
            String pkg = root.getPackageName() == null ? "" : root.getPackageName().toString();
            AccessibilityNodeInfo toggle = null;
            for (String id : TOGGLE_IDS) {
                for (AccessibilityNodeInfo n : root.findAccessibilityNodeInfosByViewId(pkg + ":id/" + id)) {
                    if (n.isVisibleToUser()) {
                        toggle = n;
                        break;
                    }
                }
                if (toggle != null) break;
            }
            if (toggle == null) {
                for (String w : DIALPAD_WORDS) {
                    for (AccessibilityNodeInfo n : root.findAccessibilityNodeInfosByText(w)) {
                        if (n.isVisibleToUser()) {
                            toggle = n;
                            break;
                        }
                    }
                    if (toggle != null) break;
                }
            }
            if (toggle == null) toggle = findDialpadToggle(root);
            if (toggle == null) continue;
            if ((toggle.isCheckable() && toggle.isChecked()) || toggle.isSelected()) {
                return true;  // déjà ouvert : surtout ne pas le refermer
            }
            if (click(toggle)) return true;
        }
        return false;
    }

    /** Les fenêtres de l'appli Téléphone uniquement (la plus grande en premier) : on ne clique jamais ailleurs. */
    private List<AccessibilityNodeInfo> callRoots() {
        String dialer = dialerPackage();
        List<AccessibilityNodeInfo> phone = new java.util.ArrayList<>();
        List<AccessibilityWindowInfo> windows = getWindows();
        if (windows != null) {
            List<AccessibilityWindowInfo> sorted = new java.util.ArrayList<>(windows);
            sorted.sort((a, b) -> Integer.compare(area(b), area(a)));
            for (AccessibilityWindowInfo w : sorted) {
                AccessibilityNodeInfo r = w.getRoot();
                if (r == null || r.getPackageName() == null) continue;
                String pkg = r.getPackageName().toString();
                if ((dialer != null && dialer.equals(pkg)) || pkg.contains("incallui") || pkg.contains("dialer")
                        || pkg.contains("telecom")) {
                    phone.add(r);
                }
            }
        }
        if (phone.isEmpty()) {
            AccessibilityNodeInfo active = getRootInActiveWindow();
            if (active != null && active.getPackageName() != null
                    && (active.getPackageName().toString().contains("dialer")
                    || active.getPackageName().toString().contains("incallui"))) {
                phone.add(active);
            }
        }
        return phone;
    }

    private static int area(AccessibilityWindowInfo w) {
        android.graphics.Rect b = new android.graphics.Rect();
        w.getBoundsInScreen(b);
        return b.width() * b.height();
    }

    private static AccessibilityNodeInfo findDialpadToggle(AccessibilityNodeInfo n) {
        if (n == null) return null;
        String id = n.getViewIdResourceName() == null ? "" : n.getViewIdResourceName().toLowerCase(Locale.ROOT);
        String desc = n.getContentDescription() == null ? "" : n.getContentDescription().toString().toLowerCase(Locale.ROOT);
        String text = n.getText() == null ? "" : n.getText().toString().toLowerCase(Locale.ROOT);
        if (n.isVisibleToUser()) {
            if (id.contains("dialpad") && !id.contains("key") && !id.contains("digits")) return n;
            for (String w : DIALPAD_WORDS) {
                if (desc.contains(w) || text.contains(w)) return n;
            }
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
