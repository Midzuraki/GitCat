"""Консольный запуск: python -m gitcat check [путь] [--push-output ТЕКСТ|-]."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from gitcat import __version__
from gitcat.core.detector import detect
from gitcat.core.explain import explain, format_text
from gitcat.core.git import GitError, GitNotFoundError, NotARepoError, get_state

EXIT_OK, EXIT_PROBLEMS, EXIT_FAILED = 0, 1, 2


def _force_utf8() -> None:
    """На Windows консоль может быть не в UTF-8: без этого русский текст ломается."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gitcat", description="Котик-помощник по git: объясняет типовые ошибки.")
    parser.add_argument("--version", action="version", version=f"gitcat {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="проверить репозиторий и объяснить найденные проблемы")
    check.add_argument("path", nargs="?", default=".", help="папка внутри репозитория (по умолчанию текущая)")
    check.add_argument(
        "--push-output", metavar="ТЕКСТ",
        help="вывод упавшего git push; «-» читает его из stdin "
             "(пример: git push 2>&1 | python -m gitcat check . --push-output -)")
    return parser


def cmd_check(path: str, push_output: str | None) -> int:
    if push_output == "-":
        push_output = sys.stdin.read()

    try:
        state = get_state(path)
    except GitNotFoundError as exc:
        print(exc, file=sys.stderr)
        return EXIT_FAILED
    except NotARepoError:
        print(f"Папка {Path(path).resolve()} не находится внутри git-репозитория.\n"
              "Если проект ещё не под git, выполните в его папке: git init", file=sys.stderr)
        return EXIT_FAILED
    except GitError as exc:
        print(f"Не удалось запустить git: {exc}", file=sys.stderr)
        return EXIT_FAILED

    problems = detect(state, push_output or "")
    where = f"{state.root} (ветка: {state.branch or 'detached HEAD'})"

    if not problems:
        print(f"Всё в порядке, проблем не найдено.\nСлежу за: {where}")
        return EXIT_OK

    print(f"Репозиторий: {where}\nНайдено проблем: {len(problems)}\n")
    for i, problem in enumerate(problems):
        if i:
            print("\n" + "-" * 78 + "\n")
        print(format_text(problem, explain(problem)))
    return EXIT_PROBLEMS


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = _build_parser().parse_args(argv)
    if args.command == "check":
        return cmd_check(args.path, args.push_output)
    return EXIT_FAILED
