"""Монитор: следит за активным репозиторием и сообщает, что в нём не так.

Не зависит от Qt: интерфейс просто подписывается на `on_status`. Проверка запускается
сразу при смене репозитория и затем периодически (студент починил, и котик успокоился).
"""

from __future__ import annotations

import threading
import time
import traceback
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from gitcat.core.detector import Problem, detect
from gitcat.core.git import GitError, RepoState, fetch_remote, get_state, remote_for
from gitcat.core.registry import Registry


@dataclass(frozen=True)
class Status:
    repo: Path | None = None             # None: репозиторий ещё не выбран
    state: RepoState | None = None
    problems: tuple = ()                 # tuple[Problem, ...]
    error: str | None = None             # git не запустился, папка пропала и т.п.
    fetched_at: float | None = None      # когда в последний раз обновляли сведения о GitHub (time.time())
    fetch_error: str | None = None       # почему не получилось (нет сети, нет доступа...)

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


@dataclass(frozen=True)
class FetchInfo:
    at: float
    error: str | None


def _short_error(stderr: str) -> str:
    lines = [line.strip() for line in stderr.splitlines() if line.strip()]
    return lines[-1][:200] if lines else "git fetch завершился с ошибкой"


class Monitor:
    """fetch_interval: как часто обновлять сведения о GitHub (секунды); None: только по fetch_now()."""

    def __init__(self, registry: Registry, on_status: Callable[[Status], None],
                 interval: float = 3.0, poll: float = 0.3, fetch_interval: float | None = None):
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
        self._fetch_interval = fetch_interval
        self._fetch_info: dict = {}              # Path -> FetchInfo
        self._fetch_tried: dict = {}             # Path -> время последней попытки (monotonic)
        self._fetch_running = False
        self._fetch_force = False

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

    def fetch_now(self) -> None:
        """Обновить сведения о GitHub прямо сейчас (кнопка «Проверить GitHub»)."""
        self._fetch_force = True
        self.refresh()

    def _maybe_fetch(self, root: Path, state: RepoState | None, now: float) -> None:
        if state is None or self._fetch_running:
            return
        if self._fetch_interval is None and not self._fetch_force:
            return
        remote = remote_for(state)
        if remote is None:
            self._fetch_force = False
            return
        last = self._fetch_tried.get(root)
        due = (self._fetch_force or last is None
               or (self._fetch_interval is not None and now - last >= self._fetch_interval))
        if not due:
            return
        self._fetch_force = False
        self._fetch_tried[root] = now
        self._fetch_running = True
        threading.Thread(target=self._do_fetch, args=(root, remote), daemon=True,
                         name="gitcat-fetch").start()

    def _do_fetch(self, root: Path, remote: str) -> None:
        # отдельный поток: сеть может отвечать долго, а статус должен обновляться сразу
        try:
            res = fetch_remote(root, remote)
            info = FetchInfo(time.time(), None if res.ok else _short_error(res.stderr))
        except GitError as exc:
            info = FetchInfo(time.time(), str(exc))
        except Exception as exc:  # noqa: BLE001
            info = FetchInfo(time.time(), f"{type(exc).__name__}: {exc}")
        self._fetch_info[root] = info
        self._fetch_running = False
        self._force = True                 # перепроверить: после fetch могли появиться новые коммиты
        self._wake.set()

    def tick(self) -> None:
        """Один шаг: проверяет репозиторий, если он сменился, пора или попросили."""
        sel = self._registry.active()
        root = sel.root if sel else None
        now = time.monotonic()
        if not (root != self._last_root or self._force or now - self._last_check >= self._interval):
            return
        self._force = False
        if root:
            status = check_repo(root)
            self._maybe_fetch(root, status.state, now)
            info = self._fetch_info.get(root)
            if info:
                status = replace(status, fetched_at=info.at, fetch_error=info.error)
        else:
            status = Status()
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
