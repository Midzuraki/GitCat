"""Реестр источников: откуда агент узнаёт, какой репозиторий сейчас активен.

Приоритет: ручной выбор > плагин IDE > терминал. Каждый источник помнит последний
присланный репозиторий. Если терминал зашёл в папку без git, прежний выбор остаётся.
"""

from __future__ import annotations

import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from gitcat.core.git import GitError, find_repo_root

PRIORITY = {"terminal": 1, "ide_plugin": 2, "manual": 3}
MAX_RECENT = 10

_MSYS_PATH = re.compile(r"^/([a-zA-Z])(?:/(.*))?$")


@dataclass(frozen=True)
class Selection:
    source: str
    root: Path
    time: float


def normalize_path(path: str) -> str:
    """Git Bash на Windows присылает /c/Users/..., а нам нужен C:/Users/..."""
    if os.name == "nt":
        m = _MSYS_PATH.match(path)
        if m:
            return f"{m.group(1).upper()}:/{m.group(2) or ''}"
    return path


def resolve_repo(path: str | Path) -> Path | None:
    """Папка (или файл) -> корень репозитория, либо None, если это не репозиторий."""
    path = Path(normalize_path(str(path)))
    if not path.exists():
        return None
    try:
        return find_repo_root(path)
    except GitError:
        return None


class Registry:
    """Потокобезопасный: сервер пишет из своего потока, интерфейс читает из своего."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_source: dict[str, Selection] = {}
        self._recent: list[Path] = []

    def update(self, source: str, path: str | Path) -> Path | None:
        """Запоминает репозиторий для источника. Возвращает его корень или None."""
        if source not in PRIORITY:
            raise ValueError(f"неизвестный источник: {source}")
        root = resolve_repo(path)
        if root is None:
            return None
        with self._lock:
            self._by_source[source] = Selection(source, root, time.time())
            if root in self._recent:
                self._recent.remove(root)
            self._recent.insert(0, root)
            del self._recent[MAX_RECENT:]
        return root

    def clear(self, source: str) -> None:
        """Например, clear('manual') возвращает режим «Авто»."""
        with self._lock:
            self._by_source.pop(source, None)

    def active(self) -> Selection | None:
        with self._lock:
            if not self._by_source:
                return None
            return max(self._by_source.values(), key=lambda s: PRIORITY[s.source])

    def recent(self) -> list[Path]:
        with self._lock:
            return list(self._recent)
