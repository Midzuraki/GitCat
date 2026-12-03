"""Общие помощники для тестов: настоящие временные репозитории и настоящий git."""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class GitTestCase(unittest.TestCase):
    """Каждый тест живёт в своей временной папке с изолированной настройкой git
    (без чужих глобальных user.name/email), чтобы результат не зависел от машины."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

        home = self.tmp / "home"
        home.mkdir()
        config = home / "gitconfig"
        config.write_text('[init]\n\tdefaultBranch = main\n'
                          '[protocol "file"]\n\tallow = always\n', encoding="utf-8")
        patcher = mock.patch.dict(os.environ, {
            "HOME": str(home), "USERPROFILE": str(home),
            "GIT_CONFIG_GLOBAL": str(config), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        for var in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME",
                    "GIT_COMMITTER_EMAIL", "EMAIL", "GIT_DIR", "GIT_WORK_TREE"):
            os.environ.pop(var, None)

    # ----- git -----

    def git(self, cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        env = dict(os.environ, LC_ALL="C")
        proc = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True,
                              text=True, encoding="utf-8")
        if check and proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} упал:\n{proc.stdout}{proc.stderr}")
        return proc

    def push(self, cwd: Path, *args: str) -> str:
        """Запускает настоящий git push и возвращает его вывод (как увидит студент)."""
        proc = self.git(cwd, "push", *args, check=False)
        return proc.stdout + proc.stderr

    # ----- репозитории -----

    def set_identity(self, repo: Path) -> None:
        self.git(repo, "config", "user.name", "Student")
        self.git(repo, "config", "user.email", "student@example.com")

    def commit_file(self, repo: Path, name: str, text: str = "x\n", msg: str = "commit") -> None:
        (repo / name).write_text(text, encoding="utf-8")
        self.git(repo, "add", name)
        self.git(repo, "commit", "-m", msg)

    def make_repo(self, name: str = "work", branch: str = "main", identity: bool = True) -> Path:
        repo = self.tmp / name
        repo.mkdir()
        self.git(repo, "init", "-b", branch)
        if identity:
            self.set_identity(repo)
        return repo

    def make_origin(self) -> Path:
        origin = self.tmp / "origin.git"
        origin.mkdir()
        self.git(origin, "init", "--bare", "-b", "main")
        return origin

    def clone(self, origin: Path, name: str) -> Path:
        self.git(self.tmp, "clone", str(origin), name)
        repo = self.tmp / name
        self.set_identity(repo)
        return repo

    def make_synced_pair(self) -> tuple[Path, Path]:
        """Удалённый репозиторий + клон `alice`, в котором всё отправлено и связано."""
        origin = self.make_origin()
        alice = self.clone(origin, "alice")
        self.commit_file(alice, "README.md", "hello\n", "init")
        self.git(alice, "push", "-u", "origin", "main")
        return origin, alice
