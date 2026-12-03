package com.qin.gardien;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;

import java.util.HashSet;
import java.util.Set;

/**
 * Notifications discrètes.
 *
 * Pour les applis marquées « discrètes » (WhatsApp, Gmail…), on retire leur
 * notification d'origine et on la remplace par une notification neutre du
 * Gardien (« Nouveau message »), sans nom d'appli ni contenu. En touchant la
 * notification, l'appli s'ouvre normalement.
 *
 * Les autres applis ne sont pas touchées. Rien n'est lu ni enregistré : on ne
 * fait que masquer le titre et le texte.
 */
public class NotifHider extends NotificationListenerService {

    static final String CHANNEL = "discret";
    private static final int BASE_ID = 710000;

    private boolean connected = false;

    @Override
    public void onListenerConnected() {
        connected = true;
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm != null && nm.getNotificationChannel(CHANNEL) == null) {
            NotificationChannel ch = new NotificationChannel(CHANNEL, getString(R.string.discreet_channel),
                    NotificationManager.IMPORTANCE_HIGH);
            ch.setShowBadge(true);
            nm.createNotificationChannel(ch);
        }
        // Rattrape les notifications déjà présentes.
        StatusBarNotification[] active = getActiveNotifications();
        if (active != null) {
            for (StatusBarNotification sbn : active) handle(sbn);
        }
    }

    @Override
    public void onListenerDisconnected() {
        connected = false;
    }

    @Override
    public void onNotificationPosted(StatusBarNotification sbn) {
        handle(sbn);
    }

    private void handle(StatusBarNotification sbn) {
        if (!connected || sbn == null) return;
        String pkg = sbn.getPackageName();
        if (pkg == null || pkg.equals(getPackageName())) return;      // jamais nos propres notifs
        if (!Policy.getSet(this, "discreet").contains(pkg)) return;    // seulement les applis discrètes
        Notification n = sbn.getNotification();
        if (n != null && (n.flags & Notification.FLAG_ONGOING_EVENT) != 0) return;  // pas les notifs permanentes
        if (n != null && (n.flags & Notification.FLAG_GROUP_SUMMARY) != 0) {
            cancelNotification(sbn.getKey());
            return;
        }
        // On retire l'originale et on pose une notification neutre à sa place.
        cancelNotification(sbn.getKey());
        postNeutral(pkg);
    }

    private void postNeutral(String pkg) {
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (nm == null) return;
        int id = BASE_ID + (pkg.hashCode() & 0xffff);

        PendingIntent open = null;
        Intent launch = getPackageManager().getLaunchIntentForPackage(pkg);
        if (launch != null) {
            launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            open = PendingIntent.getActivity(this, id, launch,
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        }

        Notification n = new Notification.Builder(this, CHANNEL)
                .setSmallIcon(android.R.drawable.ic_dialog_email)
                .setContentTitle(getString(R.string.discreet_new_message))
                .setContentText(getString(R.string.discreet_tap_to_open))
                .setAutoCancel(true)
                .setContentIntent(open)
                .build();
        nm.notify(id, n);
    }

    /** Appelé par le Gardien quand une appli n'est plus discrète : efface les notifs neutres en attente. */
    static void clearFor(Context c, Set<String> packages) {
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null) return;
        Set<String> all = packages != null ? packages : new HashSet<>();
        for (String pkg : all) nm.cancel(BASE_ID + (pkg.hashCode() & 0xffff));
    }
}
