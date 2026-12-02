"""Монитор: следит за активным репозиторием и сообщает, что в нём не так.

Не зависит от Qt: интерфейс просто подписывается на `on_status`. Проверка запускается
сразу при смене репозитория и затем периодически (студент починил, и котик успокоился).
"""

from __future__ import annotations

import threading
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from gitcat.core.detector import Problem, detect
from gitcat.core.git import RepoState, get_state
from gitcat.core.registry import Registry


@dataclass(frozen=True)
class Status:
    repo: Path | None = None             # None: репозиторий ещё не выбран
    state: RepoState | None = None
    problems: tuple = ()                 # tuple[Problem, ...]
    error: str | None = None             # git не запустился, папка пропала и т.п.

    @property
    def level(self) -> str:
        """idle (ждём репозиторий) | ok | warning | error."""
        if self.repo is None:
            return "idle"
        if self.error:
            return "error"
        severities = {p.severity for p in self.problems}
        if "error" in severities:
            return "error"
        if "warning" in severities:
            return "warning"
        return "ok"


def check_repo(root: Path) -> Status:
    try:
        state = get_state(root)
    except Exception as exc:  # noqa: BLE001 - любая беда с git это статус «ошибка», а не падение агента
        return Status(repo=root, error=str(exc))
    return Status(repo=state.root, state=state, problems=tuple(detect(state)))


class Monitor:
    def __init__(self, registry: Registry, on_status: Callable[[Status], None],
                 interval: float = 3.0, poll: float = 0.3):
        self._registry = registry
        self._on_status = on_status
        self._interval = interval        # как часто перепроверять тот же репозиторий
        self._poll = poll                # как часто смотреть, не сменился ли репозиторий
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._force = False
        self._thread: threading.Thread | None = None
        self._last_root: Path | None = None
        self._last_check = 0.0
        self._last_status: Status | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="gitcat-monitor")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout=5)

    def refresh(self) -> None:
        """Проверить прямо сейчас (например, после ручного выбора репозитория)."""
        self._force = True
        self._wake.set()

    def tick(self) -> None:
        """Один шаг: проверяет репозиторий, если он сменился, пора или попросили."""
        sel = self._registry.active()
        root = sel.root if sel else None
        now = time.monotonic()
        if not (root != self._last_root or self._force or now - self._last_check >= self._interval):
            return
        self._force = False
        status = check_repo(root) if root else Status()
        self._last_root, self._last_check = root, now
        if status != self._last_status:
            self._last_status = status
            self._on_status(status)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - ошибка в обработчике не должна убить слежение
                traceback.print_exc()
            self._wake.wait(self._poll)
            self._wake.clear()
