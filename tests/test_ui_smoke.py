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
                            ("get_str", lambda key, default: default),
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
        self.assertEqual(self.ui.window.view.headline, "Всё в порядке")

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
        self.assertEqual(self.ui.window.view.problem_ids, ["detached_head"])
        self.assertEqual(self.ui.window.counter_values[0], 1)

    def test_pasted_error_text_is_explained(self):
        _, alice = self.make_synced_pair()
        self.ui.on_status(check_repo(alice))
        self.ui.window.paste.setPlainText("fatal: The current branch feature has no upstream branch.")
        self.ui.window._render()
        self.assertEqual(self.ui.window.view.problem_ids, ["no_upstream"])
        self.ui.window.paste.setPlainText("всё хорошо, ошибок нет")
        self.ui.window._render()
        self.assertIn("не нашёл знакомых ошибок", self.ui.window.view.note)

    def test_repo_menu_builds(self):
        repo = self.make_repo()
        self.registry.update("terminal", repo)
        self.ui._rebuild_repo_menu()
        self.assertTrue(self.ui.repo_menu.actions())

    def test_banner_shows_github_check_state(self):
        import time
        from dataclasses import replace
        _, alice = self.make_synced_pair()
        status = check_repo(alice)
        self.ui.on_status(status)
        self.assertIn("ещё не проверялся", self.ui.window.view.github_line)
        self.ui.on_status(replace(status, fetched_at=time.time()))
        self.assertIn("проверен только что", self.ui.window.view.github_line)
        self.ui.on_status(replace(status, fetched_at=time.time(), fetch_error="нет сети"))
        self.assertIn("не удалось проверить (нет сети)", self.ui.window.view.github_line)

    def test_search_filters_commands_and_faq_and_switches_tab(self):
        win = self.ui.window
        self.assertEqual(win.current_tab, 0)
        win._on_search("ветка")
        self.assertEqual(win.current_tab, 1)                     # с «Ошибок» перешли к результатам
        self.assertEqual(win.commands.current_id, "branches")
        self.assertGreaterEqual(win.counter_values[1], 1)
        win._on_search("qqqzzz")
        self.assertEqual(win.counter_values[1:], [0, 0])
        self.assertEqual(win.commands.current_id, "")
        win._on_search("")
        self.assertGreater(win.counter_values[1], 5)

    def test_theme_toggle(self):
        win = self.ui.window
        self.assertEqual(win._theme.name, "light")
        win._toggle_theme()
        self.assertEqual(win._theme.name, "dark")
        win._toggle_theme()
        self.assertEqual(win._theme.name, "light")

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
