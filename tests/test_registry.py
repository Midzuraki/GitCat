from gitcat.core.registry import MAX_RECENT, Registry
from tests.helpers import GitTestCase


class RegistryTests(GitTestCase):
    def test_terminal_sets_active_and_resolves_root_from_subfolder(self):
        repo = self.make_repo()
        sub = repo / "a" / "b"
        sub.mkdir(parents=True)
        reg = Registry()
        self.assertIsNone(reg.active())
        reg.update("terminal", sub)
        sel = reg.active()
        self.assertEqual(sel.source, "terminal")
        self.assertEqual(sel.root.resolve(), repo.resolve())

    def test_non_repo_is_ignored_and_keeps_previous_choice(self):
        repo = self.make_repo()
        plain = self.tmp / "plain"
        plain.mkdir()
        reg = Registry()
        reg.update("terminal", repo)
        self.assertIsNone(reg.update("terminal", plain))
        self.assertIsNone(reg.update("terminal", self.tmp / "no-such-folder"))
        self.assertEqual(reg.active().root.resolve(), repo.resolve())

    def test_priority_manual_over_plugin_over_terminal(self):
        a, b, c = (self.make_repo(n) for n in "abc")
        reg = Registry()
        reg.update("manual", a)
        reg.update("ide_plugin", b)
        reg.update("terminal", c)          # терминал свежее, но приоритет ниже
        self.assertEqual(reg.active().source, "manual")
        reg.clear("manual")                # режим «Авто»
        self.assertEqual(reg.active().source, "ide_plugin")
        reg.clear("ide_plugin")
        self.assertEqual(reg.active().root.resolve(), c.resolve())

    def test_unknown_source_rejected(self):
        with self.assertRaises(ValueError):
            Registry().update("telepathy", self.make_repo())

    def test_recent_is_unique_newest_first_and_capped(self):
        repos = [self.make_repo(f"r{i}") for i in range(MAX_RECENT + 3)]
        reg = Registry()
        for r in repos:
            reg.update("terminal", r)
        reg.update("terminal", repos[-2])  # повторный заход: переезжает наверх, без дублей
        recent = reg.recent()
        self.assertEqual(len(recent), MAX_RECENT)
        self.assertEqual(len(set(recent)), MAX_RECENT)
        self.assertEqual(recent[0].resolve(), repos[-2].resolve())
