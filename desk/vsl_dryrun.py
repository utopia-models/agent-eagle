#!/usr/bin/env python3
"""vsl_dryrun — the nightly end-to-end VSL dry run (knowledge#15113, part of PLAN #14969).

  vsl_dryrun.py [--secs 10] [--out DIR]

Runs the same path a real take uses, for ~10 s, and REPORTS; it never moves a window (Tyler 11-17 11:13 PM: start = OBS
StartRecord only, stop = StopRecord only, no script, no layout):
  1 check   `vsl check` (read-only): OBS reachable, picture, camera, DJI/laptop mic level, desk. BROKEN lines are the verdict.
  2 windows `fast.py windows` (read): the laptop Chrome window present and not minimized, OBS present.
  3 record  `vsl rec dryrun-<date>` (OBS StartRecord), wait --secs, `vsl stop --fast` (OBS StopRecord + copy).
  4 qa      `vsl_qa latest` on that take: length, 1080p, audio level, black-frame count.
A verdict file <out>/dryrun.json (+ dryrun.png: the desk, a frame of the take) is written every run. FAIL -> one loud board
alert (fleet-notify.sh --alert, upserted: one issue however many nights fail) and an Eagle Live line; PASS resolves it. Steps are
plain callables so the test runs them against fakes. 'Ready' is never said unless dryrun.json is PASS and under 26 h old
(`vsl_dryrun.py --fresh`, exit 0 only then).
"""
from __future__ import annotations

import os
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
KB = Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib"))
FAST = HERE.parent / "laptop/fast.py"
NOTIFY = KB / "_infra/scripts/fleet-notify.sh"
OUT = Path.home() / ".local/state/vsl/dryrun"
TITLE = "VSL nightly dry run failed"
MAX_AGE = 26 * 3600


def sh(cmd: list[str], timeout: int = 300) -> tuple[int, str]:
    if cmd and cmd[0] == "vsl" and (BIN / "vsl").exists():   # the laptop-Chrome picture (vsl_laptop.py, order 10834)
        cmd = [str(BIN / "vsl"), *cmd[1:]]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 1, f"timed out after {timeout} s: {' '.join(cmd[:3])}"
    except FileNotFoundError as e:
        return 1, f"missing: {e.filename}"


def judge_windows(out: str) -> list[str]:
    """Problems in `fast.py windows` output: the laptop Chrome window (the take's picture) absent or minimized. Report only."""
    chrome = [l for l in out.splitlines() if re.search(r"google chrome", l, re.I)]
    if not chrome:
        return ["laptop Chrome window not found (OBS would capture nothing)"]
    if all(re.search(r"minimi[sz]ed|\bmin\b", l, re.I) for l in chrome):
        return ["laptop Chrome window is minimized (OBS would capture black)"]
    return []


def judge_qa(out: str, rc: int) -> list[str]:
    v = re.search(r"verdict\s+(.*)", out)
    if rc == 0 and v and v.group(1).strip() == "PASS":
        return []
    return [f"take QA {v.group(1).strip() if v else out[-120:]}"]


def dryrun(run=sh, secs: int = 10, sleep=time.sleep) -> dict:
    problems: list[str] = []
    steps: dict[str, str] = {}
    rc, out = run(["vsl", "check"], 120)
    broken = [l.strip() for l in out.splitlines() if "BROKEN" in l]
    steps["check"] = "ok" if rc == 0 and not broken else "FAIL"
    problems += broken or ([f"vsl check exit {rc}: {out[-120:]}"] if rc else [])
    rc, out = run([sys.executable, str(FAST), "windows"], 60)
    w = judge_windows(out) if rc == 0 else [f"windows unreadable: {out[-100:]}"]
    steps["windows"] = "ok" if not w else "FAIL"
    problems += w
    name = "dryrun-" + datetime.now(timezone.utc).strftime("%Y%m%d")
    rc, out = run(["vsl", "rec", name], 120)
    steps["record"] = "ok" if rc == 0 else "FAIL"
    if rc:
        problems.append(f"vsl rec failed: {out[-120:]}")
    else:
        sleep(secs)
    rc2, out2 = run(["vsl", "stop", "--fast"], 600) if rc == 0 else (1, "not started")
    if rc == 0 and rc2:
        steps["record"] = "FAIL"
        problems.append(f"vsl stop failed: {out2[-120:]}")
    if rc == 0 and rc2 == 0:
        rc, qa = run([str(BIN / "vsl_qa"), "latest"], 1800)
        q = judge_qa(qa, rc)
        steps["qa"] = "ok" if not q else "FAIL"
        problems += q
    return {"at": int(time.time()), "verdict": "PASS" if not problems else "FAIL", "steps": steps, "problems": problems}


def publish(res: dict, out: Path, run=sh) -> None:
    out.mkdir(parents=True, exist_ok=True)
    rc, _ = run([sys.executable, str(FAST), "shot", str(out / "dryrun.png")], 60)
    res["screenshot"] = str(out / "dryrun.png") if rc == 0 else None
    (out / "dryrun.json").write_text(json.dumps(res, indent=1))
    body = out / "alert.md"
    if res["verdict"] == "FAIL":
        body.write_text("The nightly VSL dry run FAILED; 'ready' must not be said until it passes.\n\n"
                        + "\n".join(f"- {p}" for p in res["problems"]) + f"\n\nsteps: {res['steps']}\nscreenshot: {res['screenshot']}\n")
        run(["bash", str(NOTIFY), "--alert", TITLE, str(body)], 60)
        run([str(BIN / "eagle_live_push"), "VSL dry run FAILED: " + "; ".join(res["problems"])[:200]], 30)
    else:
        body.write_text("dry run passed\n")
        run(["bash", str(NOTIFY), "--resolve", TITLE, str(body)], 60)


def fresh(out: Path = OUT, now: float | None = None) -> bool:
    try:
        d = json.loads((out / "dryrun.json").read_text())
    except (OSError, ValueError):
        return False
    return d.get("verdict") == "PASS" and (now or time.time()) - d.get("at", 0) < MAX_AGE


def main(argv: list[str]) -> int:
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else OUT
    if "--fresh" in argv:
        ok = fresh(out)
        print("dry run PASS and fresh" if ok else "dry run missing, stale or FAIL: not ready")
        return 0 if ok else 1
    res = dryrun(secs=int(argv[argv.index("--secs") + 1]) if "--secs" in argv else 10)
    publish(res, out)
    print(json.dumps(res))
    return 0 if res["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
