#!/usr/bin/env python3
"""One-shot click handler for Noctalia's Trash button."""

import argparse
import fcntl
import os
from pathlib import Path
import shutil
import subprocess
import time

DOUBLE_CLICK_SECONDS = 0.5


def register_click(state_path: Path, button: str, now: float) -> bool:
    """Return True only for a second left click within the time window."""
    fd = os.open(state_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+", encoding="ascii") as state:
        fcntl.flock(state, fcntl.LOCK_EX)
        try:
            previous = float(state.read().strip())
        except ValueError:
            previous = None
        double = (
            button == "left"
            and previous is not None
            and 0 <= now - previous <= DOUBLE_CLICK_SECONDS
        )
        state.seek(0)
        state.truncate()
        if button == "left" and not double:
            state.write(str(now))
        state.flush()
        return double


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("button", choices=("left", "right"))
    args = parser.parse_args()

    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if not runtime:
        parser.error("XDG_RUNTIME_DIR is not set; refusing to run")
    state_path = Path(runtime) / "noctalia-trash-click.state"
    double = register_click(state_path, args.button, time.monotonic())

    if args.button == "right":
        return subprocess.run(["luciole", "trash:///"], check=False).returncode
    if not double:
        return 0

    # Use the system Trash API. Never recursively delete a filesystem path.
    result = subprocess.run(["gio", "trash", "--empty"], check=False)
    if shutil.which("notify-send"):
        message = "Trash emptied" if result.returncode == 0 else "Could not empty Trash"
        subprocess.run(["notify-send", "Trash", message], check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
