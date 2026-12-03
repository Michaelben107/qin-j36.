package com.qin.gardien;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Fin des 10 minutes : tout se reverrouille. */
public class RelockReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent intent) {
        if (Policy.isLocked(c)) Policy.lock(c);
    }
}
