from pathlib import Path

from gitcat.core.monitor import Status, check_repo
from gitcat.ui.viewmodel import ago, build_errors_view
from tests.helpers import GitTestCase


def view(status, **kw):
    kw.setdefault("manual", False)
    kw.setdefault("fetch_enabled", True)
    return build_errors_view(status, **kw)


class AgoTests(GitTestCase):
    def test_ago(self):
        self.assertEqual(ago(100, now=105), "только что")
        self.assertEqual(ago(100, now=130), "30 с назад")
        self.assertEqual(ago(100, now=220), "2 мин назад")
        self.assertEqual(ago(0, now=7300), "2 ч назад")
        self.assertEqual(ago(500, now=100), "только что")        # часы «прыгнули» назад: без отрицательных чисел


class ErrorsViewTests(GitTestCase):
    def test_no_repository_yet(self):
        v = view(Status())
        self.assertEqual((v.level, v.pose, v.count), ("idle", "sleep", 0))
        self.assertEqual(v.headline, "Репозиторий не выбран")
        self.assertIn("gitcat hooks install", v.lines[0])

    def test_healthy_repository(self):
        _, alice = self.make_synced_pair()
        v = view(check_repo(alice))
        self.assertEqual((v.headline, v.level, v.pose), ("Всё в порядке", "ok", "sleep"))
        self.assertIn(str(check_repo(alice).repo), v.repo_line)
        self.assertIn("main", v.branch_line)
        self.assertIn("авто", v.branch_line)
        self.assertEqual(v.github_line, "GitHub: ещё не проверялся")

    def test_mode_and_github_lines(self):
        _, alice = self.make_synced_pair()
        st = check_repo(alice)
        self.assertIn("ручной выбор", view(st, manual=True).branch_line)
        self.assertEqual(view(st, fetch_enabled=False).github_line, "GitHub: автопроверка выключена")
        from dataclasses import replace
        self.assertEqual(view(replace(st, fetched_at=1000.0), now=1003.0).github_line, "GitHub: проверен только что")
        self.assertIn("не удалось проверить (нет сети)",
                      view(replace(st, fetched_at=1000.0, fetch_error="нет сети")).github_line)
        no_remote = check_repo(self.make_repo())
        self.assertEqual(view(no_remote).github_line, "GitHub: адрес не настроен")

    def test_problems_set_headline_pose_and_counter(self):
        _, alice = self.make_synced_pair()
        self.git(alice, "checkout", "--detach")
        v = view(check_repo(alice))
        self.assertEqual((v.headline, v.level, v.pose, v.count), ("Найдено проблем: 1", "warning", "alert", 1))
        self.assertEqual(v.problem_ids, ["detached_head"])

    def test_error_status(self):
        v = view(Status(repo=Path("x"), error="папка пропала"))
        self.assertEqual((v.headline, v.level, v.pose), ("Не удалось проверить репозиторий", "error", "meow"))
        self.assertEqual(v.lines, ["папка пропала"])

    def test_pasted_text_is_explained_even_without_repository(self):
        v = view(Status(), pasted_text="fatal: The current branch feature has no upstream branch.")
        self.assertEqual(v.problem_ids, ["no_upstream"])
        self.assertTrue(v.headline.startswith("Разбор текста: найдено проблем: 1"))
        self.assertEqual((v.level, v.pose, v.note), ("error", "meow", ""))

    def test_pasted_text_adds_to_repository_state(self):
        _, alice = self.make_synced_pair()
        (alice / "report.md").write_text("x\n")
        v = view(check_repo(alice), pasted_text="Everything up-to-date")
        self.assertEqual(v.problem_ids, ["uncommitted_changes"])

    def test_unknown_text(self):
        v = view(Status(), pasted_text="всё хорошо, ошибок нет")
        self.assertEqual(v.problems, [])
        self.assertEqual(v.headline, "Разбор текста: знакомых ошибок не найдено")
        self.assertIn("не нашёл знакомых ошибок", v.note)
