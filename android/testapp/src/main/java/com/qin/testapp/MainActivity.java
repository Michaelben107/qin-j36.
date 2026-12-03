package com.qin.testapp;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;

/**
 * Appli de test (émulateur). Deux usages, par des extras :
 *  - "attack" : essaie d'envoyer un ordre au Gardien (doit être ignoré).
 *  - "notify" : poste une notification avec un contenu « secret », pour vérifier
 *    que le Gardien la remplace par une notification neutre quand l'appli est discrète.
 */
public class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        String target = getIntent().getStringExtra("attack");
        if (target != null) {
            Intent i = new Intent("com.qin.gardien.CMD");
            i.setComponent(new ComponentName("com.qin.gardien", "com.qin.gardien.CommandReceiver"));
            i.putExtra("cmd", "ALLOW");
            i.putExtra("arg", target);
            sendBroadcast(i);
            sendBroadcast(new Intent(i).putExtra("cmd", "SET_PIN").putExtra("arg", "0000"));
        }
        if (getIntent().hasExtra("notify")) {
            NotificationManager nm = getSystemService(NotificationManager.class);
            nm.createNotificationChannel(new NotificationChannel("t", "t", NotificationManager.IMPORTANCE_HIGH));
            Notification n = new Notification.Builder(this, "t")
                    .setSmallIcon(android.R.drawable.ic_dialog_info)
                    .setContentTitle("CONTENU-SECRET-TITRE")
                    .setContentText("CONTENU-SECRET-TEXTE")
                    .build();
            nm.notify(42, n);
        }
        finish();
    }
}
