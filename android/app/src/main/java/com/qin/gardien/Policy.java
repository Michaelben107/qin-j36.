package com.qin.gardien;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.app.admin.DevicePolicyManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.IntentFilter;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Build;
import android.os.UserManager;
import android.provider.AlarmClock;
import android.provider.ContactsContract;
import android.provider.MediaStore;
import android.provider.Settings;
import android.provider.Telephony;
import android.telecom.TelecomManager;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;

/**
 * Toute la logique de protection du téléphone.
 *
 * Principe : liste blanche. Toute appli qui a une icône et qui n'est pas
 * dans la liste « allow » est cachée (setApplicationHidden). Les navigateurs
 * sont cachés tant qu'on ne les autorise pas explicitement.
 */
final class Policy {
    private Policy() {}

    /** Restrictions actives quand le téléphone est verrouillé. */
    static final String[] LOCK_RESTRICTIONS = {
            UserManager.DISALLOW_INSTALL_APPS,
            UserManager.DISALLOW_INSTALL_UNKNOWN_SOURCES,
            UserManager.DISALLOW_INSTALL_UNKNOWN_SOURCES_GLOBALLY,
            UserManager.DISALLOW_UNINSTALL_APPS,
            UserManager.DISALLOW_APPS_CONTROL,
            UserManager.DISALLOW_DEBUGGING_FEATURES,
            UserManager.DISALLOW_FACTORY_RESET,
            UserManager.DISALLOW_SAFE_BOOT,
            UserManager.DISALLOW_ADD_USER,
    };

    /** Restrictions levées pendant les 10 minutes de maintenance (PIN). */
    static final String[] MAINTENANCE_LIFTED = {
            UserManager.DISALLOW_INSTALL_APPS,
            UserManager.DISALLOW_INSTALL_UNKNOWN_SOURCES,
            UserManager.DISALLOW_INSTALL_UNKNOWN_SOURCES_GLOBALLY,
            UserManager.DISALLOW_UNINSTALL_APPS,
            UserManager.DISALLOW_APPS_CONTROL,
            UserManager.DISALLOW_DEBUGGING_FEATURES,
    };

    /** Applis autorisées par défaut si elles sont installées. */
    static final String[] KNOWN_APPS = {
            "com.whatsapp",
            "com.waze",
            "com.google.android.gm",
    };

    static final int MAINTENANCE_MINUTES = 10;

    // ---------------------------------------------------------------- état

    static ComponentName admin(Context c) {
        return new ComponentName(c, AdminReceiver.class);
    }

