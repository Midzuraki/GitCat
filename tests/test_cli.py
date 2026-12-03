import contextlib
import io

from gitcat.cli import EXIT_FAILED, EXIT_OK, EXIT_PROBLEMS, main
from tests.helpers import GitTestCase


class CliTests(GitTestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_healthy_repo(self):
        _, alice = self.make_synced_pair()
        code, out, _ = self.run_cli("check", str(alice))
        self.assertEqual(code, EXIT_OK)
        self.assertIn("проблем не найдено", out)

    def test_problem_is_explained(self):
        _, alice = self.make_synced_pair()
        (alice / "report.md").write_text("x\n")
        push_out = self.push(alice)
        code, out, _ = self.run_cli("check", str(alice), "--push-output", push_out)
        self.assertEqual(code, EXIT_PROBLEMS)
        self.assertIn("report.md", out)
        self.assertIn("git add -A", out)
        self.assertIn("Как чинить:", out)

    def test_not_a_repo(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        code, _, err = self.run_cli("check", str(plain))
        self.assertEqual(code, EXIT_FAILED)
        self.assertIn("git init", err)

    def test_fetch_flag_reveals_remote_changes(self):
        origin, alice = self.make_synced_pair()
        bob = self.clone(origin, "bob")
        self.commit_file(bob, "b.txt")
        self.git(bob, "push")
        code, out, _ = self.run_cli("check", str(alice))
        self.assertEqual(code, EXIT_OK)                       # без fetch ничего не видно
        code, out, _ = self.run_cli("check", str(alice), "--fetch")
        self.assertEqual(code, EXIT_PROBLEMS)
        self.assertIn("git pull", out)
