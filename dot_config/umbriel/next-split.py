#!/usr/bin/env python3
"""One-shot, best-effort vertical insertion for Umbriel scrolling workspaces.

No resident daemon. `vertical` arms for at most 45 seconds; `horizontal`
cancels. Only an ordinary new focused tile immediately right of the original
column is eligible. Never focuses a different window or switches workspaces.
"""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import time
import uuid
from contextlib import contextmanager

TIMEOUT = 45.0


def socket_path():
    return os.environ.get("UMBRIEL_SOCKET") or str(
        Path(os.environ["XDG_RUNTIME_DIR"])
        / f'umbriel-{os.environ["WAYLAND_DISPLAY"]}.sock'
    )


def state_path():
    suffix = hashlib.sha256(socket_path().encode()).hexdigest()[:16]
    return Path(os.environ["XDG_RUNTIME_DIR"]) / f"umbriel-next-split-{suffix}.state"


@contextmanager
def state():
    # The per-user runtime directory is private. Keep the inode for flock.
    fd = os.open(state_path(), os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield file


def set_token(file, token):
    file.seek(0)
    file.truncate()
    file.write(token)
    file.flush()


def current_token(file):
    file.seek(0)
    return file.read()


def connect(timeout=2.0):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect(socket_path())
    except BaseException:
        sock.close()
        raise
    return sock


def send(sock, request):
    sock.sendall((json.dumps(request) + "\n").encode())


def query(cmd, **fields):
    with connect() as sock:
        send(sock, {"cmd": cmd, **fields})
        with sock.makefile("rb") as reader:
            reply = json.loads(reader.readline())
    if "ok" not in reply:
        raise RuntimeError(reply.get("err", "invalid IPC response"))
    return reply["ok"]


def action(name):
    query("action", action=name)


def eligible(window):
    return (
        isinstance(window, dict)
        and isinstance(window.get("id"), str)
        and isinstance(window.get("column"), int)
        and window["column"] >= 0
        and isinstance(window.get("row"), int)
        and window["row"] >= 0
        and all(not window.get(flag) for flag in (
            "floating", "pinned", "fullscreen", "minimized", "scratchpad",
            "parent", "tabbed", "tab_hidden", "maximized_to_edges",
        ))
    )


def same_workspace(a, b):
    return all(a.get(key) is not None and a.get(key) == b.get(key)
               for key in ("workspace", "output"))


def by_id(windows):
    return {window["id"]: window for window in windows
            if isinstance(window, dict) and isinstance(window.get("id"), str)}


def candidates(windows, baseline, anchor):
    return [window for window in windows
            if eligible(window) and window["id"] not in baseline
            and same_workspace(window, anchor)]


def positions(anchor_id, new_id):
    windows = by_id(query("windows"))
    anchor, new = windows.get(anchor_id), windows.get(new_id)
    if not eligible(anchor) or not eligible(new) or not same_workspace(anchor, new):
        return None
    focused = query("focused-window")
    if focused.get("id") != new_id:
        return None
    # Do not touch tab groups. Row swaps within a tabbed column have different semantics.
    if any(w.get("tabbed") for w in windows.values()
           if same_workspace(w, anchor) and w.get("column") in (anchor["column"], new["column"])):
        return None
    return anchor, new, windows


def insert_below(anchor_id, new_id):
    snapshot = positions(anchor_id, new_id)
    if snapshot is None:
        return False
    anchor, new, windows = snapshot
    if new["column"] != anchor["column"]:
        if new["column"] != anchor["column"] + 1:
            return False
        if sum(1 for w in windows.values()
               if same_workspace(w, new) and w.get("column") == new["column"]) != 1:
            return False
        action("window-consume-left")
    # A consume may place the new row at a column's end. Move only that row
    # until it is directly below the original window, rechecking after each step.
    for _ in range(len(windows) + 1):
        snapshot = positions(anchor_id, new_id)
        if snapshot is None:
            return False
        anchor, new, _ = snapshot
        if anchor["column"] != new["column"]:
            return False
        if new["row"] == anchor["row"] + 1:
            return True
        action("window-swap-up" if new["row"] > anchor["row"] else "window-swap-down")
    return False


def arm(token):
    deadline = time.monotonic() + TIMEOUT
    anchor = query("focused-window")
    if not eligible(anchor):
        print("Next split: select a normal scrolling tile first", file=sys.stderr)
        return
    baseline = set(by_id(query("windows")))
    if anchor["id"] not in baseline:
        return
    with connect() as sock:
        send(sock, {"cmd": "subscribe", "events": ["windows"]})
        with sock.makefile("rb") as reader:
            while (remaining := deadline - time.monotonic()) > 0:
                sock.settimeout(remaining)
                line = reader.readline()
                if not line:
                    return
                event = json.loads(line)
                if "err" in event:
                    raise RuntimeError(event["err"])
                if event.get("event") != "windows":
                    continue
                with state() as file:
                    if current_token(file) != token:
                        return
                    windows = event["data"]
                    if anchor["id"] not in by_id(windows):
                        return
                    new = candidates(windows, baseline, anchor)
                    if not new:
                        continue
                    # Stop after the first eligible arrival; never grab an unrelated
                    # background window or another workspace's window.
                    if len(new) != 1:
                        return
                    if insert_below(anchor["id"], new[0]["id"]):
                        print("Next split: inserted below", file=sys.stderr)
                    else:
                        print("Next split: placement changed; left new window unchanged or in its current column", file=sys.stderr)
                    return


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("vertical", "horizontal"):
        raise SystemExit("usage: next-split.py vertical|horizontal")
    token = uuid.uuid4().hex if sys.argv[1] == "vertical" else ""
    with state() as file:
        set_token(file, token)
    if not token:
        return
    try:
        arm(token)
    except TimeoutError:
        pass
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Next split: {error}", file=sys.stderr)
    finally:
        with state() as file:
            if current_token(file) == token:
                set_token(file, "")


if __name__ == "__main__":
    main()
