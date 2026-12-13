#!/usr/bin/env python3
"""vsl_loop — Eagle's VSL take loop (knowledge#16114). Watches OBS; on a take ending it loads the next package.

  vsl_loop watch [--interval S] [--once]   poll `vsl_rec status`; recording -> stopped fires the loader
  vsl_loop next                            print the next prepared package (head of Ra's vsl queue, minus the take just recorded)
  vsl_loop load                            load it now (refused while a take is recording)

Decided behaviour (Tyler card answers 2026-11-18):
  mid-take   NOTHING is put on screen: `load` and every screen step refuse while OBS records; an UNKNOWN OBS state counts as recording.
  take ends  detected from OBS itself (no stop phrase). Within one poll interval (default 3 s) the next package is loaded:
             the recorded slug is marked done in the queue, the next slug is written to ~/.local/state/vsl/next-package.json,
             its prompter URL is pushed to Eagle Live, and the laptop is left on the Eagle Eye start screen (laptop_do open eagle).
  start      Eagle Eye full screen, the next package one click away (the prompter URL in the Eagle Live line).
Steps are plain callables so the test runs them against fakes.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
# the VSL tree is still in knowledge (knowledge#19579)
KNOWLEDGE = Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib"))
SLOT = KNOWLEDGE / "net/work/_tools/vsl/vsl_slot.py"
STATE = Path(os.environ.get("VSL_NEXT_PACKAGE", Path.home() / ".local/state/vsl/next-package.json"))
INTERVAL = 3.0


def sh(cmd: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 1, f"timed out after {timeout} s"
    except FileNotFoundError as e:
        return 1, f"missing: {e.filename}"


def obs_state(out: str, rc: int = 0) -> tuple[str, str]:
    """('recording'|'stopped'|'unknown', take name). Unknown is treated as recording by every caller."""
    low = out.lower()
    if "unknown" in low or (rc and "not recording" not in low):
        return "unknown", ""
    if re.search(r"\bnot recording\b|\bidle\b|\bstopped\b", low):
        return "stopped", ""
    m = re.search(r"recording[^\n]*?(\S+\.(?:mkv|mp4)|take\S*)", out, re.I)
    if "recording" in low:
        return "recording", m.group(1) if m else ""
    return "unknown", ""


def read_state(run=sh) -> tuple[str, str]:
    rc, out = run([str(BIN / "vsl_rec"), "status"], 40)
    return obs_state(out, rc)


def slug_of(take: str) -> str:
    return re.sub(r"^vsl-|\.(mkv|mp4)$|-\d{8}.*$", "", take or "")


def next_package(queue: list[dict], recorded: str = "") -> dict | None:
    for r in queue:
        s = r.get("slug", "")
        if s and s != recorded and not r.get("done"):
            return r
    return None


def load(run=sh, queue_fn=None, recorded: str = "", state_path: Path | None = None) -> tuple[int, str]:
    """Load the next package. Refuses while a take is (or may be) recording: nothing appears mid-take."""
    st, _ = read_state(run)
    if st != "stopped":
        return 1, f"held: OBS {st}, nothing shown mid-take"
    if recorded:
        run([sys.executable, str(SLOT), "done", recorded], 40)
    if queue_fn is None:
        rc, out = run([sys.executable, str(SLOT), "queue"], 40)
        rows = []
        for line in out.splitlines():
            m = re.search(r"\bvsl-([A-Za-z0-9_-]+)", line) or re.match(r"\s*([A-Za-z0-9_-]+)", line)
            if rc == 0 and m:
                rows.append({"slug": m.group(1)})
        queue = rows
    else:
        queue = queue_fn()
    nxt = next_package(queue, recorded)
    path = state_path or STATE
    if not nxt:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"slug": None, "at": time.time()}))
        run([str(BIN / "laptop_do"), "open", "eagle"], 60)
        return 0, "no next package queued; Eagle Eye start screen"
    url = f"/prompter?file=vsl-{nxt['slug']}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"slug": nxt["slug"], "prompter": url, "at": time.time()}))
    run([str(BIN / "eagle_live_push"), f"NEXT VSL: {nxt['slug']} {url}"], 30)
    rc, out = run([str(BIN / "laptop_do"), "open", "eagle"], 60)
    return (0 if rc == 0 else 1), f"loaded {nxt['slug']}; Eagle Eye start screen" + ("" if rc == 0 else f" (open failed: {out[-80:]})")


def watch(run=sh, sleep=time.sleep, interval: float = INTERVAL, once: bool = False, max_polls: int | None = None, **kw) -> int:
    prev, take, n = "unknown", "", 0
    while True:
        st, name = read_state(run)
        if st == "recording":
            take = name or take or "?"
        elif st == "stopped" and prev == "recording":
            rc, line = load(run, recorded=slug_of(take) if take != "?" else "", **kw)
            print(line, flush=True)
            take = ""
            if once:
                return rc
        if st != "unknown":
            prev = st
        n += 1
        if max_polls is not None and n >= max_polls:
            return 0
        sleep(interval)


def main(argv: list[str]) -> int:
    if argv[:1] == ["watch"]:
        iv = float(argv[argv.index("--interval") + 1]) if "--interval" in argv else INTERVAL
        return watch(interval=iv, once="--once" in argv)
    if argv[:1] == ["load"]:
        rc, line = load()
        print(line)
        return rc
    if argv[:1] == ["next"]:
        print(STATE.read_text() if STATE.exists() else "none")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
