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
        title.setText(R.string.app_name);
        title.setTextSize(28);
        title.setGravity(Gravity.CENTER);
        v.addView(title);

        status = new TextView(this);
        status.setTextSize(16);
        status.setGravity(Gravity.CENTER);
        status.setPadding(0, dp(16), 0, dp(16));
        v.addView(status);

        pin = new EditText(this);
        pin.setHint(R.string.pin_hint);
        pin.setId(R.id.pin);
        pin.setGravity(Gravity.CENTER);
        pin.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        v.addView(pin, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));

        unlock = button(v, getString(R.string.unlock_minutes, (int) (Policy.maintenanceMillis(this) / 60_000L)));
        unlock.setId(R.id.unlock);
        unlock.setOnClickListener(x -> tryUnlock());

        devOptions = button(v, getString(R.string.enable_usb_debugging));
        devOptions.setId(R.id.usb_debugging);
        devOptions.setOnClickListener(x -> {
            try {
                startActivity(new Intent(Settings.ACTION_APPLICATION_DEVELOPMENT_SETTINGS));
            } catch (RuntimeException e) {
                toast(getString(R.string.open_dev_options));
            }
        });

        lockNow = button(v, getString(R.string.lock_now));
        lockNow.setId(R.id.lock_now);
        lockNow.setOnClickListener(x -> {
            Policy.lock(this);
            toast(getString(R.string.phone_locked));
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
            toast(getString(R.string.too_many_tries_wait, (int) ((blockedUntil - now) / 1000 + 1)));
            return;
        }
        if (Policy.checkPin(this, pin.getText().toString())) {
            p.edit().putInt("pin_fail", 0).apply();
            Policy.startMaintenance(this);
            toast(getString(R.string.unlocked));
        } else {
            long[] st = Pin.registerFailure(p.getInt("pin_fail", 0), now);
            p.edit().putInt("pin_fail", (int) st[0]).putLong("pin_block_until", st[1]).commit();
            toast(getString(st[1] > 0 ? R.string.blocked_5_min : R.string.wrong_pin));
        }
        pin.setText("");
        refresh();
    }

    private void refresh() {
        Policy.healIfExpired(this);
        boolean owner = Policy.isOwner(this);
        boolean locked = Policy.isLocked(this);
        boolean maint = Policy.inMaintenance(this);

        String text;
        if (!owner) {
            text = getString(R.string.not_installed);
        } else if (!locked) {
            text = getString(R.string.setup_mode);
        } else if (maint) {
            long left = Policy.maintenanceLeft(this) / 1000;
            text = getString(R.string.maintenance_left, (int) (left / 60), (int) (left % 60));
        } else {
            text = getString(R.string.protected_);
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
