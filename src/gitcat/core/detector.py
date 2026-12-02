"""Правила: состояние репозитория (+ текст ошибки git push) -> список проблем.

Каждое правило получает снимок состояния и (необязательно) вывод команды git.
Текст ошибки используется для первичного определения, а состояние репозитория
подтверждает причину: тексты git меняются между версиями, состояние надёжнее.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from gitcat.core.git import RepoState

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


@dataclass(frozen=True)
class Problem:
    id: str                      # совпадает с именем файла в knowledge/
    severity: str                # error | warning | info
    context: dict = field(default_factory=dict)  # значения для подстановки в объяснение


Rule = Callable[[RepoState, str], Optional[Problem]]
RULES: list[Rule] = []


def rule(fn: Rule) -> Rule:
    RULES.append(fn)
    return fn


def detect(state: RepoState, push_output: str = "") -> list[Problem]:
    """Возвращает найденные проблемы, сначала самые серьёзные."""
    found = [p for r in RULES if (p := r(state, push_output or ""))]
    return sorted(found, key=lambda p: SEVERITY_ORDER[p.severity])


# ---------- вспомогательное ----------

def _has(text: str, *needles: str) -> bool:
    low = text.lower()
    return any(n in low for n in needles)


def _remote(state: RepoState) -> str:
    if state.upstream and "/" in state.upstream:
        return state.upstream.split("/", 1)[0]
    if "origin" in state.remotes:
        return "origin"
    return state.remotes[0] if state.remotes else "origin"


def _branch(state: RepoState) -> str:
    return state.branch or "main"


def _bullets(paths: list[str], limit: int = 8) -> str:
    shown = [f"  - {p}" for p in paths[:limit]]
    if len(paths) > limit:
        shown.append(f"  ... и ещё {len(paths) - limit}")
    return "\n".join(shown)


# ---------- правила, зависящие от текста push ----------

@rule
def uncommitted_changes(state: RepoState, out: str) -> Problem | None:
    """«Everything up-to-date», хотя в папке есть файлы без коммита."""
    if not _has(out, "everything up-to-date") or not state.has_uncommitted:
        return None
    files = state.untracked + state.modified + [f for f in state.staged if f not in state.modified]
    return Problem("uncommitted_changes", "warning", {
        "files": _bullets(files),
        "branch": _branch(state),
    })


@rule
def non_fast_forward(state: RepoState, out: str) -> Problem | None:
    if _has(out, "rejected") and _has(out, "fetch first", "non-fast-forward"):
        return Problem("non_fast_forward", "error", {
            "branch": _branch(state),
            "remote": _remote(state),
        })
    return None


@rule
def no_upstream(state: RepoState, out: str) -> Problem | None:
    if _has(out, "has no upstream branch"):
        return Problem("no_upstream", "error", {
            "branch": _branch(state),
            "remote": _remote(state),
        })
    return None


@rule
def src_refspec(state: RepoState, out: str) -> Problem | None:
    """«src refspec X does not match any»: либо нет коммитов, либо такой ветки нет."""
    m = re.search(r"src refspec (\S+) does not match any", out, re.IGNORECASE)
    if not m:
        return None
    ctx = {"refspec": m.group(1), "branch": _branch(state), "remote": _remote(state)}
    if not state.has_commits:
        return Problem("no_commits", "error", ctx)
    return Problem("wrong_branch_name", "error", ctx)


@rule
def no_remote(state: RepoState, out: str) -> Problem | None:
    if _has(out, "does not appear to be a git repository", "no configured push destination"):
        return Problem("no_remote", "error", {
            "remotes": ", ".join(state.remotes) if state.remotes else "не настроено ни одного",
            "branch": _branch(state),
        })
    return None


@rule
def auth_failed(state: RepoState, out: str) -> Problem | None:
    if _has(out, "authentication failed", "permission denied (publickey)",
            "could not read username", "returned error: 403",
            "support for password authentication was removed", "invalid username or password"):
        return Problem("auth_failed", "error", {"remote": _remote(state)})
    return None


@rule
def repo_not_found(state: RepoState, out: str) -> Problem | None:
    if _has(out, "repository not found", "returned error: 404"):
        return Problem("repo_not_found", "error", {"remote": _remote(state)})
    return None


# ---------- правила по состоянию ----------

@rule
def no_identity(state: RepoState, out: str) -> Problem | None:
    from_text = _has(out, "please tell me who you are", "unable to auto-detect email address",
                     "empty ident name")
    missing = [name for name, val in (("user.name", state.user_name),
                                      ("user.email", state.user_email)) if not val]
    if not missing and not from_text:
        return None
    return Problem("no_identity", "error" if from_text else "warning", {
        "missing": ", ".join(missing) if missing else "user.name, user.email",
    })


@rule
def merge_conflict(state: RepoState, out: str) -> Problem | None:
    if state.conflicted:
        return Problem("merge_conflict", "error", {"files": _bullets(state.conflicted)})
    return None


@rule
def detached_head(state: RepoState, out: str) -> Problem | None:
    if state.detached:
        return Problem("detached_head", "warning", {"commit": (state.head_oid or "")[:7]})
    return None