    static DevicePolicyManager dpm(Context c) {
        return (DevicePolicyManager) c.getSystemService(Context.DEVICE_POLICY_SERVICE);
    }

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("gardien", Context.MODE_PRIVATE);
    }

    static boolean isOwner(Context c) {
        return dpm(c).isDeviceOwnerApp(c.getPackageName());
    }

    static boolean isLocked(Context c) {
        return prefs(c).getBoolean("locked", false);
    }

    static long maintenanceUntil(Context c) {
        return prefs(c).getLong("maint_until", 0);
    }

    static boolean inMaintenance(Context c) {
        return System.currentTimeMillis() < maintenanceUntil(c);
    }

    /** Le PC peut envoyer des commandes avant le premier verrouillage, ou pendant la maintenance. */
    static boolean acceptsCommands(Context c) {
        return !isLocked(c) || inMaintenance(c);
    }

    static Set<String> getSet(Context c, String key) {
        return new HashSet<>(prefs(c).getStringSet(key, Collections.<String>emptySet()));
    }

    static void putSet(Context c, String key, Set<String> value) {
        prefs(c).edit().putStringSet(key, new HashSet<>(value)).commit();
    }

    // ------------------------------------------------- verrouillage / PIN

    /**
     * Version de test (debug, émulateur) : le débogage USB reste permis pour que
     * les tests automatiques puissent continuer à parler au téléphone.
     * La version installée sur les vrais téléphones (release) bloque tout.
     */
    static boolean keepsDebugging(String restriction) {
        return BuildConfig.DEBUG && UserManager.DISALLOW_DEBUGGING_FEATURES.equals(restriction);
    }

    static void lock(Context c) {
        if (!isOwner(c)) return;
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        prefs(c).edit().putBoolean("locked", true).putLong("maint_until", 0).commit();
        cancelRelock(c);
        applyVisibility(c);
        d.setUninstallBlocked(a, c.getPackageName(), true);
        try {
            // Seul notre service d'accessibilité est permis (les autres peuvent tout lire / tout piloter).
            d.setPermittedAccessibilityServices(a, Collections.singletonList(c.getPackageName()));
        } catch (RuntimeException ignored) {
        }
        for (String r : LOCK_RESTRICTIONS) {
            if (keepsDebugging(r)) continue;
            try {
                d.addUserRestriction(a, r);
            } catch (RuntimeException ignored) {
            }
        }
    }

    /** Si la maintenance a expiré sans que l'alarme ait reverrouillé : on reverrouille. */
    static void healIfExpired(Context c) {
        if (isLocked(c) && !inMaintenance(c) && maintenanceUntil(c) != 0) lock(c);
    }

    static long maintenanceMillis(Context c) {
        long test = prefs(c).getLong("test_maint_ms", 0);
        return BuildConfig.DEBUG && test > 0 ? test : MAINTENANCE_MINUTES * 60_000L;
    }

    static long maintenanceLeft(Context c) {
        return Math.max(0, maintenanceUntil(c) - System.currentTimeMillis());
    }

    static void startMaintenance(Context c) {
        if (!isOwner(c)) return;
        long until = System.currentTimeMillis() + maintenanceMillis(c);
        prefs(c).edit().putLong("maint_until", until).commit();
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        for (String r : MAINTENANCE_LIFTED) {
            try {
                d.clearUserRestriction(a, r);
            } catch (RuntimeException ignored) {
            }
        }
        try {
            d.setGlobalSetting(a, Settings.Global.ADB_ENABLED, "1");
        } catch (RuntimeException ignored) {
            // Selon la version d'Android, il faut réactiver le débogage USB à la main.
        }
        scheduleRelock(c, until);
    }

    private static PendingIntent relockIntent(Context c) {
        return PendingIntent.getBroadcast(c, 0, new Intent(c, RelockReceiver.class),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    static void scheduleRelock(Context c, long at) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        try {
            if (Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()) {
                am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, relockIntent(c));
                return;
            }
        } catch (SecurityException ignored) {
        }
        am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, relockIntent(c));
    }

    static void cancelRelock(Context c) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        am.cancel(relockIntent(c));
    }

    static boolean hasPin(Context c) {
        return prefs(c).contains("pin_hash");
    }

    static void setPin(Context c, String pin) {
        String s = Pin.newSalt();
        prefs(c).edit().putString("pin_salt", s).putString("pin_hash", Pin.hash(s, pin))
                .putInt("pin_fail", 0).putLong("pin_block_until", 0).commit();
    }

    static boolean checkPin(Context c, String pin) {
        return Pin.matches(prefs(c).getString("pin_salt", null), prefs(c).getString("pin_hash", null), pin);
    }

    // ------------------------------------------------------ applis

    static Set<String> packagesFor(Context c, Intent i) {
        Set<String> out = new HashSet<>();
        for (ResolveInfo r : c.getPackageManager().queryIntentActivities(i, PackageManager.MATCH_ALL)) {
            if (r.activityInfo != null) out.add(r.activityInfo.packageName);
        }
        return out;
    }

    static Set<String> launchable(Context c) {
        return packagesFor(c, new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER));
    }

    static Set<String> homes(Context c) {
        return packagesFor(c, new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME));
    }

    /** Jamais cachés : écran d'accueil, le Gardien, et l'appli Téléphone (sinon plus d'appels). */
    static Set<String> alwaysVisible(Context c) {
        Set<String> keep = homes(c);
        keep.add(c.getPackageName());
        TelecomManager tm = c.getSystemService(TelecomManager.class);
        if (tm != null) {
            String dialer = tm.getDefaultDialerPackage();
            if (dialer != null) keep.add(dialer);
            String sys = tm.getSystemDialerPackage();
            if (sys != null) keep.add(sys);
        }
        return keep;
    }

    /** Applis capables d'ouvrir n'importe quel lien web = navigateurs. */
    static Set<String> browsers(Context c) {
        Set<String> out = packagesFor(c, new Intent(Intent.ACTION_VIEW, Uri.parse("http://example.com/"))
                .addCategory(Intent.CATEGORY_BROWSABLE));
        out.addAll(packagesFor(c, new Intent(Intent.ACTION_VIEW, Uri.parse("https://example.com/"))
                .addCategory(Intent.CATEGORY_BROWSABLE)));
        out.addAll(packagesFor(c, Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_BROWSER)));
        // On mémorise les navigateurs vus : une fois cachés, Android ne les liste plus.
        Set<String> seen = getSet(c, "browsers_seen");
        if (seen.addAll(out)) putSet(c, "browsers_seen", seen);
        return seen;
    }

    static Set<String> defaultAllowlist(Context c) {
        Set<String> out = new HashSet<>(Arrays.asList(KNOWN_APPS));
        out.add(c.getPackageName());

        TelecomManager tm = c.getSystemService(TelecomManager.class);
        if (tm != null && tm.getDefaultDialerPackage() != null) out.add(tm.getDefaultDialerPackage());
        String sms = Telephony.Sms.getDefaultSmsPackage(c);
        if (sms != null) out.add(sms);

        String[] categories = {
                Intent.CATEGORY_APP_CONTACTS,
                Intent.CATEGORY_APP_GALLERY,
                Intent.CATEGORY_APP_MESSAGING,
                Intent.CATEGORY_APP_CALCULATOR,
        };
        for (String cat : categories) {
            out.addAll(packagesFor(c, Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, cat)));
        }
        out.addAll(packagesFor(c, new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA)));
        out.addAll(packagesFor(c, new Intent(AlarmClock.ACTION_SHOW_ALARMS)));
        out.addAll(packagesFor(c, new Intent(Settings.ACTION_SETTINGS)));
        out.addAll(packagesFor(c, new Intent(Intent.ACTION_DIAL)));
        out.addAll(packagesFor(c, new Intent(Intent.ACTION_VIEW, ContactsContract.Contacts.CONTENT_URI)));

        // Jamais de navigateur par défaut.
        out.removeAll(browsers(c));
        return out;
    }

    /** Cache tout ce qui n'est pas autorisé, montre ce qui l'est. */
    static void applyVisibility(Context c) {
        if (!isOwner(c)) return;
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        Set<String> allow = getSet(c, "allow");
        Set<String> hidden = getSet(c, "hidden");
        Set<String> keep = alwaysVisible(c);

        Set<String> all = new HashSet<>(launchable(c));
        all.addAll(hidden);
        all.addAll(browsers(c));

        for (String p : all) {
            boolean show = keep.contains(p) || allow.contains(p);
            try {
                d.setApplicationHidden(a, p, !show);
                if (d.isApplicationHidden(a, p)) hidden.add(p);
                else hidden.remove(p);
            } catch (RuntimeException ignored) {
            }
        }
        putSet(c, "hidden", hidden);
        enforceLauncher(c);
        grantSelfNotifications(c);
    }

    /** Android 13+ : le Gardien doit détenir POST_NOTIFICATIONS pour poster les notifs neutres. */
    static void grantSelfNotifications(Context c) {
        if (Build.VERSION.SDK_INT < 33) return;
        try {
            dpm(c).setPermissionGrantState(admin(c), c.getPackageName(),
                    "android.permission.POST_NOTIFICATIONS",
                    DevicePolicyManager.PERMISSION_GRANT_STATE_GRANTED);
        } catch (RuntimeException ignored) {
        }
    }

    // ------------------------------------------------------ discrétion

    static boolean launcherOn(Context c) {
        return !getSet(c, "discreet").isEmpty() || prefs(c).getBoolean("launcher", false);
    }

    /** Active ou non l'écran d'accueil du Gardien (nécessaire pour cacher des icônes). */
    static void enforceLauncher(Context c) {
        if (!isOwner(c)) return;
        boolean on = launcherOn(c);
        ComponentName launcher = new ComponentName(c, Launcher.class);
        c.getPackageManager().setComponentEnabledSetting(launcher,
                on ? PackageManager.COMPONENT_ENABLED_STATE_ENABLED
                   : PackageManager.COMPONENT_ENABLED_STATE_DISABLED,
                PackageManager.DONT_KILL_APP);
        DevicePolicyManager d = dpm(c);
        ComponentName a = admin(c);
        if (on) {
            IntentFilter home = new IntentFilter(Intent.ACTION_MAIN);
            home.addCategory(Intent.CATEGORY_HOME);
            home.addCategory(Intent.CATEGORY_DEFAULT);
            try {
                d.addPersistentPreferredActivity(a, home, launcher);
            } catch (RuntimeException ignored) {
            }
        } else {
            try {
                d.clearPackagePersistentPreferredActivities(a, c.getPackageName());
            } catch (RuntimeException ignored) {
            }
        }
    }

    /** État complet pour l'appli PC, en JSON encodé en base64. */
    static String statusBase64(Context c) {
        JSONObject o = new JSONObject();
        try {
            boolean owner = isOwner(c);
            o.put("owner", owner);
            o.put("locked", isLocked(c));
            o.put("pin", hasPin(c));
            o.put("maintenance", inMaintenance(c));
            o.put("maint_until", maintenanceUntil(c));
            o.put("maint_left_ms", maintenanceLeft(c));
            o.put("debug", BuildConfig.DEBUG);
            o.put("launcher", launcherOn(c));
            PackageManager pm = c.getPackageManager();
            try {
                o.put("version", pm.getPackageInfo(c.getPackageName(), 0).versionName);
            } catch (PackageManager.NameNotFoundException ignored) {
            }

            Set<String> allow = getSet(c, "allow");
            Set<String> discreet = getSet(c, "discreet");
            Set<String> browsers = browsers(c);
            Set<String> keep = alwaysVisible(c);
            Set<String> all = new TreeSet<>(launchable(c));
            all.addAll(getSet(c, "hidden"));
            all.addAll(allow);
            all.addAll(browsers);

            JSONArray arr = new JSONArray();
            for (String p : all) {
                ApplicationInfo ai;
                try {
                    ai = pm.getApplicationInfo(p, PackageManager.MATCH_UNINSTALLED_PACKAGES);
                } catch (PackageManager.NameNotFoundException e) {
                    continue;
                }
                boolean hidden = false;
                if (owner) {
                    try {
                        hidden = dpm(c).isApplicationHidden(admin(c), p);
                    } catch (RuntimeException ignored) {
                    }
                }
                JSONObject x = new JSONObject();
                x.put("pkg", p);
                x.put("label", String.valueOf(pm.getApplicationLabel(ai)));
                x.put("allowed", allow.contains(p) || keep.contains(p));
                x.put("visible", !hidden);
                x.put("browser", browsers.contains(p));
                x.put("system", (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0);
                x.put("protected", keep.contains(p));
                x.put("discreet", discreet.contains(p));
                arr.put(x);
            }
            o.put("apps", arr);
        } catch (Exception e) {
            try {
                o.put("error", String.valueOf(e));
            } catch (Exception ignored) {
            }
        }
        return Base64.encodeToString(o.toString().getBytes(StandardCharsets.UTF_8), Base64.NO_WRAP);
    }
}
