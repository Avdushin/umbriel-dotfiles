#!/usr/bin/env python3
"""Select a screen region or click a visible Umbriel window; copy PNG only."""

import json
import subprocess
import sys


def query(name):
    return json.loads(subprocess.check_output(["umbriel", name, "--json"]))


def pair(value, keys):
    if isinstance(value, dict):
        return tuple(value.get(key) for key in keys)
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return tuple(value)
    return (None, None)


def size(value):
    if isinstance(value, dict):
        return value.get("w", value.get("width")), value.get("h", value.get("height"))
    return pair(value, ("width", "height"))


def integers(*values):
    return all(type(value) is int for value in values)


def rectangles(windows, outputs):
    bounds = {}
    for output in outputs:
        if output.get("enabled") is False or output.get("powered") is False:
            continue
        x, y = pair(output.get("position"), ("x", "y"))
        w, h = size(output.get("logical_size"))
        if integers(x, y, w, h) and w > 0 and h > 0:
            bounds[output["name"]] = (x, y, x + w, y + h)

    result = []
    for window in windows:
        if not window.get("visible") or window.get("minimized") or window.get("tab_hidden"):
            continue
        x, y = window.get("x"), window.get("y")
        w, h = size(window)
        if not integers(x, y, w, h) or w <= 0 or h <= 0:
            continue
        monitor = bounds.get(window.get("output"))
        if monitor is None:
            continue
        # A scrolling column can extend outside its output. Never offer its
        # offscreen part as a clickable rectangle on the neighboring monitor.
        left, top = max(x, monitor[0]), max(y, monitor[1])
        right, bottom = min(x + w, monitor[2]), min(y + h, monitor[3])
        if right > left and bottom > top:
            result.append(f"{left},{top} {right - left}x{bottom - top}")
    return "\n".join(dict.fromkeys(result)) + ("\n" if result else "")


def main():
    windows, outputs = query("windows"), query("outputs")
    candidates = rectangles(windows, outputs)
    if not candidates and any(w.get("visible") for w in windows):
        print("No usable Umbriel window rectangles; drag selection is still available.", file=sys.stderr)
    # Without -r, slurp accepts both quick rectangle clicks and free dragging.
    selection = subprocess.run(["slurp", "-d"], input=candidates, text=True, stdout=subprocess.PIPE)
    geometry = selection.stdout.strip()
    if selection.returncode or not geometry:
        return 0
    # Capture in memory. Do not overwrite the clipboard on a failed capture.
    png = subprocess.check_output(["grim", "-g", geometry, "-"])
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("grim did not produce a PNG")
    subprocess.run(["wl-copy", "--type", "image/png"], input=png, check=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Screenshot: {error}", file=sys.stderr)
        sys.exit(1)
