"""Composants de l'interface : sceau, interrupteur, lignes d'applis, toasts, dialogues."""

from __future__ import annotations

import zlib
from typing import Optional

import shiboken6

from PySide6.QtCore import (QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer,
                            QVariantAnimation, Property, Signal)
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QRegularExpressionValidator
from PySide6.QtWidgets import (QButtonGroup, QDialog, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSizePolicy, QVBoxLayout, QWidget)
from PySide6.QtCore import QRegularExpression

from ..i18n import tr
from . import icons, theme as T
from ..gardien import AppInfo


# ====================================================================== sceau

class Seal(QWidget):
    """Le sceau de cacherout : montre l'état du téléphone d'un coup d'œil."""

    STATES = {
        # état : (texte central, légende, couleur anneau, pointillé, taille du texte)
        "locked": ("כשר", "Téléphone protégé", T.GOLD, False, 40),
        "maintenance": ("", "Maintenance ouverte", "#F0B43C", True, 30),
        "open": ("כשר", "Pas encore verrouillé", "#FFFFFF", True, 40),
        "setup": ("?", "Gardien absent", "#FFFFFF", True, 40),
        "unauthorized": ("!", "Autorisez ce PC sur le téléphone", "#F0B43C", True, 40),
        "offline": ("…", "Téléphone en veille", "#FFFFFF", True, 36),
        "none": ("", "Aucun téléphone branché", "#FFFFFF", True, 36),
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = "none"
        self._left_ms = 0
        self._press = 0.0
        self.setFixedSize(176, 176)
        self._anim = QVariantAnimation(self, duration=420, startValue=1.0, endValue=0.0,
                                       easingCurve=QEasingCurve.OutBack)
        self._anim.valueChanged.connect(self._on_anim)

    def _on_anim(self, v):
        self._press = float(v)
        self.update()

    def state(self) -> str:
        return self._state

    def set_state(self, state: str, left_ms: int = 0) -> None:
        changed = state != self._state
        self._state = state if state in self.STATES else "none"
        self._left_ms = left_ms
        if changed and self._state == "locked":
            self._anim.stop()
            self._anim.start()  # le « coup de tampon »
        self.update()

    def caption(self) -> str:
        return tr(self.STATES[self._state][1])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        scale = 1.0 + 0.14 * self._press
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(scale, scale)
        if self._press > 0:
            p.setOpacity(max(0.0, 1.0 - self._press * 0.8))
        self._draw(p, 80, self._state, self._left_ms)
        p.end()

    @classmethod
    def _draw(cls, p: QPainter, r: float, state: str, left_ms: int = 0, small: bool = False):
        text, _cap, ring, dashed, size = cls.STATES[state]
        ring_c = QColor(ring)
        if state in ("none", "offline", "setup", "open"):
            ring_c.setAlphaF(0.55)

        # disque intérieur
        p.setPen(Qt.NoPen)
        fill = QColor(255, 255, 255, 26 if state != "locked" else 34)
        p.setBrush(fill)
        p.drawEllipse(QPointF(0, 0), r - 10, r - 10)

        # anneaux
        outer = QPen(ring_c, 3.2 if not small else max(1.2, r / 14))
        if dashed:
            outer.setDashPattern([2.2, 2.2])
        p.setBrush(Qt.NoBrush)
        p.setPen(outer)
        p.drawEllipse(QPointF(0, 0), r - 2, r - 2)
        inner = QPen(ring_c, 1.2 if not small else max(0.8, r / 30))
        p.setPen(inner)
        p.drawEllipse(QPointF(0, 0), r - 10, r - 10)

        # petites marques autour (style tampon) quand protégé
        if state == "locked" and not small:
            p.setPen(QPen(ring_c, 1.6))
            for i in range(24):
                p.save()
                p.rotate(i * 15)
                p.drawLine(QPointF(0, -(r - 4.5)), QPointF(0, -(r - 7.5)))
                p.restore()

        # contenu central
        if state == "maintenance":
            m, s = divmod(max(0, left_ms) // 1000, 60)
            text = f"{m}:{s:02d}"
        if state == "none" and not small:
            px = icons.pixmap("usb", "#FFFFFF", 40)
            p.setOpacity(p.opacity() * 0.75)
            p.drawPixmap(QPointF(-20, -24), px)
            return
        if not text:
            return
        c = QColor(T.GOLD if state == "locked" else "#FFFFFF")
        if state == "open":
            c.setAlphaF(0.38)
        p.setPen(c)
        f = T.font(size * (r / 80), 600)
        p.setFont(f)
        p.drawText(QRectF(-r, -r - (4 if not small else 0), 2 * r, 2 * r), Qt.AlignCenter, text)

    @classmethod
    def render_icon(cls, size: int) -> QPixmap:
        px = QPixmap(size, size)
        px.fill(Qt.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T.TEKHELET))
        p.drawEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
        p.translate(size / 2, size / 2)
        cls._draw(p, size / 2 * 0.86, "locked", small=size < 64)
        p.end()
        return px


# ================================================================ interrupteur

class Toggle(QWidget):
    """Interrupteur animé visible / caché."""

    toggledByUser = Signal(bool)

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self._checked = checked
        self._pos = 1.0 if checked else 0.0
        self.setFixedSize(44, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._anim = QPropertyAnimation(self, b"pos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def isChecked(self) -> bool:
        return self._checked

    def setChecked(self, on: bool, animate: bool = True) -> None:
        if on == self._checked:
            return
        self._checked = on
        self._anim.stop()
        if animate and self.isVisible():
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(1.0 if on else 0.0)
            self._anim.start()
        else:
            self._pos = 1.0 if on else 0.0
            self.update()

    def _get_pos(self):
        return self._pos

    def _set_pos(self, v):
        self._pos = v
        self.update()

    pos = Property(float, _get_pos, _set_pos)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled() and self.rect().contains(e.position().toPoint()):
            self._user_toggle()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter) and self.isEnabled():
            self._user_toggle()
        else:
            super().keyPressEvent(e)

    def _user_toggle(self):
        self.setChecked(not self._checked)
        self.toggledByUser.emit(self._checked)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.isEnabled():
            p.setOpacity(0.45)
        off, on = QColor("#C9CFDC"), QColor(T.TEKHELET)
        t = self._pos
        track = QColor(int(off.red() + (on.red() - off.red()) * t),
                       int(off.green() + (on.green() - off.green()) * t),
                       int(off.blue() + (on.blue() - off.blue()) * t))
        r = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        if self.hasFocus():
            p.setPen(QPen(QColor("#9FB3E6"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), r.height() / 2, r.height() / 2)
            p.setPen(Qt.NoPen)
        d = r.height() - 6
        if self.layoutDirection() == Qt.RightToLeft:
            t = 1.0 - t  # en hébreu, « activé » est à gauche
        x = r.left() + 3 + t * (r.width() - d - 6)
        p.setBrush(QColor(0, 0, 0, 30))
        p.drawEllipse(QRectF(x, r.top() + 3.6, d, d))
        p.setBrush(QColor("#FFFFFF"))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        p.end()


# ================================================================ lignes d'applis

class Avatar(QWidget):
    def __init__(self, label: str, key: str, parent=None):
        super().__init__(parent)
        self.setFixedSize(36, 36)
        self.letter = (label.strip()[:1] or "?").upper()
        self.bg = QColor(T.AVATAR_COLORS[zlib.crc32(key.encode()) % len(T.AVATAR_COLORS)])
        self.dim = False

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self.bg)
        if self.dim:
            c = QColor("#C3C9D6")
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(0, 0, 36, 36), 10, 10)
        p.setPen(QColor("#FFFFFF"))
        p.setFont(T.font(15, 500))
        p.drawText(QRectF(0, 0, 36, 36), Qt.AlignCenter, self.letter)
        p.end()


class Badge(QLabel):
    STYLES = {
        "Navigateur": (T.RED_SOFT, T.RED),
        "Ajoutée": (T.TEKHELET_SOFT, T.TEKHELET),
    }

    def __init__(self, text: str, parent=None):
        super().__init__(tr(text), parent)
        bg, fg = self.STYLES.get(text, ("#EEF0F5", T.MUTED))
        self.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:10px; padding:0 10px; "
                           f"font-size:11px; font-weight:500;")
        self.setFixedHeight(20)
        self.setAlignment(Qt.AlignCenter)


