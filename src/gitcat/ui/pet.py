"""Котик, который лежит прямо на панели задач (поверх её верхней кромки).

Прозрачное окно без рамки поверх всех окон. Клик открывает окно разбора, правая кнопка
открывает меню, перетаскивание двигает котика вдоль панели задач (положение запоминается).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import QWidget

from gitcat.ui import prefs
from gitcat.ui.assets import load_pet_pixmaps
from gitcat.ui.placement import DEFAULT_OFFSET_RIGHT, Rect, offset_from_x, pet_position
from gitcat.ui.viewmodel import POSE_FOR_LEVEL

ASSET_SCALE = 2          # файлы нарисованы для экрана 200%: на экране показываем вдвое меньше
CLICK_SLOP = 4           # сдвиг мыши меньше этого считается кликом, а не перетаскиванием


def _rect(r) -> Rect:
    return Rect(r.x(), r.y(), r.width(), r.height())


class PetWidget(QWidget):
    def __init__(self, controller):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        self._controller = controller
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        self._pixmaps = load_pet_pixmaps()
        self.pose = "sleep"
        self._dim = True                     # «жду репозиторий»: полупрозрачный
        self._offset_right = prefs.get_int("pet/offset_right", DEFAULT_OFFSET_RIGHT)
        self._press_global = None
        self._press_x = 0
        self._moved = False

        self._apply_pose()
        screen = QGuiApplication.primaryScreen()
        if screen is not None:               # панель задач переехала, сменилось разрешение и т.п.
            screen.availableGeometryChanged.connect(self.reposition)
            screen.geometryChanged.connect(self.reposition)

    # ----- состояние -----

    def set_level(self, level: str) -> None:
        self._dim = level == "idle"
        pose = POSE_FOR_LEVEL[level]
        if pose != self.pose:
            self.pose = pose
            self._apply_pose()
        self.update()

    def _apply_pose(self) -> None:
        pm = self._pixmaps[self.pose]
        self.setFixedSize(max(1, round(pm.width() / ASSET_SCALE)), max(1, round(pm.height() / ASSET_SCALE)))
        self.reposition()

    # ----- положение -----

    def reposition(self, *_args) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        x, y = pet_position(_rect(screen.geometry()), _rect(screen.availableGeometry()),
                            (self.width(), self.height()), self._offset_right)
        self.move(x, y)

    def _drag_to(self, x: int) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        full = _rect(screen.geometry())
        x = min(max(x, full.x), full.right_edge - self.width())
        self._offset_right = offset_from_x(full, x, self.width())
        self.reposition()

    # ----- рисование и мышь -----

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(0.5 if self._dim else 1.0)
        painter.drawPixmap(self.rect(), self._pixmaps[self.pose])

    def mousePressEvent(self, event) -> None:  # noqa: N802
        point = event.globalPosition().toPoint()
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global, self._press_x, self._moved = point, self.x(), False
        elif event.button() == Qt.MouseButton.RightButton:
            self._controller.popup_menu(point)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._press_global is None:
            return
        dx = event.globalPosition().toPoint().x() - self._press_global.x()
        if abs(dx) > CLICK_SLOP:
            self._moved = True
        if self._moved:
            self._drag_to(self._press_x + dx)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self._press_global is None:
            return
        self._press_global = None
        if self._moved:
            prefs.set_value("pet/offset_right", self._offset_right)
        else:
            self._controller.toggle_window()
