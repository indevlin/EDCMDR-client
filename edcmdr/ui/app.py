"""Tray icon and menu: Pause, Resume, Stop, Push now, Squad Goals, Settings, Exit."""
import signal
import sys
import time

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from ..config import Settings
from ..uplink import Engine
from . import style
from .settings import SettingsWindow
from .squad import SquadWindow


class Bridge(QObject):
    changed = Signal()


class Tray:
    def __init__(self, app: QApplication, engine: Engine):
        self.app = app
        self.engine = engine
        self.window: SettingsWindow | None = None
        self.squad: SquadWindow | None = None
        self.bridge = Bridge()
        self.bridge.changed.connect(self.refresh)
        engine.on_change(self.bridge.changed.emit)

        self.menu = QMenu()
        self.head = QAction('EDCMDR')
        self.head.setEnabled(False)
        self.a_pause = QAction('Pause', triggered=engine.pause)
        self.a_resume = QAction('Resume', triggered=engine.resume)
        self.a_stop = QAction('Stop', triggered=engine.halt)
        self.a_push = QAction('Push now', triggered=engine.push_now)
        self.a_notice = QAction('', triggered=self.show_settings)
        self.a_notice.setVisible(False)
        self.a_remind = QAction('Frontier sign-in reminders', checkable=True)
        self.a_remind.setChecked(bool(engine.settings.data.get('signin_reminders', True)))
        self.a_remind.toggled.connect(engine.set_signin_reminders)
        self.shown_notices: set[str] = set()
        self.a_squad = QAction('Squad Goals…', triggered=self.show_squad)
        self.a_settings = QAction('Settings…', triggered=self.show_settings)
        self.a_exit = QAction('Exit', triggered=self.exit)
        self.menu.addAction(self.head)
        self.menu.addAction(self.a_notice)
        self.menu.addSeparator()
        for a in (self.a_pause, self.a_resume, self.a_stop, self.a_push):
            self.menu.addAction(a)
        self.menu.addSeparator()
        self.menu.addAction(self.a_remind)
        self.menu.addAction(self.a_squad)
        self.menu.addAction(self.a_settings)
        self.menu.addAction(self.a_exit)

        self.tray = QSystemTrayIcon(style.icon('running'))
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._activated)
        self.has_tray = QSystemTrayIcon.isSystemTrayAvailable()
        if self.has_tray:
            self.tray.show()
        else:
            self.show_settings()
        self.timer = QTimer(interval=30_000, timeout=self.refresh)
        self.timer.start()
        self.refresh()

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_settings()

    def show_settings(self):
        if self.window is None:
            self.window = SettingsWindow(self.engine)
            if not self.has_tray:
                self.window.setWindowTitle('EDCMDR — no system tray found; closing this window exits')
                self.window.destroyed.connect(self.exit)
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def show_squad(self):
        if self.squad is None:
            self.squad = SquadWindow(self.engine)
        self.squad.show()
        self.squad.raise_()
        self.squad.activateWindow()
        self.squad.refresh(force=True)

    def refresh(self):
        s = self.engine.snapshot()
        state = s['state']
        err = state == 'running' and s['status'] not in ('Connected', 'Starting')
        self.tray.setIcon(style.icon('error' if err else state))
        last = max([c['last_push'] for c in s['commanders']] or [0])
        when = f" · last push {int((time.time() - last) // 60)} min ago" if last else ''
        upd = f" · update {s['update']} available" if s['update'] else ''
        text = f"EDCMDR — {s['status']}{when}{upd}"
        notices = s.get('notices') or []
        self._notices(notices)
        if notices:
            text += '\n' + '\n'.join(f"CMDR {n['name']}: {n['text']}" for n in notices)
        if s.get('squad'):
            text += '\nSquad Goals (beta):\n' + '\n'.join(s['squad'])
        self.tray.setToolTip(text)
        text = text.split('\n', 1)[0]
        self.head.setText(text if len(text) < 60 else text[:57] + '…')
        self.a_pause.setEnabled(state == 'running')
        self.a_resume.setEnabled(state != 'running')
        self.a_stop.setEnabled(state != 'stopped')
        self.a_push.setEnabled(state == 'running')
        if self.window and self.window.isVisible():
            self.window.refresh()
        if self.squad and self.squad.isVisible():
            self.squad.refresh()

    def _notices(self, notices: list[dict]) -> None:
        """A sign-in reminder stays in the menu until resolved; a new one also pops up once."""
        if notices:
            n = notices[0]
            label = f"⚠ CMDR {n['name']}: Frontier sign-in" + (f' (+{len(notices) - 1})' if len(notices) > 1 else '')
            self.a_notice.setText(label)
            self.a_notice.setToolTip(n['text'])
        self.a_notice.setVisible(bool(notices))
        for n in notices:
            key = f"{n['fid']}|{n['text']}"
            if key not in self.shown_notices and self.has_tray:
                self.tray.showMessage('EDCMDR', f"CMDR {n['name']}: {n['text']} Verify with Frontier in Settings.",
                                      QSystemTrayIcon.Warning, 15_000)
            self.shown_notices.add(key)

    def exit(self):
        self.engine.shutdown()
        self.tray.hide()
        self.app.quit()


def run(settings: Settings, show_settings: bool = False, show_squad: bool = False) -> int:
    app = QApplication(sys.argv)
    app.setApplicationName('EDCMDR')
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(style.QSS)
    engine = Engine(settings)
    tray = Tray(app, engine)
    if not tray.has_tray:
        app.setQuitOnLastWindowClosed(True)
    engine.start()
    # Ctrl-C and SIGTERM exit cleanly: the timer lets Python run its signal handlers inside Qt's loop.
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: tray.exit())
    tick = QTimer()
    tick.timeout.connect(lambda: None)
    tick.start(250)
    if show_settings or not tray.has_tray:
        tray.show_settings()
    if show_squad:
        tray.show_squad()
    code = app.exec()
    tick.stop()
    return code
