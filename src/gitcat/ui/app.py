"""Трей-котик: иконка меняется по состоянию, при проблеме приходит уведомление."""

from __future__ import annotations

import sys
from importlib import resources

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (QApplication, QFileDialog, QMenu, QMessageBox, QSystemTrayIcon)

from gitcat.core.explain import explain
from gitcat.core.monitor import Monitor, Status
from gitcat.core.registry import Registry
from gitcat.server import AgentServer
from gitcat.ui.window import MainWindow

_ICON_FOR_LEVEL = {"idle": "idle", "ok": "ok", "warning": "warn", "error": "error"}
_SUMMARY = {"idle": "жду репозиторий", "ok": "всё в порядке",
            "warning": "есть предупреждение", "error": "найдена проблема"}


def load_icons() -> dict:
    icons = {}
    assets = resources.files("gitcat") / "assets"
    for name in ("idle", "ok", "warn", "error"):
        icon = QIcon()
        for size in (32, 128):
            icon.addFile(str(assets / f"cat_{name}_{size}.png"))
        icons[name] = icon
    return icons


class TrayApp(QObject):
    # Монитор работает в своём потоке: через сигнал статус безопасно попадает в поток интерфейса
    status_changed = Signal(object)

    def __init__(self, registry: Registry):
        super().__init__()
        self.registry = registry
        self.icons = load_icons()
        self._notified_key = None

        self.window = MainWindow(self, self.icons["ok"])
        self.tray = QSystemTrayIcon(self.icons["idle"], self)
        self.tray.setToolTip("GitCat: жду репозиторий")
        self.tray.activated.connect(self._on_activated)
        self.tray.messageClicked.connect(self.show_window)

        menu = QMenu()
        open_action = QAction("Открыть GitCat", menu)
        open_action.triggered.connect(self.show_window)
        menu.addAction(open_action)
        self.repo_menu = menu.addMenu("Репозиторий")
        self.repo_menu.aboutToShow.connect(self._rebuild_repo_menu)
        menu.addSeparator()
        quit_action = QAction("Выход", menu)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self._menu = menu  # держим ссылку, иначе Python удалит меню

        self.status_changed.connect(self.on_status)
        self.monitor = Monitor(registry, self.status_changed.emit)

    # ----- жизненный цикл -----

    def start(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        else:
            print("Системный трей недоступен (в GNOME нужно расширение AppIndicator). "
                  "Показываю обычное окно.", file=sys.stderr)
            self.window.show()
        self.monitor.start()

    def stop(self) -> None:
        self.monitor.stop()
        self.tray.hide()

    # ----- действия -----

    def is_manual(self) -> bool:
        sel = self.registry.active()
        return bool(sel and sel.source == "manual")

    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def choose_repo(self) -> None:
        path = QFileDialog.getExistingDirectory(self.window, "Выберите папку репозитория")
        if not path:
            return
        if self.registry.update("manual", path) is None:
            QMessageBox.warning(self.window, "GitCat",
                                "Эта папка не находится внутри git-репозитория.\n"
                                "Если проект ещё не под git, выполните в нём: git init")
            return
        self.monitor.refresh()

    def set_auto(self) -> None:
        self.registry.clear("manual")
        self.monitor.refresh()

    def _pick_recent(self, path) -> None:
        self.registry.update("manual", path)
        self.monitor.refresh()

    # ----- реакции -----

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            if self.window.isVisible():
                self.window.hide()
            else:
                self.show_window()

    def _rebuild_repo_menu(self) -> None:
        self.repo_menu.clear()
        auto = self.repo_menu.addAction("Авто (по терминалу)")
        auto.setCheckable(True)
        auto.setChecked(not self.is_manual())
        auto.triggered.connect(self.set_auto)

        sel = self.registry.active()
        recent = self.registry.recent()
        if recent:
            self.repo_menu.addSeparator()
        for path in recent:
            action = self.repo_menu.addAction(path.name or str(path))
            action.setToolTip(str(path))
            action.setCheckable(True)
            action.setChecked(bool(sel and self.is_manual() and sel.root == path))
            action.triggered.connect(lambda checked=False, p=path: self._pick_recent(p))

        self.repo_menu.addSeparator()
        self.repo_menu.addAction("Выбрать папку…").triggered.connect(self.choose_repo)

    @Slot(object)
    def on_status(self, status: Status) -> None:
        self.tray.setIcon(self.icons[_ICON_FOR_LEVEL[status.level]])
        repo = f" ({status.repo.name})" if status.repo else ""
        self.tray.setToolTip(f"GitCat: {_SUMMARY[status.level]}{repo}")
        self.window.show_status(status)
        self._notify(status)

    def _notify(self, status: Status) -> None:
        """Уведомление только когда набор проблем изменился (без спама)."""
        shown = [p for p in status.problems if p.severity != "info"]
        key = (status.repo, frozenset(p.id for p in shown))
        if key == self._notified_key:
            return
        self._notified_key = key
        if not shown:
            return
        text = explain(shown[0]).title
        if len(shown) > 1:
            text += f" (и ещё {len(shown) - 1})"
        icon = (QSystemTrayIcon.MessageIcon.Critical if status.level == "error"
                else QSystemTrayIcon.MessageIcon.Warning)
        self.tray.showMessage(f"GitCat: {status.repo.name}", text, icon, 8000)


def run() -> int:
    app = QApplication(sys.argv[:1])
    app.setApplicationName("GitCat")
    app.setQuitOnLastWindowClosed(False)   # закрытие окна не завершает программу, котик остаётся в трее

    registry = Registry()
    server = AgentServer(registry)
    try:
        server.start()
    except OSError as exc:
        print(f"Не удалось запустить локальный сервер: {exc}", file=sys.stderr)
        return 2

    tray_app = TrayApp(registry)
    tray_app.start()
    try:
        return app.exec()
    finally:
        tray_app.stop()
        server.stop()
