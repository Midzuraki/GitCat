"""Где агент хранит свои файлы (одинаково понимают и Python, и скрипты хуков)."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """Папка данных агента. Переменная GITCAT_HOME переопределяет её (нужно для тестов)."""
    override = os.environ.get("GITCAT_HOME")
    if override:
        return Path(override)
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "gitcat"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "gitcat"


def info_file() -> Path:
    """Файл «порт токен»: по нему хуки находят запущенного агента."""
    return data_dir() / "server.info"


def hooks_dir() -> Path:
    return data_dir() / "hooks"
