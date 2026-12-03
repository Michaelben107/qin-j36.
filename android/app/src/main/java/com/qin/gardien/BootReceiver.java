package com.qin.gardien;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Au démarrage : on réapplique la protection (et on referme une maintenance expirée). */
public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent intent) {
        if (!Policy.isOwner(c)) return;
        if (Policy.isLocked(c)) {
            if (Policy.inMaintenance(c)) Policy.scheduleRelock(c, Policy.maintenanceUntil(c));
            else Policy.lock(c);
        } else {
            Policy.applyVisibility(c);
        }
    }
}
