"""Чёрно-белая тема в духе GitHub: плоские карточки, тонкие рамки, никакого стекла.

Только нейтральные серые (R=G=B) и сплошные цвета: без полупрозрачности, градиентов и теней
(это проверяют тесты)."""

from __future__ import annotations

from dataclasses import dataclass
from string import Template


@dataclass(frozen=True)
class Theme:
    name: str
    bg: str            # фон страницы
    subtle: str        # фон карточек и блоков кода
    border: str        # тонкие рамки
    text: str
    muted: str         # второстепенный текст
    strong: str        # «чёрное на белом»: активные элементы, значки, подчёркивание
    on_strong: str     # текст на strong
    header_bg: str     # шапка всегда тёмная, как у GitHub
    header_text: str
    header_muted: str
    header_border: str


LIGHT = Theme("light", bg="#ffffff", subtle="#f5f5f5", border="#d0d0d0", text="#141414",
              muted="#5c5c5c", strong="#141414", on_strong="#ffffff",
              header_bg="#141414", header_text="#ffffff", header_muted="#9a9a9a", header_border="#3a3a3a")
DARK = Theme("dark", bg="#0d0d0d", subtle="#161616", border="#3a3a3a", text="#f2f2f2",
             muted="#9a9a9a", strong="#f2f2f2", on_strong="#0d0d0d",
             header_bg="#000000", header_text="#f2f2f2", header_muted="#9a9a9a", header_border="#3a3a3a")
THEMES = {"light": LIGHT, "dark": DARK}

_QSS = Template("""
#root { background: $bg; }
QWidget { color: $text; font-size: 13px; }
QLabel { background: transparent; }

#header { background: $header_bg; }
#header QLabel { color: $header_text; }
#header #brand { color: $header_text; font-size: 17px; font-weight: 600; }
#header #chip { color: $header_muted; font-size: 12px; }
#header QPushButton { background: transparent; color: $header_text; border: 1px solid $header_border;
                      border-radius: 6px; padding: 5px 12px; }
#header QPushButton:hover { background: $header_border; }
#header QPushButton::menu-indicator { width: 0px; }
#header QLineEdit { background: $header_bg; color: $header_text; border: 1px solid $header_border;
                    border-radius: 6px; padding: 5px 10px; selection-background-color: $header_text;
                    selection-color: $header_bg; }

#tabs { background: $bg; border-bottom: 1px solid $border; }
#tab { background: transparent; color: $muted; border: none; border-bottom: 2px solid transparent;
       border-radius: 0px; padding: 11px 6px 9px 6px; font-size: 14px; }
#tab:hover { color: $text; border-bottom: 2px solid $border; }
#tab:checked { color: $text; font-weight: 600; border-bottom: 2px solid $strong; }
#counter { background: $border; color: $text; border-radius: 9px; padding: 0px 7px;
           font-size: 11px; font-weight: 600; }

#page, #scrollBody { background: $bg; }
QScrollArea { background: $bg; border: none; }
QScrollBar:vertical { background: $bg; width: 12px; margin: 0px; }
QScrollBar::handle:vertical { background: $border; border-radius: 5px; min-height: 30px; margin: 2px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: $bg; }

#card { background: $bg; border: 1px solid $border; border-radius: 8px; }
#cardHead { background: $subtle; border: none; border-bottom: 1px solid $border;
            border-top-left-radius: 7px; border-top-right-radius: 7px; }
#banner { background: $subtle; border: 1px solid $border; border-radius: 8px; }
#cardBody { background: transparent; border: none; }

#h1 { font-size: 20px; font-weight: 600; }
#h2 { font-size: 14px; font-weight: 600; }
#body { font-size: 13px; }
#muted { color: $muted; }
#stepNum { background: $strong; color: $on_strong; border-radius: 10px; font-size: 11px;
           font-weight: 600; min-width: 20px; max-width: 20px; min-height: 20px; max-height: 20px; }

#badgeError { background: $strong; color: $on_strong; border-radius: 9px; padding: 1px 9px;
              font-size: 11px; font-weight: 600; }
#badgeWarn { background: $bg; color: $text; border: 1px solid $strong; border-radius: 9px;
             padding: 0px 8px; font-size: 11px; font-weight: 600; }
#badgeInfo { background: $border; color: $text; border-radius: 9px; padding: 1px 9px;
             font-size: 11px; font-weight: 600; }

#code { background: $subtle; border: 1px solid $border; border-radius: 6px; }
#codeText { background: transparent; border: none; }
#note { background: $subtle; border: none; border-left: 3px solid $strong; border-radius: 0px; }
#bullet { color: $muted; }

QPushButton { background: $subtle; color: $text; border: 1px solid $border; border-radius: 6px;
              padding: 5px 12px; font-weight: 500; }
QPushButton:hover { background: $border; }
QPushButton:pressed { background: $muted; color: $bg; }
#primary { background: $strong; color: $on_strong; border: 1px solid $strong; }
#primary:hover { background: $muted; border: 1px solid $muted; }
#ghost { background: transparent; color: $muted; border: 1px solid $border; border-radius: 6px;
         padding: 2px 9px; font-size: 12px; }
#ghost:hover { background: $border; color: $text; }
#link { background: transparent; color: $muted; border: none; padding: 0px; font-size: 12px; }
#link:hover { color: $text; text-decoration: underline; }

QLineEdit, QPlainTextEdit { background: $bg; color: $text; border: 1px solid $border;
                            border-radius: 6px; padding: 5px 8px;
                            selection-background-color: $strong; selection-color: $on_strong; }
QLineEdit:focus, QPlainTextEdit:focus { border: 1px solid $strong; }

QListWidget { background: $bg; border: none; border-right: 1px solid $border; outline: 0px; padding: 6px 0px; }
QListWidget::item { padding: 8px 12px; margin: 1px 8px; border-radius: 6px; color: $text; }
QListWidget::item:hover { background: $subtle; }
QListWidget::item:selected { background: $border; color: $text; }

QMenu { background: $bg; color: $text; border: 1px solid $border; padding: 4px; }
QMenu::item { padding: 6px 22px; border-radius: 4px; }
QMenu::item:selected { background: $border; color: $text; }
QMenu::separator { height: 1px; background: $border; margin: 4px 8px; }

#footer { background: $bg; border-top: 1px solid $border; }
#footer QLabel { color: $muted; font-size: 12px; }
""")


def build_qss(theme: Theme) -> str:
    return _QSS.substitute(vars(theme) | {"name": theme.name})
