import multiprocessing
import subprocess
import sys
import winreg
from gitcat.cli import main
from gitcat.installer import install


def _register_autostart() -> None:
    if not getattr(sys, "frozen", False):
        return
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(key, "GitCat", 0, winreg.REG_SZ, f'"{sys.executable}" tray')
    except OSError:
        pass


def _suppress_console_windows() -> None:
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return

    _orig_popen = subprocess.Popen

    class _SilentPopen(_orig_popen):
        def __init__(self, *args, **kwargs):
            kwargs.setdefault("creationflags", 0)
            kwargs["creationflags"] |= subprocess.CREATE_NO_WINDOW
            super().__init__(*args, **kwargs)

    subprocess.Popen = _SilentPopen


if __name__ == "__main__":
    multiprocessing.freeze_support()
    _suppress_console_windows()

    if len(sys.argv) <= 1:
        _register_autostart()
        try:
            install()
        except Exception:
            pass
        sys.argv = [sys.argv[0], "tray"]

    main()
