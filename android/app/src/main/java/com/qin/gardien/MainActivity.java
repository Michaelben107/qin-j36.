package com.qin.gardien;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/** Seul écran visible : statut + code PIN pour ouvrir 10 minutes de maintenance. */
public class MainActivity extends Activity {

    private static final int MAX_FAILS = 5;
    private static final long BLOCK_MS = 5 * 60_000L;

    private TextView status;
    private EditText pin;
    private Button unlock, devOptions, lockNow;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            refresh();
            handler.postDelayed(this, 1000);
        }
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        int pad = dp(24);
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        v.setGravity(Gravity.CENTER_HORIZONTAL);
        v.setPadding(pad, pad * 2, pad, pad);

        TextView title = new TextView(this);
        title.setText("Gardien");
        title.setTextSize(28);
        title.setGravity(Gravity.CENTER);
        v.addView(title);

        status = new TextView(this);
        status.setTextSize(16);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, dp(16), 0, dp(16));
        v.addView(status);

        pin = new EditText(this);
        pin.setHint("Code PIN");
        pin.setGravity(Gravity.CENTER);
        pin.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        v.addView(pin, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));

        unlock = button(v, "Déverrouiller " + Policy.MAINTENANCE_MINUTES + " minutes");
        unlock.setOnClickListener(x -> tryUnlock());

        devOptions = button(v, "Activer le débogage USB");
        devOptions.setOnClickListener(x -> {
            try {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
            } catch (RuntimeException e) {
                toast("Ouvrez Paramètres > Options pour les développeurs");
            }
        });

        lockNow = button(v, "Verrouiller maintenant");
        lockNow.setOnClickListener(x -> {
            Policy.lock(this);
            toast("Téléphone verrouillé");
            refresh();
        });

        setContentView(v);
    }

    @Override
    protected void onResume() {
        super.onResume();
        handler.post(tick);
    }

    @Override
    protected void onPause() {
        super.onPause();
        handler.removeCallbacks(tick);
    }

    private void tryUnlock() {
        SharedPreferences p = Policy.prefs(this);
        long now = System.currentTimeMillis();
        long blockedUntil = p.getLong("pin_block_until", 0);
        if (now < blockedUntil) {
            toast("Trop d'essais. Réessayez dans " + ((blockedUntil - now) / 1000 + 1) + " s");
            return;
        }
        if (Policy.checkPin(this, pin.getText().toString())) {
            p.edit().putInt("pin_fail", 0).apply();
            Policy.startMaintenance(this, Policy.MAINTENANCE_MINUTES);
            toast("Déverrouillé pour " + Policy.MAINTENANCE_MINUTES + " minutes");
        } else {
            int fails = p.getInt("pin_fail", 0) + 1;
            SharedPreferences.Editor e = p.edit().putInt("pin_fail", fails);
            if (fails >= MAX_FAILS) e.putInt("pin_fail", 0).putLong("pin_block_until", now + BLOCK_MS);
            e.apply();
            toast("Code incorrect");
        }
        pin.setText("");
        refresh();
    }

    private void refresh() {
        boolean owner = Policy.isOwner(this);
        boolean locked = Policy.isLocked(this);
        boolean maint = Policy.inMaintenance(this);

        String text;
        if (!owner) {
            text = "Pas encore installé.\nUtilisez l'appli PC « Première installation ».";
        } else if (!locked) {
            text = "Mode installation : le téléphone n'est pas encore verrouillé.\n"
                    + "Terminez la configuration avec l'appli PC.";
        } else if (maint) {
            long left = (Policy.maintenanceUntil(this) - System.currentTimeMillis()) / 1000;
            text = String.format("Déverrouillé encore %d:%02d\n\n"
                    + "1. Activez le débogage USB\n2. Branchez le téléphone au PC", left / 60, left % 60);
        } else {
            text = "Téléphone protégé ✓";
        }
        status.setText(text);

        show(pin, owner && locked && !maint);
        show(unlock, owner && locked && !maint);
        show(devOptions, owner && (maint || !locked));
        show(lockNow, owner && Policy.hasPin(this) && (maint || !locked));
    }

    private Button button(LinearLayout parent, String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(12);
        parent.addView(b, lp);
        return b;
    }

    private static void show(View v, boolean visible) {
        v.setVisibility(visible ? View.VISIBLE : View.GONE);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void toast(String s) {
        Toast.makeText(this, s, Toast.LENGTH_SHORT).show();
    }
}
