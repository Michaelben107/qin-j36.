#!/usr/bin/env python3
"""Qin J36 – appli PC pour configurer le Gardien (visible / caché, ajout d'applis, verrouillage)."""

import base64
import json
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

APP_PKG = "com.qin.gardien"
RECEIVER = f"{APP_PKG}/.CommandReceiver"
ACTION = f"{APP_PKG}.CMD"
ADMIN = f"{APP_PKG}/.AdminReceiver"
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


# ----------------------------------------------------------------- adb

def base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_adb():
    for name in ("adb.exe", "adb"):
        p = os.path.join(base_dir(), "platform-tools", name)
        if os.path.isfile(p):
            return p
    return "adb"


def find_apk():
    p = os.path.join(base_dir(), "gardien.apk")
    return p if os.path.isfile(p) else None


def adb(*args, timeout=120):
    try:
        r = subprocess.run([find_adb(), *args], capture_output=True, text=True, timeout=timeout,
                           creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except FileNotFoundError:
        return 127, "adb introuvable : le dossier platform-tools doit être à côté de QinKosher.exe."
    except subprocess.TimeoutExpired:
        return 124, "Délai dépassé."


def device_state():
    _, out = adb("devices")
    states = [line.split()[1] for line in out.splitlines() if "\t" in line and len(line.split()) >= 2]
    if "device" in states:
        return "device"
    if "unauthorized" in states:
        return "unauthorized"
    return "none"


def send(cmd, arg=None):
    """Envoie une commande au Gardien. Retourne (ok, données)."""
    args = ["shell", "am", "broadcast", "-n", RECEIVER, "-a", ACTION, "--es", "cmd", cmd]
    if arg is not None:
        args += ["--es", "arg", arg]
    _, out = adb(*args)
    m = re.search(r'result=(-?\d+)(?:, data="(.*)")?', out, re.S)
    if not m:
        return False, out
    return m.group(1) == "1", (m.group(2) or "").strip()


def status():
    ok, data = send("STATUS")
    if not ok:
        return None
    try:
        return json.loads(base64.b64decode(data).decode("utf-8"))
    except Exception:
        return None


def list_packages():
    _, out = adb("shell", "pm", "list", "packages")
    return {line[8:].strip() for line in out.splitlines() if line.startswith("package:")}


# ----------------------------------------------------------------- interface

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Qin J36 – Contrôle כשר")
        self.geometry("960x660")
        self.minsize(760, 500)
        self.apps = {}
        self.busy = False

        style = ttk.Style(self)
        try:
            style.theme_use("vista" if os.name == "nt" else "clam")
        except tk.TclError:
            pass
        style.configure("Big.TButton", font=("Segoe UI", 10, "bold"))

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        self.state_lbl = ttk.Label(top, text="…", font=("Segoe UI", 11, "bold"), wraplength=760)
        self.state_lbl.pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="⟳ Rafraîchir", command=self.refresh).pack(side="right")

        mid = ttk.Frame(self, padding=(10, 0))
        mid.pack(fill="both", expand=True)
        cols = (("etat", "État", 110), ("nom", "Application", 260), ("pkg", "Paquet", 340), ("type", "Type", 120))
        self.tree = ttk.Treeview(mid, columns=[c[0] for c in cols], show="headings", selectmode="extended")
        for key, title, width in cols:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        sb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.tag_configure("on", foreground="#0a7a28")
        self.tree.tag_configure("off", foreground="#a01010")
        self.tree.bind("<Double-1>", lambda e: self.toggle())

        bar = ttk.Frame(self, padding=10)
        bar.pack(fill="x")
        rows = [
            [("✔ Rendre visible", lambda: self.set_visible(True)),
             ("✖ Cacher", lambda: self.set_visible(False)),
             ("＋ Ajouter une application (.apk)", self.add_apk)],
            [("① Première installation", self.first_install),
             ("Changer le PIN", self.change_pin),
             ("Mettre à jour le Gardien", self.update_gardien)],
            [("Enregistrer le profil", self.save_profile),
             ("Charger un profil", self.load_profile),
             ("🔒 Verrouiller le téléphone", self.lock_phone)],
        ]
        for r, row in enumerate(rows):
            for c, (text, fn) in enumerate(row):
                ttk.Button(bar, text=text, command=fn, style="Big.TButton").grid(
                    row=r, column=c, sticky="ew", padx=4, pady=3)
        for c in range(3):
            bar.columnconfigure(c, weight=1)

        self.log = tk.Text(self, height=6, font=("Consolas", 9), state="disabled")
        self.log.pack(fill="x", padx=10, pady=(0, 10))

        self.after(300, self.refresh)

    # -------- outils

    def write_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_state(self, text, color="black"):
        self.state_lbl.configure(text=text, foreground=color)

    def bg(self, work, done=None):
        """Lance une opération adb sans bloquer la fenêtre."""
        if self.busy:
            return
        self.busy = True
        self.configure(cursor="watch")

        def run():
            try:
                res = work()
            except Exception as e:  # noqa: BLE001
                res = e
            self.after(0, finish, res)

        def finish(res):
            self.busy = False
            self.configure(cursor="")
            if isinstance(res, Exception):
                self.write_log(f"Erreur : {res}")
                messagebox.showerror("Erreur", str(res))
            elif done:
                done(res)

        threading.Thread(target=run, daemon=True).start()

    def ask_pin(self):
        while True:
            a = simpledialog.askstring("Code PIN", "Choisissez le code PIN (4 à 12 chiffres) :", show="•", parent=self)
            if a is None:
                return None
            if not re.fullmatch(r"\d{4,12}", a):
                messagebox.showwarning("PIN", "Uniquement des chiffres, entre 4 et 12.")
                continue
            b = simpledialog.askstring("Code PIN", "Retapez le code PIN :", show="•", parent=self)
            if b is None:
                return None
            if a == b:
                return a
            messagebox.showwarning("PIN", "Les deux codes ne sont pas identiques.")

    # -------- actions

    def refresh(self):
        def work():
            st = device_state()
            return st, (status() if st == "device" else None)

        def done(res):
            st, s = res
            self.tree.delete(*self.tree.get_children())
            self.apps = {}
            if st == "none":
                self.set_state("Aucun téléphone détecté. Branchez-le avec le débogage USB activé.\n"
                               "S'il est verrouillé : entrez le PIN dans l'appli Gardien du téléphone.", "#a01010")
                return
            if st == "unauthorized":
                self.set_state("Sur l'écran du téléphone, acceptez « Autoriser le débogage USB ».", "#b06000")
                return
            if s is None:
                self.set_state("Téléphone connecté. Le Gardien n'est pas installé → « ① Première installation ».",
                               "#b06000")
                return
            if not s.get("owner"):
                self.set_state("Gardien installé mais pas propriétaire de l'appareil → « ① Première installation ».",
                               "#b06000")
            elif s.get("locked") and s.get("maintenance"):
                self.set_state("Téléphone en maintenance (PIN entré). Faites vos changements, "
                               "puis « 🔒 Verrouiller ».", "#0a5aa0")
            elif not s.get("locked"):
                self.set_state("Mode installation : pas encore verrouillé. Vérifiez la liste, connectez "
                               "Gmail / WhatsApp, puis « 🔒 Verrouiller ».", "#0a5aa0")
            else:
                self.set_state("Téléphone protégé ✓", "#0a7a28")
            if s.get("error"):
                self.write_log("Gardien : " + s["error"])

            apps = sorted(s.get("apps", []), key=lambda a: (not a.get("allowed"), a.get("label", "").lower()))
            for a in apps:
                self.apps[a["pkg"]] = a
                etat = "✔ Visible" if a.get("allowed") else "✖ Caché"
                if a.get("protected"):
                    typ = "Protégée"
                elif a.get("browser"):
                    typ = "Navigateur ⚠"
                elif a.get("system"):
                    typ = "Système"
                else:
                    typ = "Ajoutée"
                self.tree.insert("", "end", iid=a["pkg"], values=(etat, a.get("label", ""), a["pkg"], typ),
                                 tags=("on" if a.get("allowed") else "off",))
            self.write_log(f"Gardien {s.get('version', '?')} – {len(apps)} applis.")

        self.bg(work, done)

    def command(self, name, arg=None, refresh=True, quiet=False):
        def done(res):
            ok, data = res
            self.write_log(f"{name} : {data}")
            if not ok and not quiet:
                messagebox.showwarning("Refusé", data or "Pas de réponse du Gardien.")
            if refresh:
                self.refresh()

        self.bg(lambda: send(name, arg), done)

    def toggle(self):
        sel = self.tree.selection()
        if sel:
            self.set_visible(not self.apps.get(sel[0], {}).get("allowed"))

    def set_visible(self, show):
        sel = [p for p in self.tree.selection() if not self.apps.get(p, {}).get("protected")]
        if not sel:
            messagebox.showinfo("Sélection", "Sélectionnez une ou plusieurs applis dans la liste.")
            return
        if show and any(self.apps.get(p, {}).get("browser") for p in sel):
            if not messagebox.askyesno("Attention", "Un navigateur donne accès à tout Internet.\n\nLe rendre visible quand même ?"):
                return
        self.command("ALLOW" if show else "DENY", ",".join(sel))

    def add_apk(self):
        paths = filedialog.askopenfilenames(title="Choisir une ou plusieurs applis",
                                            filetypes=[("Applis Android", "*.apk"), ("Tous les fichiers", "*.*")])
        if not paths:
            return

        def work():
            logs = []
            before = list_packages()
            for p in paths:
                _, out = adb("install", "-r", p, timeout=600)
                last = out.splitlines()[-1] if out else "?"
                logs.append(f"{os.path.basename(p)} : {last}")
            new = sorted(list_packages() - before)
            if new:
                ok, data = send("ALLOW", ",".join(new))
                logs.append(f"Autorisées : {', '.join(new)} → {data}")
            return logs

        def done(logs):
            for line in logs:
                self.write_log(line)
            if any("INSTALL_FAILED" in l or "restricted" in l.lower() for l in logs):
                messagebox.showwarning("Installation", "Une installation a échoué (voir le journal).\n"
                                       "Si le téléphone est verrouillé, entrez d'abord le PIN dans l'appli Gardien.")
            self.refresh()

        self.bg(work, done)

    def first_install(self):
        apk = find_apk()
        if not apk:
            messagebox.showerror("Gardien", "gardien.apk introuvable à côté de QinKosher.exe.")
            return
        if not messagebox.askyesno(
                "Première installation",
                "Avant de continuer :\n\n"
                "• le téléphone doit être réinitialisé (paramètres d'usine) ;\n"
                "• AUCUN compte (Google ou autre) ne doit être ajouté ;\n"
                "• le débogage USB doit être activé et autorisé.\n\nContinuer ?"):
            return
        pin = self.ask_pin()
        if not pin:
            return

        def work():
            logs = []
            _, out = adb("install", "-r", apk, timeout=300)
            logs.append("Installation : " + out)
            if "Success" not in out:
                return logs, False
            _, out = adb("shell", "dpm", "set-device-owner", ADMIN)
            logs.append("Propriétaire de l'appareil : " + out)
            if "Success" not in out and "already" not in out.lower():
                return logs, False
            for name, arg in (("SET_PIN", pin), ("INIT", None)):
                ok, data = send(name, arg)
                logs.append(f"{name} : {data}")
                if not ok:
                    return logs, False
            return logs, True

        def done(res):
            logs, ok = res
            for line in logs:
                self.write_log(line)
            if ok:
                messagebox.showinfo(
                    "Installé",
                    "Le Gardien est installé et les applis non autorisées sont cachées.\n\n"
                    "1. Vérifiez la liste (double-clic pour changer).\n"
                    "2. Connectez maintenant Gmail, WhatsApp, Waze sur le téléphone.\n"
                    "3. Cliquez « 🔒 Verrouiller le téléphone ».")
            else:
                messagebox.showerror(
                    "Échec",
                    "L'installation a échoué (voir le journal en bas).\n\n"
                    "Si le message parle de comptes (accounts), supprimez tous les comptes "
                    "du téléphone ou réinitialisez-le, puis recommencez.")
            self.refresh()

        self.bg(work, done)

    def change_pin(self):
        pin = self.ask_pin()
        if pin:
            self.command("SET_PIN", pin, refresh=False)

    def update_gardien(self):
        apk = find_apk()
        if not apk:
            messagebox.showerror("Gardien", "gardien.apk introuvable à côté de QinKosher.exe.")
            return

        def done(res):
            self.write_log("Mise à jour du Gardien : " + res[1])
            self.refresh()

        self.bg(lambda: adb("install", "-r", apk, timeout=300), done)

    def save_profile(self):
        allowed = sorted(p for p, a in self.apps.items() if a.get("allowed"))
        if not allowed:
            messagebox.showinfo("Profil", "Rien à enregistrer : branchez d'abord un téléphone configuré.")
            return
        path = filedialog.asksaveasfilename(title="Enregistrer le profil", defaultextension=".json",
                                            initialfile="profil-qin.json", filetypes=[("Profil", "*.json")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"allow": allowed}, f, indent=2, ensure_ascii=False)
            self.write_log(f"Profil enregistré : {path} ({len(allowed)} applis)")

    def load_profile(self):
        path = filedialog.askopenfilename(title="Charger un profil", filetypes=[("Profil", "*.json")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                allowed = json.load(f)["allow"]
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("Profil", f"Fichier invalide : {e}")
            return
        self.command("SET_ALLOW", ",".join(allowed))

    def lock_phone(self):
        if not messagebox.askyesno(
                "Verrouiller",
                "Après le verrouillage, le PC ne pourra plus communiquer avec le téléphone.\n"
                "Pour le modifier plus tard, il faudra entrer le PIN dans l'appli Gardien.\n\n"
                "Avez-vous bien noté le PIN ?"):
            return

        def done(res):
            ok, data = res
            if not ok and ("PIN" in data or "REFUSE" in data):
                self.write_log("LOCK : " + data)
                messagebox.showwarning("Verrouiller", data)
                return
            self.write_log("LOCK : " + (data or "connexion coupée (normal)"))
            self.set_state("Téléphone verrouillé 🔒", "#0a7a28")
            self.tree.delete(*self.tree.get_children())

        self.bg(lambda: send("LOCK"), done)


if __name__ == "__main__":
    App().mainloop()
