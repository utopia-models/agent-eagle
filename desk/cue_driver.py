#!/usr/bin/env python3
"""cue_driver: run a VSL cue's laptop action by hand, or dry-run the table (knowledge#15113).

Speech-follow is removed (Tyler 2026-11-22: "I will talk and I will press Down"): nothing here listens to the ears or fires a
cue from what he says. The helpers (table parse, act grammar, laptop state reads) stay for vsl_ready.

  cue_driver.py --dry-run                       print what would fire, no clicks, no frames
  cue_driver.py --manual C4                     run one cue by hand (same logging)

act grammar (column `act`, ';' separated): click tab1 | click tab2 | click cc-beat N | click fleet-beat N
  cc-beat    = tab 1, architecture.utopiamodels.ai/command-center, buttons at x 1565,1608,...,1824 y 149 (beats 0..6)
  fleet-beat = tab 2, architecture.utopiamodels.ai/, buttons x = 1348 + 43.2*N, y 149 (beats 0..11)
  tab        = key ctrl+1 / ctrl+2 (verified live); fallback click (200,25) / (480,25) then Escape.
Never touches OBS. Installs nothing resident.
"""
from __future__ import annotations

import argparse
import json
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAPTOP_DO = str(HERE / "bin" / "laptop_do")
SCRIPT = Path.home() / ".local/state/eagle-live-display/pending/sample-v1-horus-script.md"
LOG = Path.home() / ".local/state/vsl/cue-driver.log"
MIN_GAP = 1.5          # never two fires closer than this (s)
BEAT_Y = 149
CC_X = [1565, 1608, 1651, 1695, 1738, 1781, 1824]     # command-center beats 0..6 (read from a laptop frame)
FLEET_X0, FLEET_DX = 1348, 43.2                       # fleet beats 0..11: 0 at 1348, 11 at 1824 (read from a laptop frame)
TAB_XY = {1: (200, 25), 2: (480, 25)}
THRESH_NEXT, THRESH_AHEAD, THRESH_SHORT = 0.88, 0.90, 0.92


def now() -> float:
    return time.time()


# ---------------------------------------------------------------- the cue table
def words(s: str) -> list[str]:
    return [w for w in re.sub(r"[^a-z0-9' ]+", " ", s.lower().replace("-", " ")).split() if w]


def parse_table(path: Path) -> list[dict]:
    cues = []
    for ln in path.read_text().splitlines():
        if not ln.startswith("|"):
            continue
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) < 7 or not re.fullmatch(r"C\d+", c[0]):
            continue
        cues.append({"id": c[0], "on": c[1], "lead": c[2], "do": c[3], "act": c[6]})
    return cues


def parse_act(act: str) -> list[tuple[str, int]]:
    steps = []
    for part in [p.strip() for p in act.split(";") if p.strip()]:
        m = re.fullmatch(r"click (tab([12])|(cc|fleet)-beat (\d+))", part)
        if not m:
            raise ValueError(f"bad act {part!r}")
        steps.append(("tab", int(m.group(2))) if m.group(2) else (m.group(3) + "-beat", int(m.group(4))))
    return steps


# ---------------------------------------------------------------- matching
def ld(*args: str, timeout: float = 20) -> tuple[int, str]:
    p = subprocess.run([LAPTOP_DO, *args], capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).strip()


def read_url() -> str:
    """One laptop frame, the URL bar cropped and OCRed (no CDP on the laptop Chrome)."""
    rc, out = ld("shot")
    m = re.search(r"(/\S+\.jpg)", out)
    if rc or not m:
        return ""
    png = m.group(1)[:-4] + "-url.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", m.group(1), "-vf", "crop=900:40:190:60,scale=iw*2:ih*2", png],
                   capture_output=True)
    t = subprocess.run(["tesseract", png, "-", "--psm", "7"], capture_output=True, text=True).stdout.strip()
    return t


def read_state(url: str) -> tuple[int | None, int | None]:
    """(tab 1|2 or None, beat or None) from the OCRed URL."""
    tab = 1 if "client" in url.lower() or "command-center" in url.lower() else (2 if "architecture" in url.lower() else None)
    m = re.search(r"beat\s*=\s*([0-9OolI]{1,2})", url)
    beat = None
    if m:
        d = m.group(1).replace("O", "0").replace("o", "0").replace("l", "1").replace("I", "1")
        beat = int(d) if d.isdigit() else None
    return tab, beat