class AppRow(QFrame):
    """Une appli : avatar, nom, paquet, et l'interrupteur visible / caché."""

    changed = Signal(str, bool)

    def __init__(self, app: AppInfo, parent=None):
        super().__init__(parent)
        self.app = app
        self.setObjectName("AppRow")
        self.setFixedHeight(60)
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 0, 18, 0)
        lay.setSpacing(14)

        self.avatar = Avatar(app.label, app.pkg)
        lay.addWidget(self.avatar)

        text = QVBoxLayout()
        text.setSpacing(1)
        text.setContentsMargins(0, 0, 0, 0)
        self.name = QLabel(app.label)
        self.name.setFont(T.font(14, 500))
        self.pkg = QLabel(app.pkg)
        self.pkg.setFont(T.font(11.5))
        self.pkg.setStyleSheet(f"color:{T.FAINT};")
        self.pkg.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text.addStretch()
        text.addWidget(self.name)
        text.addWidget(self.pkg)
        text.addStretch()
        lay.addLayout(text, 1)

        if app.kind in Badge.STYLES:
            lay.addWidget(Badge(app.kind), 0, Qt.AlignVCenter)

        if app.protected:
            lock = QLabel()
            lock.setPixmap(icons.pixmap("lock", T.FAINT, 16))
            hint = QLabel(tr("Toujours visible"))
            hint.setStyleSheet(f"color:{T.FAINT}; font-size:12px;")
            lay.addWidget(hint)
            lay.addWidget(lock)
            self.toggle = None
        else:
            self.toggle = Toggle(app.allowed)
            self.toggle.setToolTip(tr("Visible sur le téléphone") if app.allowed else tr("Caché sur le téléphone"))
            self.toggle.toggledByUser.connect(lambda on: self.changed.emit(self.app.pkg, on))
            lay.addWidget(self.toggle)
        self._apply_dim()

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        if getattr(self, "_hover", False):
            p.fillRect(self.rect(), QColor("#F7F9FD"))
        p.fillRect(QRectF(16, self.height() - 1, self.width() - 32, 1), QColor(T.LINE))
        p.end()

    def set_allowed(self, on: bool, animate: bool = True) -> None:
        self.app.allowed = on
        if self.toggle:
            self.toggle.setChecked(on, animate)
            self.toggle.setToolTip(tr("Visible sur le téléphone") if on else tr("Caché sur le téléphone"))
        self._apply_dim()

    def set_editable(self, on: bool) -> None:
        if self.toggle:
            self.toggle.setEnabled(on)

    def _apply_dim(self):
        hidden = not self.app.allowed
        self.avatar.dim = hidden
        self.avatar.update()
        self.name.setStyleSheet(f"color:{T.MUTED if hidden else T.INK};")

    def matches(self, query: str, flt: str) -> bool:
        q = query.strip().lower()
        if q and q not in self.app.label.lower() and q not in self.app.pkg.lower():
            return False
        if flt == "visible":
            return self.app.allowed
        if flt == "hidden":
            return not self.app.allowed
        if flt == "browsers":
            return self.app.browser
        return True


