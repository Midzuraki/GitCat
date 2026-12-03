import shutil
from pathlib import Path

from gitcat.core.detector import Problem
from gitcat.core.monitor import Monitor, Status, check_repo
from gitcat.core.registry import Registry
from tests.helpers import GitTestCase
from tests.test_server import wait_for


class StatusLevelTests(GitTestCase):
    def test_levels(self):
        here = Path("x")
        self.assertEqual(Status().level, "idle")
        self.assertEqual(Status(repo=here).level, "ok")
        self.assertEqual(Status(repo=here, error="boom").level, "error")
        warn = Status(repo=here, problems=(Problem("a", "warning"),))
        self.assertEqual(warn.level, "warning")
        both = Status(repo=here, problems=(Problem("a", "warning"), Problem("b", "error")))
        self.assertEqual(both.level, "error")
        self.assertEqual(Status(repo=here, problems=(Problem("a", "info"),)).level, "ok")


class MonitorTests(GitTestCase):
    def setUp(self):
        super().setUp()
        self.registry = Registry()
        self.events = []

    def monitor(self, interval=0.0):
        return Monitor(self.registry, self.events.append, interval=interval)

    def test_idle_is_reported_once_when_nothing_selected(self):
        m = self.monitor()
        m.tick()
        m.tick()
        self.assertEqual([e.level for e in self.events], ["idle"])

    def test_check_on_repo_change_and_no_repeat_for_same_status(self):
        _, alice = self.make_synced_pair()
        m = self.monitor()
        m.tick()
        self.registry.update("terminal", alice)
        m.tick()
        m.tick()                               # состояние то же: повторно не сообщаем
        self.assertEqual([e.level for e in self.events], ["idle", "ok"])
        self.assertEqual(self.events[-1].repo.resolve(), alice.resolve())

    def test_notices_problem_appearing_and_disappearing_in_same_repo(self):
        _, alice = self.make_synced_pair()
        self.registry.update("terminal", alice)
        m = self.monitor()
        m.tick()
        self.git(alice, "checkout", "--detach")
        m.tick()
        self.assertEqual(self.events[-1].level, "warning")
        self.assertEqual([p.id for p in self.events[-1].problems], ["detached_head"])
        self.git(alice, "switch", "main")
        m.tick()
        self.assertEqual([e.level for e in self.events], ["ok", "warning", "ok"])

    def test_interval_is_respected_and_refresh_forces_check(self):
        _, alice = self.make_synced_pair()
        self.registry.update("terminal", alice)
        m = self.monitor(interval=1000)
        m.tick()
        self.git(alice, "checkout", "--detach")
        m.tick()
        self.assertEqual(len(self.events), 1)  # ещё не время
        m.refresh()
        m.tick()
        self.assertEqual(self.events[-1].level, "warning")

    def test_switching_repositories(self):
        a, b = self.make_repo("a"), self.make_repo("b", identity=False)
        m = self.monitor()
        self.registry.update("terminal", a)
        m.tick()
        self.registry.update("terminal", b)
        m.tick()
        self.assertEqual([e.repo.resolve() for e in self.events], [a.resolve(), b.resolve()])
        self.assertEqual(self.events[-1].level, "warning")      # у b нет user.name/email

    def test_vanished_repository_is_an_error_status(self):
        repo = self.make_repo()
        self.registry.update("terminal", repo)
        m = self.monitor()
        m.tick()
        shutil.rmtree(repo)
        m.tick()
        self.assertEqual(self.events[-1].level, "error")
        self.assertTrue(self.events[-1].error)
        self.assertEqual(check_repo(repo).level, "error")

    def test_background_thread_delivers_statuses(self):
        _, alice = self.make_synced_pair()
        m = Monitor(self.registry, self.events.append, interval=0.2, poll=0.05)
        m.start()
        self.addCleanup(m.stop)
        self.registry.update("terminal", alice)
        self.assertTrue(wait_for(lambda: any(e.level == "ok" for e in self.events)))
        self.git(alice, "checkout", "--detach")
        self.assertTrue(wait_for(lambda: self.events[-1].level == "warning"))


class MonitorFetchTests(GitTestCase):
    def setUp(self):
        super().setUp()
        self.registry = Registry()
        self.events = []

    def start(self, **kw):
        m = Monitor(self.registry, self.events.append, interval=0.0, poll=0.05, **kw)
        m.start()
        self.addCleanup(m.stop)
        return m

    def test_fetch_is_off_by_default(self):
        _, alice = self.make_synced_pair()
        self.registry.update("terminal", alice)
        m = Monitor(self.registry, self.events.append, interval=0.0)
        m.tick()
        self.assertIsNone(self.events[-1].fetched_at)

    def test_background_fetch_finds_remote_commits(self):
        origin, alice = self.make_synced_pair()
        bob = self.clone(origin, "bob")
        self.commit_file(bob, "b.txt")
        self.git(bob, "push")
        self.registry.update("terminal", alice)
        self.start(fetch_interval=1000)
        ok = wait_for(lambda: self.events and [p.id for p in self.events[-1].problems] == ["behind_remote"])
        self.assertTrue(ok, [(e.level, [p.id for p in e.problems]) for e in self.events])
        self.assertIsNotNone(self.events[-1].fetched_at)
        self.assertIsNone(self.events[-1].fetch_error)

    def test_fetch_now_picks_up_new_remote_commits(self):
        origin, alice = self.make_synced_pair()
        self.registry.update("terminal", alice)
        m = self.start(fetch_interval=1000)                   # автопроверка редкая
        self.assertTrue(wait_for(lambda: any(e.fetched_at for e in self.events)))
        bob = self.clone(origin, "bob")
        self.commit_file(bob, "b.txt")
        self.git(bob, "push")
        m.fetch_now()                                         # но кнопка проверяет сразу
        self.assertTrue(wait_for(lambda: self.events[-1].state.behind == 1))

    def test_fetch_error_is_reported_in_status(self):
        repo = self.make_repo()
        self.commit_file(repo, "a.txt")
        self.git(repo, "remote", "add", "origin", str(self.tmp / "no-such-remote.git"))
        self.registry.update("terminal", repo)
        self.start(fetch_interval=1000)
        self.assertTrue(wait_for(lambda: any(e.fetch_error for e in self.events)))
        self.assertEqual(self.events[-1].level, "ok")         # проблема сети не делает репозиторий «больным»

    def test_repo_without_remote_is_not_fetched(self):
        repo = self.make_repo()
        self.registry.update("terminal", repo)
        m = self.start(fetch_interval=0.1)
        m.fetch_now()
        self.assertTrue(wait_for(lambda: self.events))
        self.assertIsNone(self.events[-1].fetched_at)
