"""Кирпичики интерфейса: из блоков содержимого собираются карточки и страницы."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from gitcat.content.blocks import Bullets, Cmd, H, Note, P, Step, is_command, matches

TOP = Qt.AlignmentFlag.AlignTop


def mono_font() -> QFont:
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(10)
    return font


def label(text: str, name: str = "body", wrap: bool = True) -> QLabel:
    """Обычный текст: без разметки (чтобы < и & из сообщений git не ломали вид), его можно выделять мышью."""
    lb = QLabel(text)
    lb.setObjectName(name)
    lb.setTextFormat(Qt.TextFormat.PlainText)
    lb.setWordWrap(wrap)
    lb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lb


def clear_layout(layout) -> None:
    while True:
        item = layout.takeAt(0)
        if item is None:
            break
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def _copy(button: QPushButton, text: str) -> None:
    QGuiApplication.clipboard().setText(text)
    button.setText("Скопировано")

    def restore() -> None:
        try:
            button.setText("Копировать")
        except RuntimeError:      # карточку к этому времени уже перестроили
            pass

    QTimer.singleShot(1200, restore)


def command_row(cmd: str, does: str = "") -> QWidget:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)

    code = QFrame()
    code.setObjectName("code")
    row = QHBoxLayout(code)
    row.setContentsMargins(10, 6, 6, 6)
    row.setSpacing(8)
    text = label(cmd, "codeText")
    text.setFont(mono_font())
    button = QPushButton("Копировать")
    button.setObjectName("ghost")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.clicked.connect(lambda: _copy(button, cmd))
    row.addWidget(text, 1)
    row.addWidget(button, 0, TOP)

    v.addWidget(code)
    if does:
        v.addWidget(label(does, "muted"))
    return box


def step_row(n: int, cmd: str, does: str) -> QWidget:
    wrap = QWidget()
    h = QHBoxLayout(wrap)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(10)
    num = QLabel(str(n))
    num.setObjectName("stepNum")
    num.setAlignment(Qt.AlignmentFlag.AlignCenter)
    if is_command(cmd):
        content = command_row(cmd, does)
    else:                                   # обычная инструкция словами: показываем текстом, не «командой»
        content = QWidget()
        v = QVBoxLayout(content)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        v.addWidget(label(cmd, "body"))
        if does:
            v.addWidget(label(does, "muted"))
    h.addWidget(num, 0, TOP)
    h.addWidget(content, 1)
    return wrap


def bullets_widget(items) -> QWidget:
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(4, 0, 0, 0)
    v.setSpacing(4)
    for item in items:
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        dot = QLabel("•")
        dot.setObjectName("bullet")
        row.addWidget(dot, 0, TOP)
        row.addWidget(label(item, "body"), 1)
        v.addLayout(row)
    return box


def note_widget(text: str) -> QWidget:
    frame = QFrame()
    frame.setObjectName("note")
    h = QHBoxLayout(frame)
    h.setContentsMargins(12, 8, 12, 8)
    h.addWidget(label(text, "body"))
    return frame


def add_blocks(layout, blocks) -> None:
    for b in blocks:
        if isinstance(b, H):
            layout.addWidget(label(b.text, "h2"))
        elif isinstance(b, P):
            layout.addWidget(label(b.text, "body"))
        elif isinstance(b, Bullets):
            layout.addWidget(bullets_widget(b.items))
        elif isinstance(b, Cmd):
            layout.addWidget(command_row(b.cmd, b.does))
        elif isinstance(b, Step):
            layout.addWidget(step_row(b.n, b.cmd, b.does))
        elif isinstance(b, Note):
            layout.addWidget(note_widget(b.text))


def scroll_area() -> tuple:
    """Прокручиваемая страница: (область, контейнер, его вертикальная раскладка)."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QWidget()
    body.setObjectName("scrollBody")
    layout = QVBoxLayout(body)
    layout.setContentsMargins(28, 22, 28, 28)
    layout.setSpacing(16)
    area.setWidget(body)
    return area, body, layout


class MasterDetail(QWidget):
    """Слева список записей, справа выбранная запись. Используется для «Команд» и «FAQ»."""

    def __init__(self, entries):
        super().__init__()
        self.setObjectName("page")
        self.entries = list(entries)
        self.current_id = ""

        self.list = QListWidget()
        self.list.setFixedWidth(310)
        for entry in self.entries:
            self.list.addItem(QListWidgetItem(entry.title))

        self.area, _body, self.body_layout = scroll_area()
        self.body_layout.setSpacing(12)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.list)
        root.addWidget(self.area, 1)

        self.list.currentRowChanged.connect(self._show)
        if self.entries:
            self.list.setCurrentRow(0)

    def _show(self, row: int) -> None:
        clear_layout(self.body_layout)
        if row < 0 or row >= len(self.entries):
            self.current_id = ""
            self.body_layout.addWidget(label("Ничего не найдено. Попробуйте другие слова.", "muted"))
            self.body_layout.addStretch(1)
            return
        entry = self.entries[row]
        self.current_id = entry.id
        self.body_layout.addWidget(label(entry.title, "h1"))
        self.body_layout.addWidget(label(entry.summary, "muted"))
        add_blocks(self.body_layout, entry.blocks)
        self.body_layout.addStretch(1)
        self.area.verticalScrollBar().setValue(0)

    def filter(self, query: str) -> int:
        """Скрывает записи, не подходящие под запрос. Возвращает, сколько осталось."""
        shown, first = 0, -1
        for i, entry in enumerate(self.entries):
            ok = matches(entry, query)
            self.list.item(i).setHidden(not ok)
            if ok:
                shown += 1
                if first < 0:
                    first = i
        row = self.list.currentRow()
        if first < 0:
            self.list.setCurrentRow(-1)
            self._show(-1)
        elif row < 0 or self.list.item(row).isHidden():
            self.list.setCurrentRow(first)
        return shown
