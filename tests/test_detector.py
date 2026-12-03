"""Каждый тест воспроизводит ошибку настоящим git и проверяет, что её находят."""

from gitcat.core.detector import detect
from gitcat.core.git import get_state
from tests.helpers import GitTestCase


def ids(problems):
    return {p.id for p in problems}


class DetectorTests(GitTestCase):
    def check(self, repo, out=""):
        return detect(get_state(repo), out)

    def test_healthy_repo_has_no_problems(self):
        _, alice = self.make_synced_pair()
        self.assertEqual(self.check(alice), [])

    def test_up_to_date_but_nothing_committed(self):
        _, alice = self.make_synced_pair()
        (alice / "report.md").write_text("текст\n", encoding="utf-8")
        out = self.push(alice)
        self.assertIn("Everything up-to-date", out)
        problems = self.check(alice, out)
        self.assertEqual(ids(problems), {"uncommitted_changes"})
        self.assertIn("report.md", problems[0].context["files"])

    def test_truly_up_to_date_is_not_a_problem(self):
        _, alice = self.make_synced_pair()
        out = self.push(alice)
        self.assertIn("Everything up-to-date", out)
        self.assertEqual(self.check(alice, out), [])

    def test_non_fast_forward(self):
        origin, alice = self.make_synced_pair()
        bob = self.clone(origin, "bob")
        self.commit_file(alice, "a.txt")
        self.git(alice, "push")
        self.commit_file(bob, "b.txt")
        out = self.push(bob)
        self.assertIn("rejected", out)
        problems = self.check(bob, out)
        self.assertEqual(ids(problems), {"non_fast_forward"})
        self.assertEqual(problems[0].context["remote"], "origin")

    def test_no_upstream(self):
        _, alice = self.make_synced_pair()
        self.git(alice, "switch", "-c", "feature")
        self.commit_file(alice, "f.txt")
        out = self.push(alice)
        self.assertIn("no upstream branch", out)
        problems = self.check(alice, out)
        self.assertEqual(ids(problems), {"no_upstream"})
        self.assertEqual(problems[0].context["branch"], "feature")

    def test_no_commits_yet(self):
        repo = self.make_repo()
        self.git(repo, "remote", "add", "origin", str(self.make_origin()))
        out = self.push(repo, "-u", "origin", "main")
        self.assertIn("src refspec main does not match any", out)
        self.assertEqual(ids(self.check(repo, out)), {"no_commits"})

    def test_master_instead_of_main(self):
        repo = self.make_repo(branch="master")
        self.commit_file(repo, "a.txt")
        self.git(repo, "remote", "add", "origin", str(self.make_origin()))
        out = self.push(repo, "origin", "main")
        problems = self.check(repo, out)
        self.assertEqual(ids(problems), {"wrong_branch_name"})
        self.assertEqual(problems[0].context["refspec"], "main")
        self.assertEqual(problems[0].context["branch"], "master")

    def test_no_remote_at_all(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        out = self.push(repo)
        self.assertEqual(ids(self.check(repo, out)), {"no_remote"})

    def test_remote_name_typo(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        self.git(repo, "remote", "add", "origin", str(self.make_origin()))
        out = self.push(repo, "orgin", "main")
        problems = self.check(repo, out)
        self.assertEqual(ids(problems), {"no_remote"})
        self.assertIn("origin", problems[0].context["remotes"])

    def test_missing_identity(self):
        repo = self.make_repo(identity=False)
        problems = self.check(repo)
        self.assertEqual(ids(problems), {"no_identity"})
        self.assertEqual(problems[0].severity, "warning")

    def test_identity_error_from_commit_text(self):
        repo = self.make_repo(identity=False)
        out = "fatal: unable to auto-detect email address (got 'x@y.(none)')"
        problems = self.check(repo, out)
        self.assertEqual(problems[0].severity, "error")

    def test_merge_conflict(self):
        repo = self.make_repo()
        self.commit_file(repo, "f.txt", "a\n")
        self.git(repo, "switch", "-c", "other")
        self.commit_file(repo, "f.txt", "b\n")
        self.git(repo, "switch", "main")
        self.commit_file(repo, "f.txt", "c\n")
        self.git(repo, "merge", "other", check=False)
        problems = self.check(repo)
        self.assertEqual(ids(problems), {"merge_conflict"})
        self.assertIn("f.txt", problems[0].context["files"])

    def test_detached_head(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        self.git(repo, "checkout", "--detach")
        problems = self.check(repo)
        self.assertEqual(ids(problems), {"detached_head"})
        self.assertEqual(len(problems[0].context["commit"]), 7)

    def test_auth_and_not_found_texts(self):
        _, alice = self.make_synced_pair()
        cases = {
            "remote: Invalid username or password.\nfatal: Authentication failed for 'https://github.com/a/b.git/'": "auth_failed",
            "git@github.com: Permission denied (publickey).": "auth_failed",
            "remote: Repository not found.\nfatal: repository 'https://github.com/a/b.git/' not found": "repo_not_found",
        }
        for text, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(ids(self.check(alice, text)), {expected})

    def test_errors_sorted_before_warnings(self):
        repo = self.make_repo(identity=False)
        self.commit_file_without_identity(repo)
        self.git(repo, "checkout", "--detach")
        severities = [p.severity for p in self.check(repo)]
        self.assertEqual(severities, sorted(severities, key={"error": 0, "warning": 1}.get))

    def commit_file_without_identity(self, repo):
        (repo / "a.txt").write_text("x\n")
        self.git(repo, "add", "a.txt")
        self.git(repo, "-c", "user.name=T", "-c", "user.email=t@e.x", "commit", "-m", "c")


class RemoteDivergenceTests(GitTestCase):
    check = DetectorTests.check
    """Расхождение с GitHub: второй «студент» (bob) отправляет коммиты, а alice смотрит."""

    def pair_with_bob_pushed(self):
        origin, alice = self.make_synced_pair()
        bob = self.clone(origin, "bob")
        self.commit_file(bob, "b.txt", msg="от bob")
        self.git(bob, "push")
        return origin, alice, bob

    def test_nothing_is_known_until_fetch(self):
        _, alice, _ = self.pair_with_bob_pushed()
        self.assertEqual(self.check(alice), [])          # о чужих коммитах git ещё не знает

    def test_behind_remote(self):
        _, alice, _ = self.pair_with_bob_pushed()
        self.git(alice, "fetch")
        problems = self.check(alice)
        self.assertEqual(ids(problems), {"behind_remote"})
        self.assertEqual(problems[0].severity, "warning")
        self.assertEqual(problems[0].context["behind"], "1")

    def test_diverged(self):
        _, alice, _ = self.pair_with_bob_pushed()
        self.commit_file(alice, "a.txt", msg="от alice")
        self.git(alice, "fetch")
        problems = self.check(alice)
        self.assertEqual(ids(problems), {"diverged"})
        self.assertEqual(problems[0].severity, "error")
        self.assertEqual((problems[0].context["ahead"], problems[0].context["behind"]), ("1", "1"))

    def test_diverged_is_not_duplicated_by_push_error_text(self):
        _, alice, _ = self.pair_with_bob_pushed()
        self.commit_file(alice, "a.txt")
        self.git(alice, "fetch")
        out = self.push(alice)
        self.assertIn("rejected", out)
        self.assertEqual(ids(self.check(alice, out)), {"diverged"})

    def test_dirty_note_when_behind_with_uncommitted_files(self):
        _, alice, _ = self.pair_with_bob_pushed()
        self.git(alice, "fetch")
        self.assertEqual(self.check(alice)[0].context["dirty_note"], "")
        (alice / "draft.txt").write_text("x\n")
        self.assertIn("git stash", self.check(alice)[0].context["dirty_note"])

    def test_upstream_branch_deleted_on_remote(self):
        _, alice = self.make_synced_pair()
        self.git(alice, "switch", "-c", "feature")
        self.commit_file(alice, "f.txt")
        self.git(alice, "push", "-u", "origin", "feature")
        self.assertEqual(self.check(alice), [])
        self.git(alice, "push", "origin", "--delete", "feature")
        self.git(alice, "fetch", "--prune")
        problems = self.check(alice)
        self.assertEqual(ids(problems), {"upstream_gone"})
        self.assertEqual(problems[0].context["branch"], "feature")

    def test_rebase_conflict_is_not_called_merge_or_detached(self):
        repo = self.make_repo()
        self.commit_file(repo, "f.txt", "a\n")
        self.git(repo, "switch", "-c", "other")
        self.commit_file(repo, "f.txt", "b\n")
        self.git(repo, "switch", "main")
        self.commit_file(repo, "f.txt", "c\n")
        self.git(repo, "rebase", "other", check=False)
        self.assertEqual(ids(self.check(repo)), {"rebase_conflict"})
