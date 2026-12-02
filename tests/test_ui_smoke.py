"""Проверяет интерфейс без показа окон (платформа Qt offscreen). Пропускается без PySide6."""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from gitcat.core.monitor import check_repo
from gitcat.core.registry import Registry
from tests.helpers import GitTestCase


@unittest.skipUnless(HAVE_QT, "PySide6 не установлен")
class UiSmokeTests(GitTestCase):
    def setUp(self):
        super().setUp()
        from gitcat.ui.app import TrayApp
        self.qapp = QApplication.instance() or QApplication([])
        self.registry = Registry()
        self.ui = TrayApp(self.registry)

    def test_tray_follows_status(self):
        from gitcat.core.monitor import Status
        self.ui.on_status(Status())
        self.assertIn("жду репозиторий", self.ui.tray.toolTip())
        _, alice = self.make_synced_pair()
        self.ui.on_status(check_repo(alice))
        self.assertIn("всё в порядке", self.ui.tray.toolTip())
        self.assertIn("Всё в порядке", self.ui.window.browser.toPlainText())

    def test_problem_is_shown_and_notified_once(self):
        _, alice = self.make_synced_pair()
        self.git(alice, "checkout", "--detach")
        with mock.patch.object(self.ui.tray, "showMessage") as show:
            self.ui.on_status(check_repo(alice))
            self.ui.on_status(check_repo(alice))           # то же самое: без повторного уведомления
            self.assertEqual(show.call_count, 1)
            self.git(alice, "switch", "main")
            self.ui.on_status(check_repo(alice))           # починили: уведомления нет
            self.assertEqual(show.call_count, 1)
            self.git(alice, "checkout", "--detach")
            self.ui.on_status(check_repo(alice))           # проблема вернулась: снова сообщаем
            self.assertEqual(show.call_count, 2)
        self.assertIn("detached HEAD", self.ui.window.browser.toPlainText())

    def test_pasted_error_text_is_explained(self):
        _, alice = self.make_synced_pair()
        self.ui.on_status(check_repo(alice))
        self.ui.window.paste.setPlainText("fatal: The current branch feature has no upstream branch.")
        self.ui.window._render()
        self.assertIn("не связана", self.ui.window.browser.toPlainText())
        self.ui.window.paste.setPlainText("всё хорошо, ошибок нет")
        self.ui.window._render()
        self.assertIn("не нашёл знакомых ошибок", self.ui.window.browser.toPlainText())

    def test_repo_menu_builds(self):
        repo = self.make_repo()
        self.registry.update("terminal", repo)
        self.ui._rebuild_repo_menu()
        self.assertTrue(self.ui.repo_menu.actions())
