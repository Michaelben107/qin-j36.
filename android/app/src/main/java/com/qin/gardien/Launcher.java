package com.qin.gardien;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * Écran d'accueil discret.
 *
 * Quand la discrétion est activée, le Gardien devient l'écran d'accueil du
 * téléphone. Il affiche seulement les applis autorisées et NON discrètes.
 * Les applis discrètes (ex. WhatsApp, Gmail) restent installées et reçoivent
 * leurs messages, mais leur icône n'apparaît pas ici : on y accède en touchant
 * le petit cadenas en bas et en tapant le code PIN.
 */
public class Launcher extends Activity {

    private static final class App {
        final String pkg;
        final CharSequence label;
        final Drawable icon;
        App(String p, CharSequence l, Drawable i) { pkg = p; label = l; icon = i; }
    }

    private final Handler handler = new Handler(Looper.getMainLooper());
    private TextView clock;
    private TextView date;
    private GridView grid;
    private List<App> apps = new ArrayList<>();

    private final Runnable tick = new Runnable() {
        @Override public void run() {
            clock.setText(new SimpleDateFormat("HH:mm", Locale.getDefault()).format(new Date()));
            date.setText(new SimpleDateFormat("EEEE d MMMM", Locale.getDefault()).format(new Date()));
            handler.postDelayed(this, 10_000);
        }
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        int pad = dp(20);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackground(bg());
        root.setPadding(pad, dp(48), pad, dp(8));

        clock = new TextView(this);
        clock.setTextColor(Color.WHITE);
        clock.setTextSize(52);
        clock.setGravity(Gravity.CENTER);
        root.addView(clock);

        date = new TextView(this);
        date.setTextColor(Color.parseColor("#B9C4E0"));
        date.setTextSize(15);
        date.setGravity(Gravity.CENTER);
        date.setPadding(0, 0, 0, dp(24));
        root.addView(date);

        grid = new GridView(this);
        grid.setNumColumns(4);
        grid.setVerticalSpacing(dp(18));
        grid.setSelector(new GradientDrawable());
        grid.setVerticalScrollBarEnabled(false);
        LinearLayout.LayoutParams gl = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        root.addView(grid, gl);

        TextView lock = new TextView(this);
        lock.setText("🔒");                 // petit cadenas discret
        lock.setTextSize(18);
        lock.setAlpha(0.35f);
        lock.setPadding(dp(10), dp(10), dp(10), dp(10));
        lock.setGravity(Gravity.CENTER);
        lock.setOnClickListener(v -> askPinThenReveal());
        LinearLayout bottom = new LinearLayout(this);
        bottom.setGravity(Gravity.END);
        bottom.addView(lock);
        root.addView(bottom);

        grid.setOnItemClickListener((p, v, pos, id) -> launch(apps.get(pos).pkg));
        setContentView(root);
    }

    @Override
    protected void onResume() {
        super.onResume();
        handler.post(tick);
        loadApps(false);
    }

    @Override
    protected void onPause() {
        super.onPause();
        handler.removeCallbacks(tick);
    }

    @Override
    public void onBackPressed() {
        // L'écran d'accueil ne « recule » pas : on reste ici.
    }

    private GradientDrawable bg() {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR,
                new int[]{Color.parseColor("#23408E"), Color.parseColor("#16233F")});
        return g;
    }

    // ------------------------------------------------------------ applis

    /** discreet=false : grille normale ; discreet=true : seulement les applis discrètes (après PIN). */
    private void loadApps(boolean discreetOnly) {
        PackageManager pm = getPackageManager();
        Set<String> allow = Policy.getSet(this, "allow");
        Set<String> discreet = Policy.getSet(this, "discreet");
        Set<String> wanted = discreetOnly ? discreet : null;

        List<String> pkgs = new ArrayList<>();
        Set<String> base = Policy.alwaysVisible(this);
        base.addAll(allow);
        for (String p : base) {
            if (p.equals(getPackageName())) continue;
            boolean isDiscreet = discreet.contains(p);
            if (discreetOnly ? !isDiscreet : isDiscreet) continue;
            if (!pkgs.contains(p)) pkgs.add(p);
        }

        List<App> list = new ArrayList<>();
        for (String p : pkgs) {
            Intent launch = pm.getLaunchIntentForPackage(p);
            if (launch == null) continue;
            try {
                list.add(new App(p, pm.getApplicationLabel(pm.getApplicationInfo(p, 0)), pm.getApplicationIcon(p)));
            } catch (PackageManager.NameNotFoundException ignored) {
            }
        }
        Collections.sort(list, Comparator.comparing(a -> a.label.toString().toLowerCase(Locale.ROOT)));
        apps = list;
        grid.setAdapter(new Adapter());
    }

    private void launch(String pkg) {
        Intent i = getPackageManager().getLaunchIntentForPackage(pkg);
        if (i != null) {
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(i);
        }
    }

    // ------------------------------------------------------------ zone privée (PIN)

    private void askPinThenReveal() {
        if (!Policy.hasPin(this)) {       // pas encore configuré : accès direct aux réglages
            openSettings();
            return;
        }
        final EditText in = new EditText(this);
        in.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_VARIATION_PASSWORD);
        in.setGravity(Gravity.CENTER);
        new AlertDialog.Builder(this)
                .setTitle(R.string.app_name)
                .setView(in)
                .setPositiveButton(android.R.string.ok, (d, w) -> {
                    if (Policy.checkPin(this, in.getText().toString())) revealPrivate();
                    else Toast.makeText(this, R.string.wrong_pin, Toast.LENGTH_SHORT).show();
                })
                .setNegativeButton(android.R.string.cancel, null)
                .show();
    }

    private void revealPrivate() {
        loadApps(true);
        if (apps.isEmpty()) {
            openSettings();
            return;
        }
        Toast.makeText(this, R.string.private_apps, Toast.LENGTH_SHORT).show();
        // On revient à l'écran normal après un moment.
        handler.postDelayed(() -> loadApps(false), 60_000);
    }

    private void openSettings() {
        startActivity(new Intent(this, MainActivity.class));
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    // ------------------------------------------------------------ grille

    private final class Adapter extends BaseAdapter {
        @Override public int getCount() { return apps.size(); }
        @Override public Object getItem(int i) { return apps.get(i); }
        @Override public long getItemId(int i) { return i; }

        @Override
        public View getView(int pos, View convert, ViewGroup parent) {
            LinearLayout cell;
            if (convert instanceof LinearLayout) {
                cell = (LinearLayout) convert;
            } else {
                cell = new LinearLayout(Launcher.this);
                cell.setOrientation(LinearLayout.VERTICAL);
                cell.setGravity(Gravity.CENTER);
                cell.setPadding(dp(4), dp(8), dp(4), dp(8));
                ImageView icon = new ImageView(Launcher.this);
                icon.setLayoutParams(new LinearLayout.LayoutParams(dp(52), dp(52)));
                cell.addView(icon);
                TextView label = new TextView(Launcher.this);
                label.setTextColor(Color.WHITE);
                label.setTextSize(12);
                label.setGravity(Gravity.CENTER);
                label.setMaxLines(1);
                label.setPadding(0, dp(6), 0, 0);
                cell.addView(label);
            }
            App a = apps.get(pos);
            ((ImageView) cell.getChildAt(0)).setImageDrawable(a.icon);
            ((TextView) cell.getChildAt(1)).setText(a.label);
            cell.setContentDescription(a.label);
            return cell;
        }
    }
}
