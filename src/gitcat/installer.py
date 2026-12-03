"""Подключение хуков к оболочкам студента: bash, zsh, PowerShell.

Установщик добавляет в профиль оболочки один помеченный блок (его можно удалить командой
`gitcat hooks uninstall` или вручную: всё между маркерами) и перед первым изменением
сохраняет копию профиля рядом с ним.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from gitcat.paths import hooks_dir

START = "# >>> gitcat >>>"
END = "# <<< gitcat <<<"
HOOK_FILES = {"sh": "gitcat.sh", "ps": "gitcat.ps1"}
_BLOCK_RE = re.compile(rf"\r?\n?{re.escape(START)}.*?{re.escape(END)}[ \t]*\r?\n?", re.DOTALL)


@dataclass(frozen=True)
class Target:
    kind: str       # "sh" (bash/zsh) или "ps" (PowerShell)
    profile: Path   # файл профиля оболочки
    label: str


@dataclass
class Outcome:
    target: Target
    changed: bool


@dataclass
class Report:
    outcomes: list = field(default_factory=list)   # list[Outcome]
    warnings: list = field(default_factory=list)   # list[str]


# ---------- работа с текстом профиля ----------

def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    # surrogateescape: байты, которые не UTF-8, возвращаются в файл без искажений
    return path.read_bytes().decode("utf-8", errors="surrogateescape")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8", errors="surrogateescape"))


def make_block(kind: str, hook_path: Path) -> str:
    if kind == "sh":
        quoted = shlex.quote(hook_path.as_posix())  # C:/... понимает и Git Bash
        body = f"[ -f {quoted} ] && . {quoted}"
    else:
        local = os.environ.get("LOCALAPPDATA", "")
        try:
            rel = hook_path.relative_to(local) if local else None
        except ValueError:
            rel = None
        if rel is not None:
            # путь без нелатинских символов: PowerShell 5.1 читает профиль без BOM как ANSI
            ref = f"Join-Path $env:LOCALAPPDATA '{str(rel).replace(chr(39), chr(39) * 2)}'"
        else:
            ref = "'" + str(hook_path).replace("'", "''") + "'"
        body = (f"$__gc = {ref}\n"
                "if (Test-Path -LiteralPath $__gc) { . $__gc }\n"
                "Remove-Variable __gc -ErrorAction SilentlyContinue")
    return f"{START}\n{body}\n{END}"


def set_block(text: str, block: str) -> str:
    """Вставляет блок в конец текста (или обновляет уже существующий)."""
    nl = "\r\n" if "\r\n" in text else "\n"
    text = remove_block(text)
    if text and not text.endswith(("\n", "\r")):
        text += nl
    if text:
        text += nl                      # пустая строка перед блоком
    return text + block.replace("\n", nl) + nl


def remove_block(text: str) -> str:
    return _BLOCK_RE.sub("", text)


def apply_block(profile: Path, kind: str, hook_path: Path) -> bool:
    """Добавляет блок в профиль. True, если файл изменился."""
    old = _read_text(profile)
    new = set_block(old, make_block(kind, hook_path))
    if kind == "ps" and not old:
        new = "\ufeff" + new            # новый профиль PowerShell пишем с BOM
    if new == old:
        return False
    backup = profile.with_name(profile.name + ".gitcat-backup")
    if old and not backup.exists():
        shutil.copy2(profile, backup)
    _write_text(profile, new)
    return True


def strip_block(profile: Path) -> bool:
    """Убирает блок из профиля. True, если файл изменился."""
    if not profile.exists():
        return False
    old = _read_text(profile)
    new = remove_block(old)
    if new == old:
        return False
    _write_text(profile, new)
    return True


# ---------- поиск оболочек ----------

def _powershell_profiles() -> tuple[list, list]:
    """Профили Windows PowerShell 5.1 и PowerShell 7 (если установлены) + предупреждения."""
    targets, warnings, seen = [], [], set()
    for exe, label in (("powershell", "PowerShell"), ("pwsh", "PowerShell 7")):
        if not shutil.which(exe):
            continue
        cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
               "$PROFILE.CurrentUserCurrentHost;Get-ExecutionPolicy")
        try:
            res = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", cmd],
                                 capture_output=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            continue
        lines = res.stdout.decode("utf-8", errors="replace").strip().splitlines()
        if len(lines) < 2 or lines[-2] in seen:
            continue
        profile, policy = lines[-2].strip(), lines[-1].strip()
        seen.add(profile)
        targets.append(Target("ps", Path(profile), label))
        if policy in ("Restricted", "AllSigned"):
            warnings.append(
                f"{label}: политика выполнения скриптов «{policy}», профиль не загрузится и хук не "
                "заработает. Разрешите один раз (запустите в PowerShell): "
                "Set-ExecutionPolicy -Scope CurrentUser RemoteSigned")
    return targets, warnings


def find_targets() -> tuple[list, list]:
    home = Path.home()
    targets: list[Target] = []
    for name, rc in (("bash", home / ".bashrc"), ("zsh", home / ".zshrc")):
        # на Windows bash.exe может быть переходником WSL: создаём профиль только если он уже есть
        if rc.exists() or (os.name != "nt" and shutil.which(name)):
            targets.append(Target("sh", rc, name))
    ps_targets, warnings = _powershell_profiles()
    return targets + ps_targets, warnings


# ---------- установка и удаление ----------

def copy_hooks() -> dict:
    """Копирует скрипты хуков в папку данных агента (оттуда их читают профили)."""
    dest = hooks_dir()
    dest.mkdir(parents=True, exist_ok=True)
    paths = {}
    for kind, name in HOOK_FILES.items():
        data = (resources.files("gitcat") / "hooks" / name).read_bytes()
        paths[kind] = dest / name
        paths[kind].write_bytes(data)
    return paths


def install(targets: list | None = None, warnings: list | None = None) -> Report:
    if targets is None:
        targets, warnings = find_targets()
    report = Report(warnings=list(warnings or []))
    hooks = copy_hooks()
    for target in targets:
        changed = apply_block(target.profile, target.kind, hooks[target.kind])
        report.outcomes.append(Outcome(target, changed))
    return report


def uninstall(targets: list | None = None) -> Report:
    if targets is None:
        targets, _ = find_targets()
    report = Report()
    for target in targets:
        report.outcomes.append(Outcome(target, strip_block(target.profile)))
    shutil.rmtree(hooks_dir(), ignore_errors=True)
    return report