# ================================================================ segmenté

class Segmented(QFrame):
    changed = Signal(str)

    def __init__(self, items: list[tuple[str, str]], parent=None):
        super().__init__(parent)
        self.setObjectName("Segment")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(2)
        self.group = QButtonGroup(self)
        self.buttons = {}
        for key, text in items:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
        self.buttons[items[0][0]].setChecked(True)
        self.current = items[0][0]
        self.changed.connect(lambda k: setattr(self, "current", k))

    def set_count(self, key: str, text: str) -> None:
        self.buttons[key].setText(text)


# ================================================================ toasts

class Toast(QFrame):
    COLORS = {"ok": "#4ADE80", "error": "#F87171", "info": "#93C5FD", "warn": "#FBBF24"}

    def __init__(self, text: str, kind: str, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"background:{T.INK}; border-radius:12px;")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 11, 18, 11)
        lay.setSpacing(10)
        dot = QLabel()
        dot.setFixedSize(8, 8)
        dot.setStyleSheet(f"background:{self.COLORS.get(kind, '#93C5FD')}; border-radius:4px;")
        lay.addWidget(dot, 0, Qt.AlignVCenter)
        lbl = QLabel(text)
        lbl.setFont(T.font(13))
        lbl.setStyleSheet("color:white; background:transparent;")
        w = lbl.fontMetrics().horizontalAdvance(text) + 4
        if w > 480:
            lbl.setWordWrap(True)
            lbl.setFixedWidth(480)
        lay.addWidget(lbl)
        self.text = text
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.effect.setOpacity(0.0)


