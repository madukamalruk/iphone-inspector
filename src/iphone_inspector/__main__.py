"""Module entrypoint for `python -m iphone_inspector` and PyInstaller builds."""

from iphone_inspector.desktop.launcher import main

if __name__ == "__main__":
    raise SystemExit(main())
