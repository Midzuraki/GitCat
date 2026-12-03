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


if __name__ == "__main__":
    if len(sys.argv) == 1:
        _register_autostart()
        try:
            install()
        except Exception:
            pass
        sys.argv = ["gitcat", "tray"]
    main()
