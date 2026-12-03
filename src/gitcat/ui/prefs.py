"""Мелкие настройки интерфейса (положение котика, показывать ли его). Ошибки хранилища не критичны."""

from __future__ import annotations

from PySide6.QtCore import QSettings


def _settings() -> QSettings:
    return QSettings("GitCat", "GitCat")


def get_int(key: str, default: int) -> int:
    try:
        return int(_settings().value(key, default))
    except Exception:  # noqa: BLE001
        return default


def get_str(key: str, default: str) -> str:
    try:
        return str(_settings().value(key, default))
    except Exception:  # noqa: BLE001
        return default


def get_bool(key: str, default: bool) -> bool:
    try:
        return str(_settings().value(key, default)).lower() in ("1", "true", "yes")
    except Exception:  # noqa: BLE001
        return default


def set_value(key: str, value) -> None:
    try:
        _settings().setValue(key, value)
    except Exception:  # noqa: BLE001
        pass
