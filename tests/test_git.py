from gitcat.core.git import NotARepoError, fetch_remote, find_repo_root, get_state, remote_for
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

    def test_ab_known_only_with_existing_upstream(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        self.assertFalse(get_state(repo).ab_known)
        _, alice = self.make_synced_pair()
        self.assertTrue(get_state(alice).ab_known)

    def test_unfinished_operation_is_detected(self):
        repo = self.make_repo()
        self.assertIsNone(get_state(repo).operation)
        self.commit_file(repo, "f.txt", "a\n")
        self.git(repo, "switch", "-c", "other")
        self.commit_file(repo, "f.txt", "b\n")
        self.git(repo, "switch", "main")
        self.commit_file(repo, "f.txt", "c\n")
        self.git(repo, "merge", "other", check=False)
        self.assertEqual(get_state(repo).operation, "merge")
        self.git(repo, "merge", "--abort")
        self.git(repo, "rebase", "other", check=False)
        self.assertEqual(get_state(repo).operation, "rebase")

    def test_fetch_makes_remote_commits_visible_without_touching_files(self):
        origin, alice = self.make_synced_pair()
        bob = self.clone(origin, "bob")
        self.commit_file(bob, "b.txt")
        self.git(bob, "push")
        (alice / "draft.txt").write_text("мой черновик\n", encoding="utf-8")
        self.assertEqual(get_state(alice).behind, 0)
        res = fetch_remote(alice, "origin")
        self.assertTrue(res.ok, res.stderr)
        state = get_state(alice)
        self.assertEqual(state.behind, 1)
        self.assertFalse((alice / "b.txt").exists())                      # рабочие файлы не тронуты
        self.assertEqual((alice / "draft.txt").read_text(encoding="utf-8"), "мой черновик\n")

    def test_fetch_failure_is_reported_not_raised(self):
        repo = self.make_repo()
        self.git(repo, "remote", "add", "origin", str(self.tmp / "no-such-remote.git"))
        res = fetch_remote(repo, "origin")
        self.assertFalse(res.ok)
        self.assertTrue(res.stderr.strip())

    def test_remote_for(self):
        _, alice = self.make_synced_pair()
        self.assertEqual(remote_for(get_state(alice)), "origin")
        self.assertIsNone(remote_for(get_state(self.make_repo())))
