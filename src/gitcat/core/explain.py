"""Объяснения: шаблоны из knowledge/*.yaml + подстановка данных репозитория."""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from importlib import resources
from string import Template

import yaml

from gitcat.core.detector import Problem

_SEVERITY_LABEL = {"error": "[ОШИБКА]", "warning": "[ВНИМАНИЕ]", "info": "[i]"}


@dataclass
class Step:
    cmd: str
    does: str


@dataclass
class Explanation:
    id: str
    title: str
    what: str      # что случилось
    why: str       # почему так
    fix: list      # list[Step]: как чинить
    prevent: str   # как не повторять


def _sub(text: str, ctx: dict) -> str:
    # safe_substitute: неизвестные $слова остаются как есть и ничего не ломают
    return Template(str(text)).safe_substitute(ctx).strip()


def load_template(problem_id: str) -> dict:
    path = resources.files("gitcat").joinpath("knowledge", f"{problem_id}.yaml")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def explain(problem: Problem) -> Explanation:
    try:
        raw = load_template(problem.id)
    except FileNotFoundError:
        raw = {
            "title": f"Проблема: {problem.id}",
            "what": "Агент заметил проблему, но объяснения для неё пока нет.",
            "why": "Это значит, что в базе знаний нет файла для этого случая.",
            "fix": [],
            "prevent": "Попробуйте выполнить `git status` и разобрать сообщение git.",
        }
    ctx = problem.context
    return Explanation(
        id=problem.id,
        title=_sub(raw["title"], ctx),
        what=_sub(raw["what"], ctx),
        why=_sub(raw["why"], ctx),
        fix=[Step(_sub(s["cmd"], ctx), _sub(s["does"], ctx)) for s in raw.get("fix", [])],
        prevent=_sub(raw["prevent"], ctx),
    )


def _wrap(text: str, indent: str = "  ", width: int = 78) -> str:
    """Переносит строки по ширине; пункты «- ...» и команды оставляет как есть."""
    out = []
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            out.append("")
        elif stripped.startswith(("-", "$", "git ")):
            out.append(indent + line.rstrip())
        else:
            out.append(textwrap.fill(stripped, width=width,
                                     initial_indent=indent, subsequent_indent=indent))
    return "\n".join(out)


def format_text(problem: Problem, exp: Explanation) -> str:
    parts = [f"{_SEVERITY_LABEL[problem.severity]} {exp.title}", ""]
    parts += ["Что случилось:", _wrap(exp.what), ""]
    parts += ["Почему так:", _wrap(exp.why), ""]
    if exp.fix:
        parts.append("Как чинить:")
        for i, step in enumerate(exp.fix, 1):
            parts.append(f"  {i}. {step.cmd}")
            parts.append(textwrap.fill(step.does, width=78, initial_indent="     -> ",
                                       subsequent_indent="        "))
        parts.append("")
    parts += ["Как не повторять:", _wrap(exp.prevent)]
    return "\n".join(parts)