def do_step(kind: str, n: int, fallback: bool = False) -> None:
    if kind == "tab":
        if fallback:
            ld("click", *map(str, TAB_XY[n]))
            time.sleep(0.15)
            ld("key", "Escape")
        else:
            ld("key", f"ctrl+{n}")
    elif kind == "cc-beat":
        ld("click", str(CC_X[n]), str(BEAT_Y))
    else:
        ld("click", str(round(FLEET_X0 + FLEET_DX * n)), str(BEAT_Y))


def expected(steps) -> tuple[int | None, int | None]:
    tab = beat = None
    for k, n in steps:
        if k == "tab":
            tab = n
        elif k == "cc-beat":
            tab, beat = 1, n
        else:
            tab, beat = 2, n
    return tab, beat


# ---------------------------------------------------------------- the driver
class Driver:
    def __init__(self, cues, dry: bool, quiet: bool = False):
        self.cues, self.dry, self.idx = cues, dry, 0
        self.q: queue.Queue = queue.Queue()
        self.last_fire = 0.0
        self.busy = False
        self.worker = threading.Thread(target=self.run_worker, daemon=True)
        self.worker.start()

    def log(self, rec: dict) -> None:
        rec = {"ts": round(now(), 3), **rec}
        line = json.dumps(rec)
        print(line, flush=True)
        if not self.dry:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            with LOG.open("a") as f:
                f.write(line + "\n")

    def fire_now(self, cue, matched="manual", ratio=1.0, t_event=None, t_heard=None) -> None:
        self.q.put((cue, matched, ratio, t_event, t_heard or now()))

    def run_worker(self) -> None:
        while True:
            item = self.q.get()
            if item is None:
                return
            self.busy = True
            try:
                self.execute(*item)
            except Exception as e:      # never let one failed fire kill the driver
                self.log({"cue": item[0]["id"], "error": str(e)[:200], "verified": "no"})
            self.busy = False
            self.q.task_done()

    def execute(self, cue, matched, ratio, t_event, t_heard) -> None:
        wait = self.last_fire + MIN_GAP - now()
        if wait > 0:
            time.sleep(wait)
        steps = parse_act(cue["act"]) if cue["act"] else []
        rec = {"cue": cue["id"], "matched": matched, "ratio": round(ratio, 3), "act": cue["act"] or "(mark, no action)"}
        if t_event:
            rec["voice_lag_s"] = round(t_heard - t_event, 2)
        if self.dry or not steps:
            self.last_fire = now()
            self.log({**rec, "dry_run": self.dry, "verified": "n/a"})
            return
        t0 = now()
        for k, n in steps:
            do_step(k, n)
        t_fired = now()
        self.last_fire = t_fired
        want_tab, want_beat = expected(steps)
        ok, retried = self.verify(want_tab, want_beat), False
        if not ok[0]:
            retried = True
            for k, n in steps:
                do_step(k, n, fallback=True)
            ok = self.verify(want_tab, want_beat)
        t_ver = now()
        rec.update({
            "heard_to_click_s": round(t_fired - t_heard, 2), "click_s": round(t_fired - t0, 2),
            "heard_to_verified_s": round(t_ver - t_heard, 2),
            "verified": "yes" if ok[0] else "no", "saw": ok[1], "retried": retried,
        })
        self.log(rec)

    def verify(self, want_tab, want_beat) -> tuple[bool, str]:
        url = read_url()
        tab, beat = read_state(url)
        good = (want_tab is None or tab == want_tab) and (want_beat is None or beat == want_beat)
        return good, url

    def drain(self) -> None:
        self.q.join()


# ---------------------------------------------------------------- inputs
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--script", default=str(SCRIPT))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--manual")
    ap.add_argument("--no-start", action="store_true")
    a = ap.parse_args()
    cues = parse_table(Path(a.script))
    for c in cues:
        c["phrase"] = [] if c["on"].startswith("(") else words(c["on"])
        parse_act(c["act"]) if c["act"] else None      # a bad act fails now, not mid-take
    if not (a.dry_run or a.manual):
        print("cue_driver: no live mode; speech never fires a cue (the Down key is the only control). --manual Cn runs one by hand.", file=sys.stderr)
        return 2
    drv = Driver(cues, a.dry_run)
    if a.manual:
        hit = [c for c in cues if c["id"] == a.manual]
        if not hit:
            print(f"no cue {a.manual}; table has {[c['id'] for c in cues]}")
            return 2
        drv.fire_now(hit[0])
        drv.drain()
        return 0
    if cues and cues[0]["id"] == "C0" and not a.no_start:
        drv.fire_now(cues[0], matched="(take starts)")
        drv.idx = 1
    drv.log({"event": "armed", "cues": [c["id"] for c in cues], "dry_run": a.dry_run})
    drv.drain()
    return 0


if __name__ == "__main__":
    sys.exit(main())
