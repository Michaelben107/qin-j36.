package com.qin.gardien;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

import java.util.HashSet;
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
        Policy.healIfExpired(c);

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
                    if (!Pin.isValid(arg)) {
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
                    for (String p : Pin.packages(arg)) {
                        if (cmd.equals("ALLOW")) allow.add(p);
                        else if (!p.equals(c.getPackageName())) allow.remove(p);
                    }
                    Policy.putSet(c, "allow", allow);
                    Policy.applyVisibility(c);
                    break;
                }

                case "SET_ALLOW": {
                    Set<String> allow = new HashSet<>(Pin.packages(arg));
                    allow.add(c.getPackageName());
                    Policy.putSet(c, "allow", allow);
                    Policy.applyVisibility(c);
                    break;
                }

                case "APPLY":
                    Policy.applyVisibility(c);
                    break;

                case "DISCREET": {
                    // Icône cachée + notifications neutres. L'appli reste autorisée (elle fonctionne).
                    Set<String> discreet = Policy.getSet(c, "discreet");
                    Set<String> allow = Policy.getSet(c, "allow");
                    for (String p : Pin.packages(arg)) {
                        discreet.add(p);
                        allow.add(p);
                    }
                    Policy.putSet(c, "discreet", discreet);
                    Policy.putSet(c, "allow", allow);
                    Policy.applyVisibility(c);
                    break;
                }

                case "UNDISCREET": {
                    Set<String> discreet = Policy.getSet(c, "discreet");
                    Set<String> removed = new HashSet<>(Pin.packages(arg));
                    discreet.removeAll(removed);
                    Policy.putSet(c, "discreet", discreet);
                    NotifHider.clearFor(c, removed);
                    Policy.applyVisibility(c);
                    break;
                }

                case "LOCK":
                    if (!Policy.hasPin(c)) {
                        reply(0, "Definissez d'abord un PIN");
                        return;
                    }
                    // Répondre avant : le verrouillage coupe la connexion ADB.
                    reply(1, "OK");
                    Policy.lock(c);
                    return;

                case "TEST_MAINT_MS":
                    // Uniquement dans la version de test (émulateur) : maintenance courte.
                    if (!BuildConfig.DEBUG) {
                        reply(0, "Commande inconnue: " + cmd);
                        return;
                    }
                    Policy.prefs(c).edit().putLong("test_maint_ms", Long.parseLong(arg == null ? "0" : arg)).commit();
                    break;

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
}