class ToastHost:
    """Petits messages en bas de la fenêtre, qui disparaissent seuls."""

    def __init__(self, parent: QWidget):
        self.parent = parent
        self.toasts: list[Toast] = []

    def show(self, text: str, kind: str = "info", ms: int = 3400) -> Toast:
        t = Toast(text, kind, self.parent)
        t.adjustSize()
        t.show()
        t.raise_()
        self.toasts.append(t)
        while len(self.toasts) > 3:
            self._remove(self.toasts[0])
        self.layout()
        fade = QPropertyAnimation(t.effect, b"opacity", t)
        fade.setDuration(160)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.start()
        # le minuteur est rattaché au toast : il disparaît avec lui (pas d'appel sur un objet détruit)
        QTimer.singleShot(ms + max(0, len(text) - 60) * 25, t, lambda: self._fade_out(t))
        return t

    def _fade_out(self, t: Toast):
        if t not in self.toasts or not shiboken6.isValid(t):
            return
        fade = QPropertyAnimation(t.effect, b"opacity", t)
        fade.setDuration(240)
        fade.setStartValue(t.effect.opacity())
        fade.setEndValue(0.0)
        fade.finished.connect(lambda: self._remove(t))
        fade.start()

    def _remove(self, t: Toast):
        if t in self.toasts:
            self.toasts.remove(t)
            if shiboken6.isValid(t):
                t.deleteLater()
            self.layout()

    def layout(self):
        self.toasts = [t for t in self.toasts if shiboken6.isValid(t)]
        if not shiboken6.isValid(self.parent):
            return
        y = self.parent.height() - 24
        for t in reversed(self.toasts):
            t.adjustSize()
            y -= t.height()
            t.move((self.parent.width() - t.width()) // 2, y)
            y -= 8

    def texts(self) -> list[str]:
        return [t.text for t in self.toasts]


# ================================================================ dialogues

class _Dialog(QDialog):
    def __init__(self, parent, title: str, text: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(420)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(28, 24, 28, 22)
        self.lay.setSpacing(12)
        t = QLabel(title)
        t.setObjectName("DialogTitle")
        self.lay.addWidget(t)
        if text:
            b = QLabel(text)
            b.setObjectName("Body")
            b.setWordWrap(True)
            self.lay.addWidget(b)

    def add_buttons(self, ok_text: str, cancel_text: str = "") -> QPushButton:
        cancel_text = cancel_text or tr("Annuler")
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton(cancel_text)
        cancel.clicked.connect(self.reject)
        ok = QPushButton(ok_text)
        ok.setObjectName("Primary")
        ok.setDefault(True)
        row.addWidget(cancel)
        row.addWidget(ok)
        self.lay.addSpacing(6)
        self.lay.addLayout(row)
        return ok


class ConfirmDialog(_Dialog):
    def __init__(self, parent, title: str, text: str, ok_text: str):
        super().__init__(parent, title, text)
        self.add_buttons(ok_text).clicked.connect(self.accept)


class PinDialog(_Dialog):
    """Saisie du PIN en deux fois, avec vérification immédiate."""

    def __init__(self, parent, title: str = ""):
        title = title or tr("Choisir le code PIN")
        super().__init__(parent, title, tr("De 4 à 12 chiffres. Ce code ouvre 10 minutes de modifications "
                                        "depuis l'appli Gardien du téléphone. Notez-le."))
        rx = QRegularExpressionValidator(QRegularExpression("[0-9]{0,12}"), self)
        self.first = QLineEdit()
        self.second = QLineEdit()
        for w, ph in ((self.first, tr("Code PIN")), (self.second, tr("Retapez le code"))):
            w.setObjectName("Pin")
            w.setEchoMode(QLineEdit.Password)
            w.setValidator(rx)
            w.setPlaceholderText(ph)
            w.textChanged.connect(self._check)
            self.lay.addWidget(w)
        self.error = QLabel(" ")
        self.error.setObjectName("Error")
        self.lay.addWidget(self.error)
        self.ok = self.add_buttons(tr("Enregistrer le PIN"))
        self.ok.clicked.connect(self.accept)
        self._check()

    def _check(self):
        a, b = self.first.text(), self.second.text()
        msg = ""
        if a and len(a) < 4:
            msg = tr("Au moins 4 chiffres.")
        elif b and a != b:
            msg = tr("Les deux codes sont différents.")
        self.error.setText(msg or " ")
        self.ok.setEnabled(len(a) >= 4 and a == b)

    def pin(self) -> str:
        return self.first.text()


# ================================================================ étapes

class StepRow(QFrame):
    """Une étape numérotée de l'installation, cochée automatiquement quand elle est faite."""

    def __init__(self, number: int, title: str, body: str, parent=None):
        super().__init__(parent)
        self.number = number
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 14, 0, 14)
        lay.setSpacing(16)
        self.mark = QLabel()
        self.mark.setFixedSize(30, 30)
        self.mark.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.mark, 0, Qt.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(4)
        self.title = QLabel(title)
        self.title.setFont(T.font(15, 500))
        self.body = QLabel(body)
        self.body.setObjectName("Body")
        self.body.setWordWrap(True)
        col.addWidget(self.title)
        col.addWidget(self.body)
        self.extra = QVBoxLayout()
        self.extra.setContentsMargins(0, 6, 0, 0)
        col.addLayout(self.extra)
        lay.addLayout(col, 1)
        self.done = None
        self.set_done(False)

    def set_done(self, done: bool, current: bool = False) -> None:
        if done == self.done and getattr(self, "_current", None) == current:
            return
        self.done, self._current = done, current
        if done:
            self.mark.setPixmap(icons.pixmap("check", "#FFFFFF", 16))
            self.mark.setStyleSheet(f"background:{T.GREEN}; border-radius:15px;")
        else:
            self.mark.setPixmap(QPixmap())
            self.mark.setText(str(self.number))
            bg, fg = (T.TEKHELET, "#FFFFFF") if current else ("#E3E7F0", T.MUTED)
            self.mark.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:15px; font-weight:600;")
        self.title.setStyleSheet(f"color:{T.MUTED if done else T.INK};")


def hline() -> QFrame:
    f = QFrame()
    f.setFixedHeight(1)
    f.setStyleSheet(f"background:{T.LINE};")
    return f


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    lbl.setWordWrap(wrap)
    return lbl


def spacer_widget() -> QWidget:
    w = QWidget()
    w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
    return w
