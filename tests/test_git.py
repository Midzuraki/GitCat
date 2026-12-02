from gitcat.core.git import NotARepoError, find_repo_root, get_state
from tests.helpers import GitTestCase


class GitStateTests(GitTestCase):
    def test_root_found_from_subfolder(self):
        repo = self.make_repo()
        sub = repo / "a" / "b"
        sub.mkdir(parents=True)
        self.assertEqual(find_repo_root(sub).resolve(), repo.resolve())

    def test_not_a_repo(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        self.assertIsNone(find_repo_root(plain))
        with self.assertRaises(NotARepoError):
            get_state(plain)

    def test_empty_repo_has_no_commits(self):
        state = get_state(self.make_repo())
        self.assertFalse(state.has_commits)
        self.assertEqual(state.branch, "main")

    def test_file_states(self):
        repo = self.make_repo()
        self.commit_file(repo, "tracked.txt", "1\n")
        (repo / "tracked.txt").write_text("2\n")           # изменён, не добавлен
        (repo / "new.txt").write_text("n\n")               # untracked
        (repo / "staged.txt").write_text("s\n")
        self.git(repo, "add", "staged.txt")                # staged
        state = get_state(repo)
        self.assertEqual(state.modified, ["tracked.txt"])
        self.assertEqual(state.untracked, ["new.txt"])
        self.assertEqual(state.staged, ["staged.txt"])
        self.assertTrue(state.has_uncommitted)

    def test_non_ascii_and_spaces_in_names(self):
        repo = self.make_repo()
        (repo / "отчёт по лабе.md").write_text("x\n", encoding="utf-8")
        self.assertEqual(get_state(repo).untracked, ["отчёт по лабе.md"])

    def test_ahead_and_upstream(self):
        _, alice = self.make_synced_pair()
        self.commit_file(alice, "more.txt")
        state = get_state(alice)
        self.assertEqual(state.upstream, "origin/main")
        self.assertEqual((state.ahead, state.behind), (1, 0))
        self.assertEqual(state.remotes, ["origin"])

    def test_detached_head(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        self.git(repo, "checkout", "--detach")
        state = get_state(repo)
        self.assertTrue(state.detached)
        self.assertIsNone(state.branch)

    def test_identity_read(self):
        repo = self.make_repo(identity=False)
        state = get_state(repo)
        self.assertEqual((state.user_name, state.user_email), ("", ""))
        self.set_identity(repo)
        state = get_state(repo)
        self.assertEqual((state.user_name, state.user_email), ("Student", "student@example.com"))
