"""Fenêtre principale."""

from __future__ import annotations

import os
import time
from typing import Callable, Optional

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QProgressBar, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from ..i18n import tr
from .. import __version__, i18n, profiles
from ..adb import Adb
from ..gardien import BUNDLE_EXT, PKG, Gardien, GardienError, InstallReport, Status
from . import icons, theme as T
from .widgets import (AppRow, ConfirmDialog, PinDialog, Seal, Segmented, StepRow, ToastHost, hline, label)
from .worker import Runner

APK_FILTER = tr("Applis Android (*.apk *.xapk *.apks *.apkm)")
STATUS_EVERY = 6.0  # secondes entre deux lectures d'état quand le téléphone est branché


class MainWindow(QMainWindow):
    def __init__(self, adb: Adb, apk_path: Optional[str] = None, poll_ms: int = 1500):
        super().__init__()
        self.adb = adb
        self.gardien = Gardien(adb)
        self.apk = apk_path
        self.poll_ms = poll_ms
        self.runner = Runner(self)
        self.device = "none"
        self.status: Optional[Status] = None
        self.known_locked = False
        self.rows: dict[str, AppRow] = {}
        self._polling = False
        self._need_status = True
        self._last_status = 0.0
        self._maint_deadline = 0.0

        self.setWindowTitle(tr("Qin J36 – Gardien"))
        self.setWindowIcon(icons.app_icon())
        self.resize(1160, 760)
        self.setMinimumSize(940, 620)
        self.setAcceptDrops(True)

        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._build_sidebar())
        h.addWidget(self._build_content(), 1)
        self.setCentralWidget(root)

        self.runner.busyChanged.connect(self.busy.setVisible)
        QShortcut(QKeySequence("F5"), self, activated=self.refresh)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.go("apps"), self.search.setFocus()))
        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.add_apps)

        self.poll_timer = QTimer(self, interval=poll_ms, timeout=self.poll)
        self.poll_timer.start()
        self.tick = QTimer(self, interval=1000, timeout=self._tick)
        self.tick.start()
        QTimer.singleShot(0, self.poll)
        self.update_all()

    # ================================================================== construction

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(248)
        v = QVBoxLayout(side)
        v.setContentsMargins(20, 26, 20, 18)
        v.setSpacing(0)

        v.addWidget(label("Qin J36", "Brand"))
        v.addSpacing(2)
        v.addWidget(label(tr("Contrôle du téléphone"), "BrandSub"))
        v.addSpacing(26)

        self.seal = Seal()
        v.addWidget(self.seal, 0, Qt.AlignHCenter)
        v.addSpacing(10)
        self.seal_caption = label("", "SideCaption")
        self.seal_caption.setAlignment(Qt.AlignCenter)
        self.seal_caption.setWordWrap(True)
        v.addWidget(self.seal_caption)
        v.addSpacing(28)

        self.nav = QButtonGroup(self)
        self.nav_buttons: dict[str, QPushButton] = {}
        for key, text, ic in (("apps", tr("Applications"), "apps"), ("install", tr("Installation"), "install"),
                              ("discreet", tr("Discrétion"), "incognito"),
                              ("security", tr("Sécurité"), "shield"), ("profiles", tr("Profils"), "layers")):
            b = QPushButton(text)
            b.setObjectName("NavButton")
            b.setIcon(icons.icon(ic, "#FFFFFF", 18))
            b.setIconSize(QSize(18, 18))
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav.addButton(b)
            self.nav_buttons[key] = b
            v.addWidget(b)
            v.addSpacing(4)
        v.addStretch()
        langs = QHBoxLayout()
        langs.setSpacing(4)
        self.lang_buttons: dict[str, QPushButton] = {}
        for code, text in (("fr", "FR"), ("en", "EN"), ("he", "עב")):
            b = QPushButton(text)
            b.setObjectName("LangButton")
            b.setCheckable(True)
            b.setChecked(code == i18n.lang())
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(i18n.LANGS[code])
            b.clicked.connect(lambda _=False, c=code: self.switch_language(c))
            langs.addWidget(b)
            self.lang_buttons[code] = b
        langs.addStretch()
        v.addLayout(langs)
        v.addSpacing(10)
        self.side_foot = label("", "SideFoot")
        self.side_foot.setWordWrap(True)
        v.addWidget(self.side_foot)
        return side

    def _build_content(self) -> QWidget:
        self.content = QFrame()
        self.content.setObjectName("Content")
        v = QVBoxLayout(self.content)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.busy = QProgressBar()
        self.busy.setObjectName("BusyLine")
        self.busy.setRange(0, 0)
        self.busy.setFixedHeight(3)
        self.busy.setTextVisible(False)
        self.busy.setVisible(False)
        v.addWidget(self.busy)
        top_gap = QWidget()
        top_gap.setFixedHeight(0)
        v.addWidget(top_gap)

        self.pages = QStackedWidget()
        self.page_index: dict[str, int] = {}
        for key, builder in (("apps", self._page_apps), ("install", self._page_install),
                             ("discreet", self._page_discreet),
                             ("security", self._page_security), ("profiles", self._page_profiles)):
            w = builder()
            self.page_index[key] = self.pages.addWidget(w)
        v.addWidget(self.pages, 1)
        self.toasts = ToastHost(self.content)
        self.go("apps")
        return self.content

    def _page(self, title: str, sub: str, right: Optional[list[QWidget]] = None):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(40, 30, 40, 30)
        v.setSpacing(0)
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(4)
        t = label(title, "PageTitle")
        s = label(sub, "PageSub")
        col.addWidget(t)
        col.addWidget(s)
        head.addLayout(col, 1)
        for w in right or []:
            head.addWidget(w, 0, Qt.AlignBottom)
        v.addLayout(head)
        v.addSpacing(22)
        return page, v, s

    def _icon_button(self, name: str, tip: str, slot: Callable) -> QPushButton:
        b = QPushButton()
        b.setObjectName("IconButton")
        b.setIcon(icons.icon(name, T.MUTED, 18))
        b.setIconSize(QSize(18, 18))
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _primary(self, text: str, ic: str, slot: Callable) -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("Primary")
        b.setIcon(icons.icon(ic, "#FFFFFF", 16))
        b.setIconSize(QSize(16, 16))
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _secondary(self, text: str, slot: Callable) -> QPushButton:
        b = QPushButton(text)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    # ---------------------------------------------------------------- Applications

    def _page_apps(self) -> QWidget:
        self.btn_refresh = self._icon_button("refresh", tr("Actualiser (F5)"), self.refresh)
        self.btn_add = self._primary(tr("Ajouter des applis"), "plus", self.add_apps)
        page, v, self.apps_sub = self._page(tr("Applications"), "", [self.btn_refresh, self.btn_add])

        self.banner = QFrame()
        self.banner.setObjectName("Banner")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(16, 12, 12, 12)
        self.banner_icon = QLabel()
        self.banner_icon.setPixmap(icons.pixmap("alert", "#8A5A12", 18))
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        self.banner_btn = QPushButton(tr("Verrouiller maintenant"))
        self.banner_btn.clicked.connect(self.lock_phone)
        bl.addWidget(self.banner_icon, 0, Qt.AlignTop)
        bl.addSpacing(6)
        bl.addWidget(self.banner_text, 1)
        bl.addWidget(self.banner_btn)
        self.banner.setVisible(False)
        v.addWidget(self.banner)
        self.banner_gap = QWidget()
        self.banner_gap.setFixedHeight(14)
        self.banner_gap.setVisible(False)
        v.addWidget(self.banner_gap)

        self.tools = QWidget()
        tools = QHBoxLayout(self.tools)
        tools.setContentsMargins(0, 0, 0, 14)
        self.search = QLineEdit()
        self.search.setObjectName("Search")
        self.search.setPlaceholderText(tr("Rechercher une appli"))
        self.search.setClearButtonEnabled(True)
        self.search.addAction(QAction(icons.icon("search", T.FAINT, 16), "", self.search),
                              QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self.apply_filter)
        tools.addWidget(self.search, 1)
        tools.addSpacing(12)
        self.filter = Segmented([("all", tr("Toutes")), ("visible", tr("Visibles")), ("hidden", tr("Cachées")),
                                 ("browsers", tr("Navigateurs"))])
        self.filter.changed.connect(lambda _k: self.apply_filter())
        tools.addWidget(self.filter)
        v.addWidget(self.tools)

        self.apps_stack = QStackedWidget()
        # liste
        self.list_card = QFrame()
        self.list_card.setObjectName("ListCard")
        lc = QVBoxLayout(self.list_card)
        lc.setContentsMargins(1, 6, 1, 6)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rows_host = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_host)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(0)
        self.no_match = label(tr("Aucune appli ne correspond."), "Muted")
        self.no_match.setAlignment(Qt.AlignCenter)
        self.no_match.setMinimumHeight(120)
        self.rows_layout.addWidget(self.no_match)
        self.rows_layout.addStretch()
        self.scroll.setWidget(self.rows_host)
        lc.addWidget(self.scroll)
        self.apps_stack.addWidget(self.list_card)
        # écran vide
        self.empty = QFrame()
        self.empty.setObjectName("Panel")
        ev = QVBoxLayout(self.empty)
        ev.setContentsMargins(48, 48, 48, 48)
        ev.addStretch()
        self.empty_icon = QLabel()
        self.empty_icon.setAlignment(Qt.AlignCenter)
        self.empty_title = label("", "SectionTitle")
        self.empty_title.setAlignment(Qt.AlignCenter)
        self.empty_title.setStyleSheet("font-size:20px;")
        self.empty_body = label("", "Body", wrap=True)
        self.empty_body.setAlignment(Qt.AlignCenter)
        self.empty_body.setFixedWidth(520)
        self.empty_btn = self._primary(tr("Aller à l'installation"), "install", lambda: self.go("install"))
        ev.addWidget(self.empty_icon)
        ev.addSpacing(14)
        ev.addWidget(self.empty_title)
        ev.addSpacing(8)
        ev.addWidget(self.empty_body, 0, Qt.AlignHCenter)
        ev.addSpacing(18)
        ev.addWidget(self.empty_btn, 0, Qt.AlignHCenter)
        ev.addStretch()
        self.apps_stack.addWidget(self.empty)
        v.addWidget(self.apps_stack, 1)

        self.strip = self._progress_strip()
        v.addSpacing(12)
        v.addWidget(self.strip)
        return page

    def _progress_strip(self) -> QFrame:
        f = QFrame()
        f.setObjectName("Panel")
        lay = QHBoxLayout(f)
        lay.setContentsMargins(16, 12, 16, 12)
        f.text = QLabel()
        f.bar = QProgressBar()
        f.bar.setTextVisible(False)
        f.bar.setFixedHeight(6)
        f.bar.setRange(0, 100)
        lay.addWidget(f.text, 1)
        lay.addWidget(f.bar, 1)
        f.setVisible(False)
        return f

    # ---------------------------------------------------------------- Installation

    def _page_install(self) -> QWidget:
        page, v, _ = self._page(tr("Installation"), tr("Préparer un Qin J36 neuf. Chaque étape se coche toute seule."))
        panel = QFrame()
        panel.setObjectName("Panel")
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(28, 10, 28, 10)
        self.steps = [
            StepRow(1, tr("Préparer le téléphone"),
                    tr("Réinitialisez-le sans ajouter de compte Google. Activez le débogage USB : Paramètres, "
                    "À propos, appuyez 7 fois sur Numéro de version, puis Options pour les développeurs. "
                    "Branchez-le et acceptez l'autorisation sur l'écran.")),
            StepRow(2, tr("Installer le Gardien"),
                    tr("Il devient propriétaire du téléphone, cache les navigateurs et toutes les applis "
                    "non autorisées. Vous choisirez le code PIN.")),
            StepRow(3, tr("Choisir les applis visibles"),
                    tr("Par défaut : téléphone, SMS, contacts, appareil photo, galerie, Waze, Gmail, WhatsApp. "
                    "Ajustez dans Applications.")),
            StepRow(4, tr("Connecter les comptes"),
                    tr("Sur le téléphone, connectez Gmail, WhatsApp et Waze maintenant. Après le verrouillage, "
                    "il faudra le PIN pour le faire.")),
            StepRow(5, tr("Verrouiller"),
                    tr("Bloque l'installation d'applis, le mode développeur et la réinitialisation.")),
        ]
        self.btn_install = self._primary(tr("Installer le Gardien"), "install", self.first_install)
        self.install_strip = self._progress_strip()
        self.steps[1].extra.addWidget(self.btn_install, 0, Qt.AlignLeft)
        self.steps[1].extra.addWidget(self.install_strip)
        open_list = QPushButton(tr("Ouvrir la liste des applis"))
        open_list.setObjectName("Quiet")
        open_list.setCursor(Qt.PointingHandCursor)
        open_list.clicked.connect(lambda: self.go("apps"))
        self.steps[2].extra.addWidget(open_list, 0, Qt.AlignLeft)
        self.btn_lock_step = self._primary(tr("Verrouiller le téléphone"), "lock", self.lock_phone)
        self.steps[4].extra.addWidget(self.btn_lock_step, 0, Qt.AlignLeft)
        for i, s in enumerate(self.steps):
            if i:
                pv.addWidget(hline())
            pv.addWidget(s)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        holder = QWidget()
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.addWidget(panel)
        hv.addStretch()
        scroll.setWidget(holder)
        v.addWidget(scroll, 1)
        return page

    # ---------------------------------------------------------------- Discrétion

    def _page_discreet(self) -> QWidget:
        page, v, self.discreet_sub = self._page(
            "Discrétion",
            "Rendre une appli invisible : son icône n'apparaît plus, mais elle continue de recevoir ses messages.")
        intro = QFrame()
        intro.setObjectName("Panel")
        il = QVBoxLayout(intro)
        il.setContentsMargins(24, 18, 24, 18)
        il.setSpacing(6)
        il.addWidget(label(tr("Comment ça marche"), "SectionTitle"))
        il.addWidget(label(tr("Une appli discrète est cachée de l'écran d'accueil et ses notifications deviennent "
                              "neutres (« Nouveau message », sans nom ni contenu). Elle marche normalement ; on y "
                              "accède en touchant le cadenas de l'écran d'accueil et en tapant le code PIN."),
                           "Body", wrap=True))
        v.addWidget(intro)
        v.addSpacing(14)

        self.launcher_note = QFrame()
        self.launcher_note.setObjectName("Banner")
        ln = QHBoxLayout(self.launcher_note)
        ln.setContentsMargins(16, 12, 16, 12)
        ni = QLabel()
        ni.setPixmap(icons.pixmap("alert", "#8A5A12", 18))
        ln.addWidget(ni, 0, Qt.AlignTop)
        ln.addSpacing(6)
        ln.addWidget(label(tr("Dès qu'au moins une appli est discrète, l'écran d'accueil du Gardien remplace "
                              "celui du téléphone (c'est ce qui permet de cacher l'icône)."), wrap=True), 1)
        v.addWidget(self.launcher_note)
        self.launcher_note_gap = QWidget()
        self.launcher_note_gap.setFixedHeight(14)
        v.addWidget(self.launcher_note_gap)

        self.discreet_card = QFrame()
        self.discreet_card.setObjectName("ListCard")
        dc = QVBoxLayout(self.discreet_card)
        dc.setContentsMargins(1, 6, 1, 6)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.discreet_host = QWidget()
        self.discreet_layout = QVBoxLayout(self.discreet_host)
        self.discreet_layout.setContentsMargins(0, 0, 0, 0)
        self.discreet_layout.setSpacing(0)
        self.discreet_hint = label("", "Muted")
        self.discreet_hint.setAlignment(Qt.AlignCenter)
        self.discreet_hint.setWordWrap(True)
        self.discreet_hint.setMinimumHeight(160)
        self.discreet_layout.addWidget(self.discreet_hint)
        self.discreet_layout.addStretch()
        scroll.setWidget(self.discreet_host)
        dc.addWidget(scroll)
        v.addWidget(self.discreet_card, 1)
        self.discreet_rows: dict[str, object] = {}
        return page

    def _update_discreet(self) -> None:
        from .widgets import AppRow  # réutilise la ligne (avatar + nom), avec un interrupteur « discret »
        st = self.status
        editable = self.editable()
        for r in self.discreet_rows.values():
            r.setParent(None)
            r.deleteLater()
        self.discreet_rows = {}
        candidates = [a for a in (st.apps if st else []) if not a.protected and not a.browser and a.allowed] \
            if st and st.owner else []
        self.discreet_hint.setVisible(not candidates)
        if st and st.owner:
            n = sum(1 for a in st.apps if a.discreet)
            self.discreet_sub.setText(tr("{n} applis discrètes", n=n) if n != 1
                                      else tr("1 appli discrète"))
        else:
            self.discreet_sub.setText("")
        if not candidates:
            self.discreet_hint.setText(
                tr("Branchez un téléphone protégé par le Gardien pour choisir les applis discrètes.")
                if self.device != "device" or not (st and st.owner)
                else tr("Aucune appli à rendre discrète pour l'instant."))
        else:
            for i, a in enumerate(candidates):
                row = self._discreet_row(a, editable)
                self.discreet_layout.insertWidget(i, row)
                self.discreet_rows[a.pkg] = row
        show_note = bool(st and st.owner and any(a.discreet for a in st.apps))
        self.launcher_note.setVisible(show_note)
        self.launcher_note_gap.setVisible(show_note)

    def _discreet_row(self, app, editable: bool):
        from .widgets import Avatar, Toggle
        row = QFrame()
        row.setFixedHeight(60)
        row.setStyleSheet(f"QFrame {{ border-bottom: 1px solid {T.LINE}; }}")
        lay = QHBoxLayout(row)
        lay.setContentsMargins(16, 0, 18, 0)
        lay.setSpacing(14)
        lay.addWidget(Avatar(app.label, app.pkg))
        col = QVBoxLayout()
        col.setSpacing(1)
        name = QLabel(app.label)
        name.setFont(T.font(14, 500))
        pkg = QLabel(app.pkg)
        pkg.setFont(T.font(11.5))
        pkg.setStyleSheet(f"color:{T.FAINT}; border:none;")
        col.addStretch()
        col.addWidget(name)
        col.addWidget(pkg)
        col.addStretch()
        lay.addLayout(col, 1)
        tog = Toggle(app.discreet)
        tog.setEnabled(editable)
        tog.setToolTip(tr("Appli discrète (icône cachée, notifications neutres)"))
        tog.toggledByUser.connect(lambda on, p=app.pkg: self.on_discreet(p, on))
        lay.addWidget(tog)
        row._toggle = tog
        return row

    def on_discreet(self, pkg: str, on: bool) -> None:
        row = self.discreet_rows.get(pkg)
        name = row and next((a.label for a in (self.status.apps if self.status else []) if a.pkg == pkg), pkg)

        def failed(e):
            if pkg in self.discreet_rows:
                self.discreet_rows[pkg]._toggle.setChecked(not on)
            self.on_error(e)

        def work():
            self.gardien.set_discreet([pkg], on)
            return self.gardien.status()

        def done(stt):
            self.apply_status(stt)
            msg = "{name} est maintenant discrète." if on else "{name} redevient visible normalement."
            self.toast(tr(msg, name=name), "ok", 2200)

        self.runner.submit(work, done, failed)

    # ---------------------------------------------------------------- Sécurité

    def _section(self, title: str, body: str, button: Optional[QPushButton] = None) -> QFrame:
        f = QFrame()
        f.setObjectName("Panel")
        lay = QHBoxLayout(f)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(24)
        col = QVBoxLayout()
        col.setSpacing(6)
        col.addWidget(label(title, "SectionTitle"))
        b = label(body, "Body", wrap=True)
        col.addWidget(b)
        lay.addLayout(col, 1)
        if button:
            lay.addWidget(button, 0, Qt.AlignVCenter)
        return f

    def _page_security(self) -> QWidget:
        page, v, _ = self._page(tr("Sécurité"), tr("Le code PIN et le verrouillage du téléphone."))
        self.btn_pin = self._secondary(tr("Changer le code PIN"), self.change_pin)
        self.btn_lock = self._primary(tr("Verrouiller le téléphone"), "lock", self.lock_phone)
        v.addWidget(self._section(
            tr("Code PIN"),
            tr("Sur le téléphone, l'appli Gardien demande ce code pour ouvrir 10 minutes de modifications. "
            "Après 5 erreurs, elle se bloque 5 minutes."), self.btn_pin))
        v.addSpacing(14)
        v.addWidget(self._section(
            tr("Verrouillage"),
            tr("Une fois verrouillé, le téléphone refuse toute modification et ne parle plus au PC. "
            "Pour changer quelque chose : ouvrez l'appli Gardien sur le téléphone, tapez le PIN, "
            "activez le débogage USB et rebranchez-le. Tout se reverrouille seul après 10 minutes."),
            self.btn_lock))
        v.addSpacing(14)
        blocked = QFrame()
        blocked.setObjectName("Panel")
        bv = QVBoxLayout(blocked)
        bv.setContentsMargins(24, 20, 24, 20)
        bv.setSpacing(10)
        bv.addWidget(label(tr("Ce que le Gardien bloque"), "SectionTitle"))
        for text in (tr("Les navigateurs : les liens web ne s'ouvrent pas, même depuis un mail ou WhatsApp"),
                     tr("L'installation d'applis depuis le téléphone"),
                     tr("La désinstallation des applis et l'effacement de leurs données"),
                     tr("Le mode développeur et le débogage USB"),
                     tr("La réinitialisation depuis les paramètres"),
                     tr("Le mode sans échec et l'ajout d'utilisateurs")):
            row = QHBoxLayout()
            ic = QLabel()
            ic.setPixmap(icons.pixmap("check", T.GREEN, 16))
            row.addWidget(ic, 0, Qt.AlignTop)
            row.addSpacing(6)
            row.addWidget(label(text, wrap=True), 1)
            bv.addLayout(row)
        v.addWidget(blocked)
        v.addSpacing(14)
        self.btn_diag = self._secondary(tr("Créer le rapport…"), self.save_diagnostic)
        v.addWidget(self._section(
            tr("Rapport de diagnostic"),
            tr("Enregistre dans un fichier les informations techniques du téléphone branché (appli Téléphone, "
            "clavier, capteurs, applis). Utile pour comprendre un problème."), self.btn_diag))
        v.addStretch()
        return page

    # ---------------------------------------------------------------- Profils

    def _action_row(self, ic: str, title: str, body: str, button: QPushButton) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 16, 0, 16)
        lay.setSpacing(16)
        i = QLabel()
        i.setPixmap(icons.pixmap(ic, T.TEKHELET, 22))
        i.setFixedSize(40, 40)
        i.setAlignment(Qt.AlignCenter)
        i.setStyleSheet(f"background:{T.TEKHELET_SOFT}; border-radius:12px;")
        lay.addWidget(i, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        t = QLabel(title)
        t.setFont(T.font(15, 500))
        col.addWidget(t)
        col.addWidget(label(body, "Body", wrap=True))
        lay.addLayout(col, 1)
        lay.addWidget(button, 0, Qt.AlignVCenter)
        return w

    def _page_profiles(self) -> QWidget:
        page, v, _ = self._page(tr("Profils"), tr("Enregistrez une liste d'applis pour préparer d'autres téléphones "
                                           "à l'identique."))
        panel = QFrame()
        panel.setObjectName("Panel")
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(24, 4, 24, 4)
        self.btn_save = self._secondary(tr("Enregistrer…"), self.save_profile)
        self.btn_load = self._secondary(tr("Choisir un fichier…"), self.load_profile)
        self.btn_reset = self._secondary(tr("Rétablir"), self.reset_defaults)
        pv.addWidget(self._action_row("save", tr("Enregistrer la liste actuelle"),
                                      tr("Crée un fichier avec les applis visibles de ce téléphone."), self.btn_save))
        pv.addWidget(hline())
        pv.addWidget(self._action_row("open", tr("Appliquer un profil"),
                                      tr("Rend visibles exactement les applis du fichier et cache tout le reste."),
                                      self.btn_load))
        pv.addWidget(hline())
        pv.addWidget(self._action_row("undo", tr("Revenir à la liste de départ"),
                                      tr("Téléphone, SMS, contacts, appareil photo, galerie, horloge, "
                                      "calculatrice, Waze, Gmail et WhatsApp."), self.btn_reset))
        v.addWidget(panel)
        v.addStretch()
        return page

    # ================================================================== navigation

    def switch_language(self, code: str) -> "MainWindow":
        """Change de langue : la fenêtre est reconstruite dans la nouvelle langue, à la même place."""
        if code == i18n.lang():
            self.lang_buttons[code].setChecked(True)
            return self
        i18n.save_lang(code)
        T.apply_language(code)
        new = MainWindow(self.adb, self.apk, self.poll_ms)
        new.known_locked = self.known_locked
        new.setGeometry(self.geometry())
        new.go(self.current_page())
        new.show()
        from PySide6.QtWidgets import QApplication
        QApplication.instance()._qin_window = new
        self.replaced_by = new
        self.close()
        return new

    def go(self, key: str) -> None:
        self.pages.setCurrentIndex(self.page_index[key])
        self.nav_buttons[key].setChecked(True)

    def current_page(self) -> str:
        idx = self.pages.currentIndex()
        return next(k for k, i in self.page_index.items() if i == idx)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.toasts.layout()

    def toast(self, text: str, kind: str = "info", ms: int = 3400):
        return self.toasts.show(text, kind, ms)

    # ================================================================== état du téléphone

    def refresh(self) -> None:
        self._need_status = True
        self.poll(force=True)

    def poll(self, force: bool = False) -> None:
        if self._polling or (not force and not self.runner.idle()):
            return
        self._polling = True
        need = self._need_status or (time.monotonic() - self._last_status > STATUS_EVERY)
        prev = self.device

        def work():
            st = self.adb.state()
            if st == "device" and (need or prev != "device"):
                return st, self.gardien.status(), True
            return st, None, False

        def done(res):
            self._polling = False
            st, status, fetched = res
            self.set_device(st)
            if fetched:
                self.apply_status(status)

        def failed(e):
            self._polling = False
            self._last_status = time.monotonic()
            self.on_error(e)

        self.runner.submit(work, done, failed, quiet=not force)

    def set_device(self, st: str) -> None:
        if st == self.device:
            return
        self.device = st
        if st != "device":
            self.status = None
            self._need_status = True
        self.update_all()

    def apply_status(self, status: Optional[Status]) -> None:
        self.status = status
        self._need_status = False
        self._last_status = time.monotonic()
        if status is not None:
            if status.phase == "locked":
                self.known_locked = True
            elif status.phase in ("open", "setup"):
                self.known_locked = False
            self._maint_deadline = time.monotonic() + status.maint_left_ms / 1000 if status.maintenance else 0
        self.update_all()

    def phase(self) -> str:
        """État affiché : none/unauthorized/offline/setup/open/maintenance/locked."""
        if self.device == "device":
            if self.status is None:
                return "setup"
            return self.status.phase
        if self.device in ("unauthorized", "no_permissions"):
            return "unauthorized"
        if self.device == "offline":
            return "offline"
        return "locked" if self.known_locked else "none"

    def editable(self) -> bool:
        return self.device == "device" and self.status is not None and self.status.phase in ("open", "maintenance")

    def _maint_left_ms(self) -> int:
        return max(0, int((self._maint_deadline - time.monotonic()) * 1000))

    def _tick(self) -> None:
        if self.phase() == "maintenance":
            left = self._maint_left_ms()
            self.seal.set_state("maintenance", left)
            self._update_banner()
            if left == 0:
                self.refresh()

    # ================================================================== affichage

    def update_all(self) -> None:
        ph = self.phase()
        self.seal.set_state(ph, self._maint_left_ms())
        captions = dict(Seal.STATES)
        cap = tr(captions[ph][1])
        if ph == "locked" and self.device != "device":
            cap = tr("Téléphone protégé\n(débranché)")
        self.seal_caption.setText(cap)
        ver = tr("Gardien {v}", v=self.status.version) + "\n" if self.status else ""
        self.side_foot.setText(ver + tr("Appli PC {v}", v=__version__))
        self._update_apps()
        self._update_discreet()
        self._update_steps()
        ed = self.editable()
        self.btn_add.setEnabled(ed)
        self.btn_pin.setEnabled(ed)
        self.btn_lock.setEnabled(ed and bool(self.status and self.status.pin))
        self.btn_save.setEnabled(bool(self.status and self.status.owner and self.rows))
        self.btn_diag.setEnabled(self.device == "device")
        self.btn_load.setEnabled(ed)
        self.btn_reset.setEnabled(ed)

    def _set_empty(self, ic: str, title: str, body: str, button: bool = False) -> None:
        self.empty_icon.setPixmap(icons.pixmap(ic, T.TEKHELET, 44))
        self.empty_title.setText(title)
        self.empty_body.setText(body)
        self.empty_body.setMinimumHeight(self.empty_body.heightForWidth(520) + 4)
        self.empty_btn.setVisible(button)
        self.apps_stack.setCurrentWidget(self.empty)
        self.tools.setVisible(False)

    def _update_apps(self) -> None:
        ph = self.phase()
        st = self.status
        if self.device != "device" or st is None or not st.owner:
            self._clear_rows()
            self.apps_sub.setText("")
            if ph == "unauthorized":
                self._set_empty("phone", tr("Autorisez cet ordinateur"),
                                tr("Sur l'écran du téléphone, appuyez sur Autoriser. Cochez « Toujours autoriser "
                                "depuis cet ordinateur » pour ne plus avoir à le refaire."))
            elif ph == "offline":
                self._set_empty("usb", tr("Le téléphone ne répond pas"),
                                tr("Déverrouillez son écran, puis débranchez et rebranchez le câble."))
            elif self.device == "device":
                self._set_empty("shield", tr("Le Gardien n'est pas encore installé"),
                                tr("Suivez l'installation pour protéger ce téléphone. Elle prend deux minutes."),
                                button=True)
            elif self.known_locked:
                self._set_empty("lock", tr("Téléphone protégé"),
                                tr("Pour le modifier : ouvrez l'appli Gardien sur le téléphone, tapez le PIN, "
                                "activez le débogage USB et rebranchez-le."))
            else:
                self._set_empty("usb", tr("Branchez le Qin J36"),
                                tr("Avec un câble USB, débogage USB activé. Si le téléphone est déjà protégé, "
                                "ouvrez d'abord l'appli Gardien sur le téléphone et tapez le PIN."))
            self._update_banner()
            return

        self.apps_stack.setCurrentWidget(self.list_card)
        self.tools.setVisible(True)
        self._sync_rows(st)
        apps = self._listed(st)
        n_vis = sum(1 for a in apps if a.allowed)
        n_hid = sum(1 for a in apps if not a.allowed)
        n_br = sum(1 for a in apps if a.browser)
        self.apps_sub.setText(tr("{vis} visibles sur le téléphone, {hid} cachées", vis=n_vis, hid=n_hid))
        self.filter.set_count("visible", tr("Visibles  {n}", n=n_vis))
        self.filter.set_count("hidden", tr("Cachées  {n}", n=n_hid))
        self.filter.set_count("browsers", tr("Navigateurs  {n}", n=n_br))
        ed = self.editable()
        for row in self.rows.values():
            row.set_editable(ed)
        self.apply_filter()
        self._update_banner()

    def _update_banner(self) -> None:
        ph = self.phase()
        show = False
        if ph == "maintenance":
            m, s = divmod(self._maint_left_ms() // 1000, 60)
            self.banner_text.setText(tr("Maintenance ouverte encore {t}. Vos changements sont appliqués tout de "
                                        "suite ; verrouillez quand vous avez fini.", t=f"{m}:{s:02d}"))
            self.banner_btn.setVisible(True)
            show = True
        elif ph == "open" and self.status and self.status.pin:
            self.banner_text.setText(tr("Le téléphone n'est pas encore verrouillé : n'importe qui peut encore "
                                     "le modifier."))
            self.banner_btn.setVisible(True)
            show = True
        elif ph == "locked" and self.device == "device":
            self.banner_text.setText(tr("Téléphone verrouillé : entrez le PIN dans l'appli Gardien du téléphone "
                                     "pour faire des changements."))
            self.banner_btn.setVisible(False)
            show = True
        if self.status and self.status.error:
            self.banner_text.setText(tr("Le Gardien signale un problème : {e}", e=self.status.error))
            show = True
        self.banner.setVisible(show)
        self.banner_gap.setVisible(show)

    def _clear_rows(self) -> None:
        for row in self.rows.values():
            row.setParent(None)
            row.deleteLater()
        self.rows = {}

    @staticmethod
    def _listed(st: Status):
        return [a for a in st.apps if a.pkg != PKG]

    def _sync_rows(self, st: Status) -> None:
        apps = self._listed(st)
        wanted = [(a.pkg, a.label, a.protected, a.browser) for a in apps]
        current = [(r.app.pkg, r.app.label, r.app.protected, r.app.browser) for r in self.rows.values()]
        if sorted(wanted) == sorted(current):
            for a in apps:  # mise à jour sur place : pas de clignotement
                self.rows[a.pkg].set_allowed(a.allowed)
            return
        bar = self.scroll.verticalScrollBar()
        pos = bar.value()
        self.rows_host.setUpdatesEnabled(False)
        self._clear_rows()
        for i, a in enumerate(apps):
            row = AppRow(a)
            row.changed.connect(self.on_toggle)
            self.rows_layout.insertWidget(i, row)
            self.rows[a.pkg] = row
        self.rows_host.setUpdatesEnabled(True)
        QTimer.singleShot(0, lambda: bar.setValue(pos))

    def apply_filter(self) -> None:
        q, f = self.search.text(), self.filter.current
        shown = 0
        for row in self.rows.values():
            ok = row.matches(q, f)
            row.setVisible(ok)
            shown += ok
        self.no_match.setVisible(bool(self.rows) and shown == 0)

    def _update_steps(self) -> None:
        st = self.status
        connected = self.device == "device" or self.known_locked
        installed = bool(st and st.owner and st.pin) or self.known_locked
        locked = self.known_locked
        done = [connected, installed, installed and locked, locked, locked]
        current = next((i for i, d in enumerate(done) if not d), None)
        for i, (step, d) in enumerate(zip(self.steps, done)):
            step.set_done(d, current == i)
        self.btn_install.setEnabled(self.device == "device" and not (st and st.owner and st.locked))
        self.btn_install.setText(tr("Réinstaller le Gardien") if st and st.owner else tr("Installer le Gardien"))
        self.btn_lock_step.setEnabled(self.editable() and bool(st and st.pin))

    # ================================================================== actions

    def on_error(self, e: Exception) -> None:
        msg = str(e) if isinstance(e, GardienError) else tr("Erreur inattendue : {e}", e=e)
        self.toast(msg, "error", 5000)
        self._need_status = True

    def run(self, fn: Callable, ok: Optional[str] = None, on_done: Optional[Callable] = None,
            progress=None) -> None:
        """Lance une commande puis relit l'état du téléphone."""

        def work(*args):
            res = fn(*args)
            return res, self.gardien.status()

        def done(r):
            res, st = r
            self.apply_status(st)
            if on_done:
                on_done(res)
            if ok:
                self.toast(ok, "ok")

        self.runner.submit(work, done, self.on_error, progress=progress)

    def on_toggle(self, pkg: str, on: bool) -> None:
        row = self.rows.get(pkg)
        if not row:
            return
        row.set_allowed(on, animate=False)
        self.apply_filter()
        name = row.app.label

        def failed(e):
            if pkg in self.rows:
                self.rows[pkg].set_allowed(not on)
            self.on_error(e)

        def work():
            (self.gardien.allow if on else self.gardien.deny)([pkg])
            return self.gardien.status()

        def done(st):
            self.apply_status(st)
            msg = "{name} est visible sur le téléphone." if on else "{name} est caché sur le téléphone."
            self.toast(tr(msg, name=name), "ok", 1800)

        self.runner.submit(work, done, failed)

    # -- fichiers (remplaçables dans les tests)

    def pick_apks(self) -> list[str]:
        files, _ = QFileDialog.getOpenFileNames(self, tr("Choisir des applis"), "", APK_FILTER)
        return files

    def pick_save(self) -> str:
        path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le profil"), "profil-qin.json", tr("Profil (*.json)"))
        return path

    def pick_open(self) -> str:
        path, _ = QFileDialog.getOpenFileName(self, tr("Appliquer un profil"), "", tr("Profil (*.json)"))
        return path

    def ask_pin(self, title: str) -> Optional[str]:
        d = PinDialog(self, title)
        return d.pin() if d.exec() else None

    def confirm(self, title: str, text: str, ok_text: str) -> bool:
        return bool(ConfirmDialog(self, title, text, ok_text).exec())

    # -- applis

    def add_apps(self, paths: Optional[list[str]] = None) -> None:
        if not self.editable():
            self.toast(tr("Branchez un téléphone protégé par le Gardien (ou en maintenance) pour ajouter des applis."),
                       "warn")
            return
        paths = paths or self.pick_apks()
        if not paths:
            return
        self._install_paths(paths)

    def _install_paths(self, paths: list[str]) -> None:
        strip = self.strip
        strip.setVisible(True)
        strip.bar.setValue(0)
        strip.text.setText(tr("Préparation…"))

        def progress(p, m):
            strip.bar.setValue(p)
            strip.text.setText(m)

        def done(rep: InstallReport):
            strip.setVisible(False)
            n = len(rep.installed)
            if n:
                msg = "{n} applis installées et rendues visibles." if n > 1 else "{n} appli installée et rendue visible."
                self.toast(tr(msg, n=n), "ok")
            for name, why in rep.failed:
                self.toast(f"{name} : {why}", "error", 6000)

        def work(prog):
            return self.gardien.install_apks(paths, prog)

        def wrapped_failed(e):
            strip.setVisible(False)
            self.on_error(e)

        def finish(r):
            rep, st = r
            self.apply_status(st)
            done(rep)

        self.runner.submit(lambda prog: (work(prog), self.gardien.status()), finish, wrapped_failed,
                           progress=progress)

    # -- glisser-déposer

    @staticmethod
    def _dropped_files(mime) -> list[str]:
        if not mime.hasUrls():
            return []
        out = []
        for u in mime.urls():
            p = u.toLocalFile()
            if p and p.lower().endswith((".apk",) + BUNDLE_EXT):
                out.append(p)
        return out

    def _set_dropping(self, on: bool) -> None:
        self.list_card.setProperty("dropping", "true" if on else "false")
        self.list_card.style().unpolish(self.list_card)
        self.list_card.style().polish(self.list_card)

    def dragEnterEvent(self, e):
        if self._dropped_files(e.mimeData()):
            e.acceptProposedAction()
            self.go("apps")
            self._set_dropping(True)

    def dragLeaveEvent(self, e):
        self._set_dropping(False)

    def dropEvent(self, e):
        self._set_dropping(False)
        files = self._dropped_files(e.mimeData())
        if files:
            e.acceptProposedAction()
            self.add_apps(files)

    # -- installation / sécurité

    def first_install(self) -> None:
        if self.device != "device":
            self.toast(tr("Branchez d'abord le téléphone (étape 1)."), "warn")
            return
        if not self.apk or not os.path.isfile(self.apk):
            self.toast(tr("gardien.apk est introuvable à côté de QinKosher.exe."), "error", 6000)
            return
        pin = self.ask_pin(tr("Choisir le code PIN"))
        if not pin:
            return
        strip = self.install_strip
        strip.setVisible(True)
        strip.bar.setValue(0)
        self.btn_install.setEnabled(False)

        def progress(p, m):
            strip.bar.setValue(p)
            strip.text.setText(m)

        def done(st):
            strip.setVisible(False)
            self.apply_status(st)
            self.toast(tr("Gardien installé. Vérifiez les applis visibles, puis verrouillez."), "ok", 5000)

        def failed(e):
            strip.setVisible(False)
            self.update_all()
            self.on_error(e)

        self.runner.submit(lambda prog: self.gardien.first_install(self.apk, pin, prog), done, failed,
                           progress=progress)

    def change_pin(self) -> None:
        pin = self.ask_pin(tr("Nouveau code PIN"))
        if pin:
            self.run(lambda: self.gardien.set_pin(pin), tr("Code PIN changé."))

    def lock_phone(self) -> None:
        if not self.editable():
            return
        if not self.confirm(tr("Verrouiller le téléphone ?"),
                            tr("Après le verrouillage, ce PC ne pourra plus modifier le téléphone sans le PIN. "
                            "Vérifiez que Gmail, WhatsApp et Waze sont connectés et que vous avez noté le PIN."),
                            tr("Verrouiller")):
            return

        def done(_):
            self.known_locked = True
            self.status = None
            self.device = "none"
            self._need_status = True
            self.update_all()
            self.toast(tr("Téléphone verrouillé."), "ok")

        self.runner.submit(self.gardien.lock, done, self.on_error)

    # -- diagnostic

    def pick_report(self) -> str:
        path, _ = QFileDialog.getSaveFileName(self, tr("Enregistrer le rapport"), "diagnostic-qin-j36.txt",
                                              tr("Texte (*.txt)"))
        return path

    def save_diagnostic(self) -> None:
        if self.device != "device":
            self.toast(tr("Branchez d'abord le téléphone."), "warn")
            return
        path = self.pick_report()
        if not path:
            return

        def work(prog):
            from ..diagnostic import collect
            text = collect(self.adb, prog)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return path

        self.runner.submit(work, lambda p: self.toast(tr("Rapport enregistré : {f}", f=os.path.basename(p)), "ok"),
                           self.on_error, progress=lambda p, m: None)

    # -- profils

    def save_profile(self) -> None:
        pkgs = [p for p, r in self.rows.items() if r.app.allowed]
        if not pkgs:
            return
        path = self.pick_save()
        if not path:
            return
        try:
            n = profiles.save(path, pkgs, os.path.splitext(os.path.basename(path))[0])
        except (OSError, GardienError) as e:
            self.toast(tr("Impossible d'enregistrer : {e}", e=e), "error")
            return
        self.toast(tr("Profil enregistré : {n} applis.", n=n), "ok")

    def load_profile(self) -> None:
        path = self.pick_open()
        if not path:
            return
        try:
            pkgs = profiles.load(path)
        except GardienError as e:
            self.toast(str(e), "error")
            return
        self.run(lambda: self.gardien.set_allow(pkgs), tr("Profil appliqué : {n} applis autorisées.", n=len(pkgs)))

    def reset_defaults(self) -> None:
        if self.confirm(tr("Revenir à la liste de départ ?"),
                        tr("Les applis ajoutées à la main seront cachées (pas supprimées)."), tr("Rétablir")):
            self.run(self.gardien.init_defaults, tr("Liste de départ rétablie."))

    def closeEvent(self, e):
        self.poll_timer.stop()
        self.runner.pool.clear()
        super().closeEvent(e)
