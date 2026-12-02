"""Запуск git и разбор состояния репозитория."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class GitError(Exception):
    """git не смог выполнить команду (таймаут, не запустился)."""


class GitNotFoundError(GitError):
    """git не установлен или его нет в PATH."""


class NotARepoError(GitError):
    """Папка не находится внутри git-репозитория."""


@dataclass(frozen=True)
class GitResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def run_git(args: list[str], cwd: str | Path, timeout: float = 15.0) -> GitResult:
    """Запускает git с английскими сообщениями и UTF-8 (чтобы вывод был стабильным)."""
    if shutil.which("git") is None:
        raise GitNotFoundError(
            "Git не найден. Установите его (https://git-scm.com) и перезапустите программу."
        )

    env = dict(os.environ)
    env["LC_ALL"] = "C"
    env["LANGUAGE"] = "C"
    env["GIT_TERMINAL_PROMPT"] = "0"  # никогда не ждать ввода пароля

    kwargs: dict = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW: без мигающего окна

    try:
        proc = subprocess.run(
            ["git", "-c", "core.quotepath=false", *args],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            timeout=timeout,
            **kwargs,
        )
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"git {' '.join(args)} завис дольше {timeout} с") from exc
    except FileNotFoundError as exc:  # папка cwd не существует
        raise GitError(f"Папка не найдена: {cwd}") from exc

    return GitResult(
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


def find_repo_root(path: str | Path) -> Path | None:
    """Корень репозитория, в котором лежит папка, или None, если это не репозиторий."""
    path = Path(path)
    if path.is_file():
        path = path.parent
    res = run_git(["rev-parse", "--show-toplevel"], cwd=path)
    if not res.ok:
        return None
    return Path(res.stdout.strip())


@dataclass
class RepoState:
    """Снимок состояния репозитория на момент вызова."""

    root: Path
    branch: str | None = None          # None, если detached HEAD
    detached: bool = False
    head_oid: str | None = None        # None, если коммитов ещё нет
    upstream: str | None = None        # например "origin/main"
    ahead: int = 0
    behind: int = 0
    untracked: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)   # изменены, но не добавлены
    staged: list[str] = field(default_factory=list)     # добавлены (git add), но не закоммичены
    conflicted: list[str] = field(default_factory=list)
    remotes: list[str] = field(default_factory=list)
    user_name: str = ""
    user_email: str = ""

    @property
    def has_commits(self) -> bool:
        return self.head_oid is not None

    @property
    def has_uncommitted(self) -> bool:
        return bool(self.untracked or self.modified or self.staged)


def _parse_status(text: str, state: RepoState) -> None:
    """Разбор `git status --porcelain=v2 --branch`."""
    for line in text.splitlines():
        if line.startswith("# branch.oid "):
            oid = line.split(" ", 2)[2]
            state.head_oid = None if oid == "(initial)" else oid
        elif line.startswith("# branch.head "):
            head = line.split(" ", 2)[2]
            state.detached = head == "(detached)"
            state.branch = None if state.detached else head
        elif line.startswith("# branch.upstream "):
            state.upstream = line.split(" ", 2)[2]
        elif line.startswith("# branch.ab "):
            plus, minus = line.split(" ")[2:4]
            state.ahead, state.behind = int(plus[1:]), int(minus[1:])
        elif line.startswith("1 "):
            parts = line.split(" ", 8)
            _classify(parts[1], parts[8], state)
        elif line.startswith("2 "):
            parts = line.split(" ", 9)
            _classify(parts[1], parts[9].split("\t")[0], state)
        elif line.startswith("u "):
            state.conflicted.append(line.split(" ", 10)[10])
        elif line.startswith("? "):
            state.untracked.append(line[2:])


def _classify(xy: str, path: str, state: RepoState) -> None:
    if xy[0] != ".":
        state.staged.append(path)
    if xy[1] != ".":
        state.modified.append(path)


def get_state(path: str | Path) -> RepoState:
    """Собирает состояние репозитория. Бросает NotARepoError, если это не репозиторий."""
    root = find_repo_root(path)
    if root is None:
        raise NotARepoError(f"{path} не является git-репозиторием")

    state = RepoState(root=root)

    status = run_git(["status", "--porcelain=v2", "--branch"], cwd=root)
    if status.ok:
        _parse_status(status.stdout, state)

    remotes = run_git(["remote"], cwd=root)
    if remotes.ok:
        state.remotes = remotes.stdout.split()

    # `git config` возвращает код 1, если значение не задано, это нормально
    state.user_name = run_git(["config", "user.name"], cwd=root).stdout.strip()
    state.user_email = run_git(["config", "user.email"], cwd=root).stdout.strip()

    return state
