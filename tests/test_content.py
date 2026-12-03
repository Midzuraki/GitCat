import unittest

from gitcat.content.blocks import (Bullets, Cmd, Entry, H, P, Step, is_command, matches, text_blocks)
from gitcat.content.commands import COMMANDS
from gitcat.content.faq import FAQ
from gitcat.content.problems import explanation_blocks
from gitcat.core.detector import Problem
from gitcat.core.explain import explain
from tests.test_explain import EXPECTED_IDS


class ContentTests(unittest.TestCase):
    def test_entries_are_complete_and_ids_unique(self):
        for name, entries in (("команды", COMMANDS), ("FAQ", FAQ)):
            with self.subTest(section=name):
                ids = [e.id for e in entries]
                self.assertEqual(len(ids), len(set(ids)))
                for e in entries:
                    self.assertTrue(e.title.strip() and e.summary.strip() and e.blocks, e.id)

    def test_every_cmd_block_is_a_real_command(self):
        for e in COMMANDS + FAQ:
            for b in e.blocks:
                if isinstance(b, Cmd):
                    self.assertTrue(is_command(b.cmd), f"{e.id}: {b.cmd}")

    def test_requested_topics_exist(self):
        titles = " | ".join(e.title.lower() for e in COMMANDS)
        self.assertIn("коммит", titles)         # «Как сделать commit и что это»
        self.assertIn("ветки", titles)          # «Как работать с ветками и для чего они»
        self.assertGreaterEqual(len(COMMANDS), 8)
        self.assertGreaterEqual(len(FAQ), 10)

    def test_is_command(self):
        for yes in ("git status", "git", "git commit -m \"x\"", "  git add -A", "ssh -T git@github.com"):
            self.assertTrue(is_command(yes), yes)
        for no in ("открыть файл и найти маркеры", "gitignore", "github.com", "Git is great"):
            self.assertFalse(is_command(no), no)

    def test_search(self):
        branches = next(e for e in COMMANDS if e.id == "branches")
        self.assertTrue(matches(branches, ""))
        self.assertTrue(matches(branches, "ВЕТКА"))                 # регистр не важен
        self.assertTrue(matches(branches, "switch ветк"))           # все слова должны встретиться
        self.assertFalse(matches(branches, "switch слон"))
        self.assertFalse(matches(branches, "qqqzzz"))
        self.assertTrue([e for e in COMMANDS if matches(e, "commit")])
        self.assertTrue([e for e in FAQ if matches(e, "force")])

    def test_text_blocks(self):
        blocks = text_blocks("Файлы:\n- a.txt\n- b.txt\nИтог")
        self.assertEqual(blocks, [P("Файлы:"), Bullets(("a.txt", "b.txt")), P("Итог")])

    def test_every_problem_becomes_numbered_card_blocks(self):
        for pid in EXPECTED_IDS:
            with self.subTest(pid=pid):
                blocks = explanation_blocks(explain(Problem(pid, "warning", {})))
                self.assertEqual([b.text for b in blocks if isinstance(b, H)],
                                 ["Что случилось", "Почему так", "Как чинить", "Как не повторять"])
                steps = [b for b in blocks if isinstance(b, Step)]
                self.assertEqual([s.n for s in steps], list(range(1, len(steps) + 1)))
                self.assertTrue(steps)


if __name__ == "__main__":
    unittest.main()
