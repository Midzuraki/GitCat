"""Где разместить котика на панели задач (без Qt, чтобы это можно было проверять тестами)."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_OFFSET_RIGHT = 240   # расстояние от правого края экрана до центра котика, px (над областью часов)


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    @property
    def right_edge(self) -> int:
        return self.x + self.w

    @property
    def bottom_edge(self) -> int:
        return self.y + self.h


def pet_position(screen: Rect, work: Rect, size: tuple, offset_right: int) -> tuple:
    """Левый верхний угол окна котика.

    Низ окна совпадает с низом рабочей области, то есть с верхней кромкой панели задач
    (если панель внизу). Панель сверху, сбоку или скрыта: котик лежит у нижнего края экрана."""
    w, h = size
    y = max(screen.y, work.bottom_edge - h)
    center = screen.right_edge - offset_right
    x = min(max(center - w // 2, screen.x), screen.right_edge - w)
    return x, y


def offset_from_x(screen: Rect, x: int, width: int) -> int:
    """Обратное преобразование: по положению окна получить offset_right (для запоминания)."""
    return screen.right_edge - (x + width // 2)
