"""Entry point for the self-contained Windows distribution."""

import os
import traceback
from pathlib import Path


def data_root():
    return Path(os.environ["LOCALAPPDATA"]) / "BTD6DataTools" / "Snapshots"


def main():
    root = data_root()
    try:
        root.mkdir(parents=True, exist_ok=True)
        from .desktop import main as desktop

        return desktop(root, initial_build=True)
    except Exception:
        import ctypes

        details = traceback.format_exc()
        try:
            (root / "launch-error.log").write_text(details, encoding="utf-8")
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, details[-1800:], "BTD6 Field Guide could not start", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
