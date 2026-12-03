package com.qin.testapp;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;

/**
 * Lancée avec l'extra « attack », elle essaie d'envoyer un ordre au Gardien
 * (rendre Chrome visible). Le test vérifie que l'ordre est ignoré.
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
            Intent j = new Intent(i).putExtra("cmd", "SET_PIN").putExtra("arg", "0000");
            sendBroadcast(j);
        }
        finish();
    }
}
