package com.qin.gardien;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Commandes de l'appli PC, envoyées par :
 *   adb shell am broadcast -n com.qin.gardien/.CommandReceiver -a com.qin.gardien.CMD --es cmd NOM [--es arg VALEUR]
 *
 * Protégé par android.permission.DUMP : seul le shell ADB peut l'appeler.
 * Une fois le téléphone verrouillé, seules les commandes STATUS passent,
 * sauf pendant les 10 minutes ouvertes par le PIN.
 */
public class CommandReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context c, Intent intent) {
        String cmd = intent.getStringExtra("cmd");
        String arg = intent.getStringExtra("arg");
        if (cmd == null) cmd = "";

        if (cmd.equals("STATUS")) {
            reply(1, Policy.statusBase64(c));
            return;
        }
        if (!Policy.acceptsCommands(c)) {
            reply(0, "REFUSE: telephone verrouille, entrez le PIN dans l'appli Gardien");
            return;
        }
        if (!Policy.isOwner(c)) {
            reply(0, "REFUSE: le Gardien n'est pas proprietaire de l'appareil");
            return;
        }

        try {
            switch (cmd) {
                case "SET_PIN":
                    if (arg == null || !arg.matches("\\d{4,12}")) {
                        reply(0, "PIN invalide (4 a 12 chiffres)");
                        return;
                    }
                    Policy.setPin(c, arg);
                    break;

                case "INIT":
                    Policy.putSet(c, "allow", Policy.defaultAllowlist(c));
                    Policy.applyVisibility(c);
                    break;

                case "ALLOW":
                case "DENY": {
                    Set<String> allow = Policy.getSet(c, "allow");
                    for (String p : split(arg)) {
                        if (cmd.equals("ALLOW")) allow.add(p);
                        else if (!p.equals(c.getPackageName())) allow.remove(p);
                    }
                    Policy.putSet(c, "allow", allow);
                    Policy.applyVisibility(c);
                    break;
                }

                case "SET_ALLOW": {
                    Set<String> allow = new HashSet<>(split(arg));
                    allow.add(c.getPackageName());
                    Policy.putSet(c, "allow", allow);
                    Policy.applyVisibility(c);
                    break;
                }

                case "APPLY":
                    Policy.applyVisibility(c);
                    break;

                case "LOCK":
                    if (!Policy.hasPin(c)) {
                        reply(0, "Definissez d'abord un PIN");
                        return;
                    }
                    // Répondre avant : le verrouillage coupe la connexion ADB.
                    reply(1, "OK");
                    Policy.lock(c);
                    return;

                default:
                    reply(0, "Commande inconnue: " + cmd);
                    return;
            }
            reply(1, "OK");
        } catch (RuntimeException e) {
            reply(0, "ERREUR: " + e);
        }
    }

    private void reply(int code, String data) {
        setResultCode(code);
        setResultData(data);
    }

    private static List<String> split(String arg) {
        List<String> out = new ArrayList<>();
        if (arg == null) return out;
        for (String p : arg.split(",")) {
            p = p.trim();
            if (!p.isEmpty()) out.add(p);
        }
        return out;
    }
}
