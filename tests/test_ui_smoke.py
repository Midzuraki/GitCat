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

# заглушка Qt (при разработке без PySide6) помечает себя, и тесты, которым нужен настоящий Qt, пропускаются
IS_STUB = HAVE_QT and bool(getattr(QApplication, "_is_stub", False))

from gitcat.core.monitor import check_repo
from gitcat.core.registry import Registry
from tests.helpers import GitTestCase


@unittest.skipUnless(HAVE_QT, "PySide6 не установлен")
class UiSmokeTests(GitTestCase):
    def setUp(self):
        super().setUp()
        from gitcat.ui import prefs
        from gitcat.ui.app import TrayApp
        # тесты не должны читать и менять настоящие настройки пользователя
        for name, patch in (("get_int", lambda key, default: default),
                            ("get_bool", lambda key, default: default),
                            ("set_value", lambda key, value: None)):
            patcher = mock.patch.object(prefs, name, patch)
            patcher.start()
            self.addCleanup(patcher.stop)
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

    def test_header_shows_github_check_state(self):
        import time
        from dataclasses import replace
        _, alice = self.make_synced_pair()
        status = check_repo(alice)
        self.ui.on_status(status)
        self.assertIn("ещё не проверялся", self.ui.window.header.text())
        self.ui.on_status(replace(status, fetched_at=time.time()))
        self.assertIn("проверен только что", self.ui.window.header.text())
        self.ui.on_status(replace(status, fetched_at=time.time(), fetch_error="нет сети"))
        self.assertIn("не удалось проверить (нет сети)", self.ui.window.header.text())

    def test_pet_pose_follows_status(self):
        from pathlib import Path
        from gitcat.core.monitor import Status
        _, alice = self.make_synced_pair()
        self.ui.on_status(Status())
        self.assertEqual(self.ui.pet.pose, "sleep")
        self.ui.on_status(check_repo(alice))
        self.assertEqual(self.ui.pet.pose, "sleep")
        self.git(alice, "checkout", "--detach")
        self.ui.on_status(check_repo(alice))
        self.assertEqual(self.ui.pet.pose, "alert")
        self.ui.on_status(Status(repo=Path("x"), error="boom"))
        self.assertEqual(self.ui.pet.pose, "meow")

    def test_pet_can_be_switched_off_from_menu(self):
        self.assertTrue(self.ui.pet_enabled)
        self.ui.set_pet_visible(False)
        self.assertFalse(self.ui.pet_enabled)

    @unittest.skipIf(IS_STUB, "нужен настоящий Qt")
    def test_pet_lies_on_the_taskbar_edge(self):
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        work = screen.availableGeometry()
        for level in ("idle", "warning", "error"):                    # у поз разная высота
            self.ui.pet.set_level(level)
            self.assertEqual(self.ui.pet.y() + self.ui.pet.height(), work.y() + work.height())
            self.assertGreaterEqual(self.ui.pet.x(), screen.geometry().x())
