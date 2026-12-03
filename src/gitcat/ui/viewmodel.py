"""Что показывать на вкладке «Ошибки». Без Qt: окно только рисует то, что здесь посчитано."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from gitcat.core.detector import detect
from gitcat.core.git import RepoState
from gitcat.core.monitor import Status

POSE_FOR_LEVEL = {"idle": "sleep", "ok": "sleep", "warning": "alert", "error": "meow"}
_HINT_IDLE = ("Откройте терминал и зайдите в папку проекта (нужен хук: gitcat hooks install) "
              "или выберите репозиторий вручную.")


@dataclass
class ErrorsView:
    level: str = "idle"
    pose: str = "sleep"
    headline: str = ""
    lines: list = field(default_factory=list)       # пояснения под заголовком (по одной строке)
    repo_line: str = ""
    branch_line: str = ""
    github_line: str = ""
    problems: list = field(default_factory=list)    # list[Problem]
    note: str = ""

    @property
    def problem_ids(self) -> list:
        return [p.id for p in self.problems]

    @property
    def count(self) -> int:
        """Сколько проблем показывать в счётчике вкладки (справочные info не считаем)."""
        return sum(1 for p in self.problems if p.severity != "info")


def ago(ts: float, now: float | None = None) -> str:
    seconds = max(0, int((time.time() if now is None else now) - ts))
    if seconds < 10:
        return "только что"
    if seconds < 60:
        return f"{seconds} с назад"
    if seconds < 3600:
        return f"{seconds // 60} мин назад"
    return f"{seconds // 3600} ч назад"


def _level(problems: list) -> str:
    severities = {p.severity for p in problems}
    if "error" in severities:
        return "error"
    if "warning" in severities:
        return "warning"
    return "ok"


def _github_line(status: Status, fetch_enabled: bool, now: float | None) -> str:
    if status.state is None or not status.state.remotes:
        return "GitHub: адрес не настроен"
    if status.fetched_at is None:
        return "GitHub: ещё не проверялся" if fetch_enabled else "GitHub: автопроверка выключена"
    if status.fetch_error:
        return f"GitHub: не удалось проверить ({status.fetch_error})"
    return f"GitHub: проверен {ago(status.fetched_at, now)}"


def build_errors_view(status: Status, *, manual: bool, fetch_enabled: bool,
                      pasted_text: str = "", now: float | None = None) -> ErrorsView:
    text = pasted_text.strip()
    view = ErrorsView()

    if status.repo is not None:
        view.repo_line = f"Репозиторий: {status.repo}"
        if status.state is not None:
            branch = status.state.branch or "detached HEAD"
            mode = "ручной выбор" if manual else "авто, по терминалу"
            view.branch_line = f"Ветка: {branch} · режим: {mode}"
            view.github_line = _github_line(status, fetch_enabled, now)

    # состояние репозитория для правил: если его нет, правила по тексту ошибки всё равно работают
    blank = RepoState(root=Path("."), user_name="-", user_email="-")
    state = status.state or blank
    if text:
        view.problems = detect(state, text)
        if {p.id for p in view.problems} == {p.id for p in status.problems}:
            view.note = "В этом тексте я не нашёл знакомых ошибок git."
    else:
        view.problems = list(status.problems)

    if text:
        n = view.count
        view.headline = (f"Разбор текста: найдено проблем: {n}" if n
                         else "Разбор текста: знакомых ошибок не найдено")
        view.level = _level(view.problems)
    elif status.repo is None:
        view.headline, view.level = "Репозиторий не выбран", "idle"
        view.lines = [_HINT_IDLE]
    elif status.error:
        view.headline, view.level = "Не удалось проверить репозиторий", "error"
        view.lines = [status.error]
    elif view.count:
        view.headline, view.level = f"Найдено проблем: {view.count}", status.level
    else:
        view.headline, view.level = "Всё в порядке", "ok"
        view.lines = ["Проблем не найдено."]

    view.pose = POSE_FOR_LEVEL[view.level]
    return view
