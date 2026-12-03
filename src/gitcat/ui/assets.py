"""Загрузка картинок котика (общая для значка в трее, котика на панели и окна)."""

from __future__ import annotations

from importlib import resources

from PySide6.QtGui import QPixmap

POSES = ("sleep", "alert", "meow")


def load_pet_pixmaps() -> dict:
    assets = resources.files("gitcat") / "assets"
    return {name: QPixmap(str(assets / f"pet_{name}.png")) for name in POSES}
