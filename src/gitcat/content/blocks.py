"""Маленькая модель «документа»: из неё окно собирает карточки, а тесты проверяют содержимое."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class H:            # подзаголовок
    text: str


@dataclass(frozen=True)
class P:            # абзац
    text: str


@dataclass(frozen=True)
class Bullets:      # маркированный список
    items: tuple


@dataclass(frozen=True)
class Cmd:          # команда с пояснением (окно покажет кнопку «Копировать»)
    cmd: str
    does: str = ""


@dataclass(frozen=True)
class Step:         # пронумерованный шаг починки (команда или обычная инструкция)
    n: int
    cmd: str
    does: str = ""


@dataclass(frozen=True)
class Note:         # заметка «важно»
    text: str


@dataclass(frozen=True)
class Entry:        # запись справочника или FAQ
    id: str
    title: str
    summary: str
    blocks: tuple
    keywords: str = ""


_COMMAND_RE = re.compile(r"^(git|gitcat|ssh|ssh-keygen)(\s|$)")


def is_command(text: str) -> bool:
    """Команда (её можно скопировать в терминал) или обычная инструкция словами."""
    return bool(_COMMAND_RE.match(text.strip()))


def text_blocks(text: str) -> list:
    """Строки -> абзацы, строки «- ...» -> список."""
    out, items = [], []
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("- "):
            items.append(stripped[2:])
            continue
        if items:
            out.append(Bullets(tuple(items)))
            items = []
        if stripped:
            out.append(P(stripped))
    if items:
        out.append(Bullets(tuple(items)))
    return out


def block_text(block) -> str:
    if isinstance(block, Bullets):
        return " ".join(block.items)
    if isinstance(block, (Cmd, Step)):
        return f"{block.cmd} {block.does}"
    return block.text


def entry_text(entry: Entry) -> str:
    parts = [entry.title, entry.summary, entry.keywords] + [block_text(b) for b in entry.blocks]
    return " ".join(parts).lower()


def matches(entry: Entry, query: str) -> bool:
    """Все слова запроса должны встретиться в записи (регистр не важен). Пустой запрос подходит всем."""
    text = entry_text(entry)
    return all(word in text for word in query.lower().split())
