import unittest
from importlib import resources

from gitcat.core.detector import Problem
from gitcat.core.explain import explain, format_html, format_text, load_template

EXPECTED_IDS = {
    "uncommitted_changes", "non_fast_forward", "no_upstream", "no_commits", "wrong_branch_name",
    "no_remote", "no_identity", "merge_conflict", "detached_head", "auth_failed", "repo_not_found",
    "behind_remote", "diverged", "upstream_gone", "rebase_conflict",
}


class ExplainTests(unittest.TestCase):
    def test_every_problem_has_a_complete_template(self):
        for pid in EXPECTED_IDS:
            with self.subTest(pid=pid):
                raw = load_template(pid)
                self.assertEqual(raw["id"], pid)
                for key in ("title", "what", "why", "prevent"):
                    self.assertTrue(raw[key].strip(), key)
                self.assertTrue(raw["fix"])

    def test_no_unused_template_files(self):
        folder = resources.files("gitcat").joinpath("knowledge")
        files = {p.name[:-5] for p in folder.iterdir() if p.name.endswith(".yaml")}
        self.assertEqual(files, EXPECTED_IDS)

    def test_placeholders_are_substituted(self):
        problem = Problem("no_upstream", "error", {"branch": "feature", "remote": "origin"})
        text = format_text(problem, explain(problem))
        self.assertIn("git push -u origin feature", text)
        self.assertNotIn("$branch", text)
        self.assertNotIn("$remote", text)

    def test_unknown_problem_has_fallback(self):
        text = format_text(Problem("nope", "info"), explain(Problem("nope", "info")))
        self.assertIn("нет файла", text)

    def test_all_sections_present(self):
        problem = Problem("detached_head", "warning", {"commit": "abc1234"})
        text = format_text(problem, explain(problem))
        for header in ("Что случилось:", "Почему так:", "Как чинить:", "Как не повторять:"):
            self.assertIn(header, text)
        self.assertIn("abc1234", text)

    def test_html_escapes_user_data_and_renders_lists(self):
        problem = Problem("merge_conflict", "error", {"files": "  - a<b>.txt\n  - c&d.txt"})
        out = format_html(problem, explain(problem))
        self.assertIn("a&lt;b&gt;.txt", out)
        self.assertIn("c&amp;d.txt", out)
        self.assertNotIn("<b>.txt", out)
        self.assertIn("<ul>", out)
        self.assertIn("<ol>", out)

    def test_every_template_renders_to_html(self):
        for pid in EXPECTED_IDS:
            with self.subTest(pid=pid):
                problem = Problem(pid, "warning", {})
                out = format_html(problem, explain(problem))
                self.assertIn("<h4>Как чинить</h4>", out)
