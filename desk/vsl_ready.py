#!/usr/bin/env python3
"""vsl_ready [--script FILE] [--pending FILE] [--frame-skip] — ONE command that shoots the laptop and must pass before a take
(knowledge#16394 b). Exit 1 and one `FAIL <item>: why` line per failing item; exit 0 and `vsl_ready: PASS` when all pass.
(Not Eagle Live's approval gate: that is net/work/_tools/vsl/vsl_ready.py. This one reads the LAPTOP.)

Items: chrome (windowed, visible, not minimized) · tabs (the expected URLs are what tab 1 / tab 2 show) · beat0 (tab 1, beat 0) ·
obs (windowed, not in front) · eagle_live (first line of the loaded script equals the first line of the pending file) ·
mic (OBS mic is the DJI and a sample is inside LEVEL_MIN..LEVEL_MAX dB) · cue (cue_driver --dry-run exits 0).
`judge(state)` is pure; None for any reading = FAIL "unreadable" (a missing read is never a pass).
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
LEVEL_MIN, LEVEL_MAX = -40.0, -1.0


def first_line(t: str) -> str:
    for ln in t.splitlines():
        s = ln.strip().lstrip("#").strip()
        if s:
            return " ".join(s.split()).lower()
    return ""


def judge(s: dict) -> list[str]:
    """s keys: chrome=(visible, maximized) | None, tab1_url, tab2_url, beat, obs=(visible, front, maximized) | None, eagle_live_first, pending_first,
    mic, level_db, cue_rc. Returns 'item: why' lines."""
    bad = []
    c = s.get("chrome")
    if c is None:
        bad.append("chrome: no Chrome window found")
    elif not c[0]:
        bad.append("chrome: minimized or off screen")
    elif c[1]:
        bad.append("chrome: maximized, must be windowed")
    for k, want in (("tab1_url", "client"), ("tab2_url", "architecture")):
        u = s.get(k)
        if u is None:
            bad.append(f"tabs: {k} unreadable")
        elif want not in u.lower():
            bad.append(f"tabs: {k} is {u!r}, expected it to contain {want!r}")
    if s.get("beat") is None:
        bad.append("beat0: beat unreadable")
    elif s["beat"] != 0:
        bad.append(f"beat0: tab 1 is on beat {s['beat']}, not 0")
    o = s.get("obs")
    if o is None:
        bad.append("obs: not running")
    else:
        if o[2]:
            bad.append("obs: maximized, must be windowed")
        if o[1]:
            bad.append("obs: in front, must be behind Chrome")
    v, p = s.get("eagle_live_first"), s.get("pending_first")
    if v is None or p is None:
        bad.append("eagle_live: loaded script or pending file unreadable")
    elif v != p:
        bad.append(f"eagle_live: shows {v[:50]!r}, pending file starts {p[:50]!r}")
    mic = s.get("mic")
    if mic is None or "dji" not in mic.lower():
        bad.append(f"mic: input is {mic!r}, expected DJI")
    lv = s.get("level_db")
    if lv is None:
        bad.append("mic: level unreadable")
    elif not LEVEL_MIN <= lv <= LEVEL_MAX:
        bad.append(f"mic: level {lv} dB outside {LEVEL_MIN:.0f}..{LEVEL_MAX:.0f}")
    if s.get("cue_rc") != 0:
        bad.append(f"cue: cue_driver --dry-run exited {s.get('cue_rc')}")
    return bad


def gather(script: Path, pending: Path) -> dict:
    import cue_driver
    import horus_tools as ht
    s: dict = {}
    rc, chk = ht.fast("check")
    sw, sh = ht.screen(chk)
    rows = ht.window_rows()
    def find(pat):
        for i, f in enumerate(rows):
            if re.search(pat, f[6], re.I) or re.search(pat, f[5], re.I):
                return i, f
        return None, None
    i, f = find(r"chrome")
    s["chrome"] = None if f is None else (f[1] != "-32000", int(f[3]) >= sw and int(f[4]) >= sh - 80)
    j, g = find(r"obs")
    s["obs"] = None if g is None else (g[1] != "-32000", (i is None or j < i), int(g[3]) >= sw and int(g[4]) >= sh - 80)
    url = cue_driver.read_url()
    tab, beat = cue_driver.read_state(url)
    s["tab1_url"], s["beat"] = (url if tab == 1 else None), beat
    cue_driver.ld("key", "ctrl+2")
    u2 = cue_driver.read_url()
    s["tab2_url"] = u2 or None
    cue_driver.ld("key", "ctrl+1")
    rc, out = ht.run([str(HERE / "bin/obs_mic")])
    m = re.search(r"(?:using|in use|now)[:\s]+(.+)", out, re.I)
    s["mic"] = m.group(1).strip() if rc == 0 and m else None
    lv = re.search(r"(-?\d+(?:\.\d+)?)\s*dB", ht.audio_last() or "")
    s["level_db"] = float(lv.group(1)) if lv else None
    s["eagle_live_first"] = first_line(script.read_text()) if script.is_file() else None
    s["pending_first"] = first_line(pending.read_text()) if pending.is_file() else None
    s["cue_rc"] = subprocess.run([sys.executable, str(HERE / "cue_driver.py"), "--dry-run"], capture_output=True, timeout=60).returncode
    return s


def main(argv: list[str]) -> int:
    def opt(k, d):
        return Path(argv[argv.index(k) + 1]).expanduser() if k in argv and argv.index(k) + 1 < len(argv) else d
    st = Path.home() / ".local/state/eagle-live-display"
    bad = judge(gather(opt("--script", st / "tyler-script.md"), opt("--pending", st / "pending/sample-v1-tyler-script.md")))
    for b in bad:
        print("FAIL " + b)
    print("vsl_ready: " + ("PASS" if not bad else f"{len(bad)} FAIL"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
