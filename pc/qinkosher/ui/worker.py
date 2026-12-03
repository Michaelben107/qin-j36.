"""Exécution des commandes ADB hors de l'interface, pour qu'elle ne gèle jamais.

Une seule file : les commandes partent dans l'ordre, jamais deux en même temps
(ADB et le Gardien n'aiment pas les ordres croisés).
"""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(object)
    progress = Signal(int, str)


class _Task(QRunnable):
    def __init__(self, fn, signals: _Signals, with_progress: bool):
        super().__init__()
        self.fn = fn
        self.signals = signals
        self.with_progress = with_progress

    def run(self):
        try:
            res = self.fn(self.signals.progress.emit) if self.with_progress else self.fn()
        except Exception as e:  # noqa: BLE001 — remonté proprement à l'interface
            self.signals.failed.emit(e)
            return
        self.signals.done.emit(res)


class Runner(QObject):
    busyChanged = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(1)
        self._live: set[_Signals] = set()
        self.pending = 0

    def idle(self) -> bool:
        return self.pending == 0

    def submit(self, fn: Callable, done: Optional[Callable] = None, failed: Optional[Callable] = None,
               progress: Optional[Callable] = None, quiet: bool = False) -> None:
        sig = _Signals(self)
        self._live.add(sig)
        if not quiet:
            self.pending += 1
            if self.pending == 1:
                self.busyChanged.emit(True)

        def finish():
            self._live.discard(sig)
            sig.deleteLater()
            if not quiet:
                self.pending -= 1
                if self.pending == 0:
                    self.busyChanged.emit(False)

        def on_done(res):
            try:
                if done:
                    done(res)
            finally:
                finish()

        def on_failed(err):
            try:
                if failed:
                    failed(err)
            finally:
                finish()

        sig.done.connect(on_done)
        sig.failed.connect(on_failed)
        if progress:
            sig.progress.connect(progress)
        self.pool.start(_Task(fn, sig, progress is not None))

    def wait(self, ms: int = 10000) -> bool:
        return self.pool.waitForDone(ms)
