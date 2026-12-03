import sys
from gitcat.cli import main
from gitcat.installer import install

if __name__ == "__main__":
    if len(sys.argv) == 1:
        try:
            install()
        except Exception:
            pass
        sys.argv = ["gitcat", "tray"]
    main()
