#!/usr/bin/env python3
"""laptop_act — the one place a VSL cue driver's desk verbs become `laptop_do` verbs on the laptop Chrome window.

Order 10834 (knowledge#15113): the take's picture is the laptop Chrome window (profile operator@example.com), captured by
OBS, no longer Moonlight's view of Ra's desk. So the cue helpers (cue_driver --manual, sweep, vsl-follow keys) act on THAT window:
focus it first, then key/click/type/scroll through `laptop_do` (the listener on the laptop, the device lease, the take
lock). desk_do stays Ra's desk and is never called from a cue driver.

  translate(verb, args) -> [[laptop_do argv], ...]     pure; raises Unsupported for a verb the laptop has no way to do
  run(verb, args, dry=False, runner=None) -> (rc, text) focus the Chrome window (once per FOCUS_TTL), then each argv

Verb map:  key K -> key K · type T -> type T · click X Y -> click X Y · scroll N -> scroll N · move X Y -> move X Y
           open URL -> key ctrl+l, type URL, key enter (Chrome's address bar; the URL is typed, never pasted)
           click-text / tab: Unsupported (the laptop listener has no text-click; the cue sheet needs `click X Y`)
Coordinates are laptop SCREEN pixels (`laptop_do shot` is 1:1), not the desk's.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

CHROME_TITLE = "Google Chrome"
FOCUS_TTL = 20.0
HERE = Path(__file__).resolve().parent
_last_focus = [0.0]


class Unsupported(ValueError):
    pass


def translate(verb: str, args: list[str]) -> list[list[str]]:
    a = [str(x) for x in args]
    if verb in ("key", "type") and a:
        return [[verb, " ".join(a)]]
    if verb in ("click", "move") and len(a) == 2:
        return [[verb, *a]]
    if verb == "scroll" and len(a) == 1:
        return [["scroll", a[0]]]
    if verb == "open" and a:
        return [["key", "ctrl+l"], ["type", a[0]], ["key", "enter"]]
    if verb in ("click-text", "tab"):
        raise Unsupported(f"the laptop has no {verb}; write the cue as click X Y (laptop pixels) or key")
    raise Unsupported(f"no laptop verb for: {verb} {' '.join(a)}".strip())


def laptop_do_path() -> str:
    return shutil.which("laptop_do") or str(HERE / "bin" / "laptop_do")


def _default_runner(argv: list[str]) -> tuple[int, str]:
    p = subprocess.run([laptop_do_path(), *argv], capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stdout + p.stderr).strip()


def run(verb: str, args: list[str], dry: bool = False, runner=None) -> tuple[int, str]:
    try:
        steps = translate(verb, args)
    except Unsupported as e:
        return 2, f"UNSUPPORTED {e}"
    runner = runner or _default_runner
    seq = []
    if time.time() - _last_focus[0] > FOCUS_TTL:
        seq.append(["focus", CHROME_TITLE])
    seq += steps
    out = []
    for s in seq:
        if dry:
            out.append("laptop_do " + " ".join(s))
            continue
        rc, text = runner(s)
        if s[0] == "focus" and not rc:
            _last_focus[0] = time.time()
        if rc:
            return rc, f"laptop_do {' '.join(s)} failed: {text[:160]}"
        out.append(text)
    return 0, "; ".join(out)
