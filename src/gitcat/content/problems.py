"""Объяснение найденной проблемы как набор блоков для карточки."""

from __future__ import annotations

from gitcat.content.blocks import H, Step, text_blocks
from gitcat.core.explain import Explanation


def explanation_blocks(exp: Explanation) -> list:
    blocks = [H("Что случилось"), *text_blocks(exp.what), H("Почему так"), *text_blocks(exp.why)]
    if exp.fix:
        blocks.append(H("Как чинить"))
        blocks += [Step(i, s.cmd, s.does) for i, s in enumerate(exp.fix, 1)]
    blocks += [H("Как не повторять"), *text_blocks(exp.prevent)]
    return blocks
