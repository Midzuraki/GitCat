"""Консольный запуск: check, serve, daemon, tray, hooks (python -m gitcat --help)."""

from __future__ import annotations

import argparse
import signal
import sys
import threading
import time
from pathlib import Path

from gitcat import __version__, installer
from gitcat.core.detector import detect
from gitcat.core.explain import explain, format_text
from gitcat.core.git import (GitError, GitNotFoundError, NotARepoError, fetch_remote, get_state,
                             remote_for)
from gitcat.core.registry import Registry, Selection
from gitcat.server import AgentServer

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
    check.add_argument("--fetch", action="store_true",
                       help="сначала обновить сведения о GitHub (git fetch), чтобы увидеть расхождения")
    check.add_argument(
        "--push-output", metavar="ТЕКСТ",
        help="вывод упавшего git push; «-» читает его из stdin "
             "(пример: git push 2>&1 | python -m gitcat check . --push-output -)")

    serve = sub.add_parser(
        "serve", help="запустить локального агента: он следит за папкой терминала (нужен хук)")
    serve.add_argument("--repo", metavar="ПУТЬ",
                       help="закрепить репозиторий вручную (как «выбрать репозиторий» в меню)")

    daemon = sub.add_parser(
        "daemon", help="тихий фоновый запуск локального агента без UI и вывода в консоль (для плагинов IDE)")
    daemon.add_argument("--repo", metavar="ПУТЬ",
                        help="закрепить репозиторий при старте")

    tray = sub.add_parser("tray", help="запустить котика в трее (нужен PySide6: pip install -e \".[gui]\")")
    tray.add_argument("--no-fetch", action="store_true",
                      help="не обращаться к GitHub в фоне (по умолчанию раз в 5 минут делается git fetch)")
    tray.add_argument("--no-pet", action="store_true",
                      help="не показывать котика на панели задач (останется только значок в трее)")

    hooks = sub.add_parser("hooks", help="подключить или отключить хук терминала")
    hooks.add_argument("action", choices=["install", "uninstall"])
    return parser


def cmd_check(path: str, push_output: str | None, fetch: bool = False) -> int:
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

    if fetch:
        remote = remote_for(state)
        if remote is None:
            print("Адрес GitHub (remote) не настроен, обновлять нечего.", file=sys.stderr)
        else:
            res = fetch_remote(state.root, remote)
            if not res.ok:
                print(f"Не удалось обновить сведения о GitHub: {res.stderr.strip()}", file=sys.stderr)
            state = get_state(path)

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


_LABELS = {"error": "[ОШИБКА]", "warning": "[ВНИМАНИЕ]", "info": "[i]"}


def _show_active(sel: Selection) -> None:
    try:
        state = get_state(sel.root)
    except GitError as exc:
        print(f"-> {sel.root}: не удалось прочитать состояние ({exc})")
        return
    print(f"-> Слежу за: {sel.root} (ветка: {state.branch or 'detached HEAD'}, источник: {sel.source})")
    for problem in detect(state):
        print(f"   {_LABELS[problem.severity]} {explain(problem).title}")


def cmd_serve(repo: str | None) -> int:
    registry = Registry()
    if repo and registry.update("manual", repo) is None:
        print(f"{repo} не находится внутри git-репозитория.", file=sys.stderr)
        return EXIT_FAILED

    server = AgentServer(registry)
    try:
        server.start()
    except OSError as exc:
        print(f"Не удалось запустить сервер: {exc}", file=sys.stderr)
        return EXIT_FAILED

    print(f"Агент запущен (127.0.0.1:{server.port}). Откройте НОВЫЙ терминал и перейдите "
          "в папку репозитория.\nCtrl+C: выход.\n")
    last = None
    try:
        while True:
            sel = registry.active()
            if sel and sel.root != last:
                last = sel.root
                _show_active(sel)
            time.sleep(0.3)
    except KeyboardInterrupt:
        print("\nОстановлено.")
    finally:
        server.stop()
    return EXIT_OK


def cmd_daemon(repo: str | None) -> int:
    """Тихий фоновый режим без UI и консольного вывода (для запуска из плагина IDE)."""
    registry = Registry()
    if repo:
        registry.update("ide_plugin", repo)

    server = AgentServer(registry)
    try:
        server.start()
    except OSError:
        return EXIT_FAILED

    stop_event = threading.Event()

    def _handle_stop(*_: object) -> None:
        stop_event.set()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _handle_stop)
        except (ValueError, OSError):
            pass

    try:
        while not stop_event.is_set():
            stop_event.wait(timeout=1.0)
    finally:
        server.stop()
    return EXIT_OK


def cmd_tray(no_fetch: bool = False, no_pet: bool = False) -> int:
    try:
        from gitcat.ui.app import run
    except ModuleNotFoundError as exc:
        if not (exc.name or "").startswith("PySide6"):
            raise
        print("Для интерфейса нужен PySide6. Установите: pip install -e \".[gui]\"", file=sys.stderr)
        return EXIT_FAILED
    return run(fetch=not no_fetch, pet=not no_pet)


def cmd_hooks(action: str) -> int:
    report = installer.install() if action == "install" else installer.uninstall()
    if not report.outcomes:
        print("Не найдено ни одной подходящей оболочки (bash, zsh, PowerShell).")
        return EXIT_FAILED
    done = "подключено" if action == "install" else "убрано"
    for out in report.outcomes:
        state = done if out.changed else ("уже было подключено" if action == "install" else "нечего убирать")
        print(f"[{out.target.label}] {state}: {out.target.profile}")
    for warning in report.warnings:
        print(f"\nВНИМАНИЕ: {warning}")
    if action == "install":
        print("\nОткройте новый терминал, чтобы хук заработал.")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    _force_utf8()
    args = _build_parser().parse_args(argv)
    if args.command == "check":
        return cmd_check(args.path, args.push_output, args.fetch)
    if args.command == "serve":
        return cmd_serve(args.repo)
    if args.command == "daemon":
        return cmd_daemon(args.repo)
    if args.command == "tray":
        return cmd_tray(args.no_fetch, args.no_pet)
    if args.command == "hooks":
        return cmd_hooks(args.action)
    return EXIT_FAILED
