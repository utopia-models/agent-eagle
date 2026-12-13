#!/usr/bin/env python3
"""desk_run PLAN.yaml — Horus plans once, a local driver runs the whole task (knowledge#15327).

Tyler 2026-11-18: "When I look at Horus's desk, he doesn't work." Every action used to wait on a model turn (1.6 s
median, 5.3 s p90, knowledge#15323); deskd does an action in 10-40 ms. Horus now writes the WHOLE step list, and this
script runs it in one call, then prints one JSON object: ok, per-step ms, total ms, a proof frame.

Plan (YAML):
  site: eagle-eye              # a key of wi/registry/driver-modes.yaml (required: it decides the mode)
  mode: batch                  # optional; batch|native. Default = the site's mode. batch on a native-only site is REFUSED (exit 3)
  steps:
    - open: http://127.0.0.1:8097/            # navigate the visible tab (`{url: ..., new: true}` for a new tab)
    - wait-text: {text: "Eagle Eye", timeout: 5}   # poll the page until the text shows; never a fixed sleep
    - wait-url: {contains: "/hunt", timeout: 5}
    - click-text: "Record"       # DOM click on our own pages
    - click-sel: "#go"
    - click: [640, 400]          # real cursor click (a glide when the desk runs DESKD_HUMAN)
    - type: "hello"              # also {text: ..., cps: 15}
    - key: "ctrl+l"
    - scroll: 3
    - shot: true                 # a proof frame mid-plan (the end of the plan takes one unless `proof: false`)

native mode (every flag-prone site): a jittered pause (jitter_ms of the site row) before each step, never more than
max_apm actions a minute, one session per site (a lock file), and after every acting step the page URL/title is read
and any stop sign (captcha, reauth, unusual-activity) aborts the plan with exit 4, the page left alone.
batch mode runs back to back. A fixed `sleep` step does not exist: waits are conditions.

Exit: 0 done · 1 a step failed or a wait timed out · 2 usage / bad plan · 3 refused (batch on a native-only site, or
the site is already being driven) · 4 stop sign.
Env: DESK_RUN_CLI (default desk-input), DESK_RUN_REGISTRY, DESK_RUN_STATE, DESK_RUN_SEED.
"""
from __future__ import annotations

import fcntl
import json
import os
import random
import subprocess
import sys
import time
from pathlib import Path

import yaml

KB = Path(os.environ.get("HORUS_KB") or os.environ.get("KNOWLEDGE_DIR") or next((d for d in (Path.home() / ".local/share/eagle-live/knowledge", Path("/srv/utopia-fleet/lib")) if d.is_dir()), Path("/srv/utopia-fleet/lib")))
REGISTRY = Path(os.environ.get("DESK_RUN_REGISTRY", KB / "wi/registry/driver-modes.yaml"))
CLI = os.environ.get("DESK_RUN_CLI", "desk-input")
STATE = Path(os.environ.get("DESK_RUN_STATE", Path.home() / ".cache/eagle-tools"))
POLL_S = 0.05
VERBS = {"open", "click-text", "click-sel", "click", "type", "key", "scroll", "wait-text", "wait-url", "shot"}


class Refused(Exception):
    pass


class StopSign(Exception):
    pass


def cli(*args, timeout: int = 30) -> tuple[int, str]:
    p = subprocess.run([CLI, *map(str, args)], capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout + (("\n" + p.stderr) if p.returncode else "")).strip()


def load_site(site: str) -> dict:
    reg = yaml.safe_load(REGISTRY.read_text())
    row = (reg.get("sites") or {}).get(site)
    if not row:
        raise ValueError(f"site '{site}' is not in {REGISTRY.name}; add a row (mode, max_apm, jitter_ms, stop_signs) before driving it")
    row = dict(row)
    row["stop_signs"] = [s.lower() for s in (reg.get("defaults", {}).get("stop_signs", []) + row.get("stop_signs", []))]
    return row


def resolve_mode(plan: dict, row: dict) -> str:
    want = plan.get("mode") or ("batch" if row["mode"] == "batch-ok" else "native")
    if want not in ("batch", "native"):
        raise ValueError(f"mode must be batch or native, got {want!r}")
    if want == "batch" and row["mode"] != "batch-ok":
        raise Refused(f"batch refused: site '{plan['site']}' is {row['mode']} in driver-modes.yaml")
    return want


def page() -> tuple[str, str]:
    rc, out = cli("tabs")
    if rc:
        return "", ""
    try:
        d = json.loads(out)
    except ValueError:
        return "", ""
    vis = next((t for t in d.get("tabs", []) if t.get("target") == d.get("visible")), {})
    return vis.get("url") or "", vis.get("title") or ""


def check_stop(row: dict, label: str) -> None:
    url, title = page()
    hay = f"{url} {title}".lower()
    hit = next((s for s in row["stop_signs"] if s in hay), None)
    if hit:
        raise StopSign(f"stop sign '{hit}' after {label}: {url} | {title}")


def wait_for(cond, timeout: float) -> bool:
    end = time.monotonic() + timeout
    while True:
        if cond():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(POLL_S)


def body_has(text: str) -> bool:
    rc, out = cli("eval", f"document.body && document.body.innerText.includes({json.dumps(text)})")
    return rc == 0 and "true" in out.lower()


def do_step(step: dict) -> str:
    """Run one step; return '' on success or the failure text."""
    (verb, arg), = ((k, v) for k, v in step.items() if k in VERBS)
    if verb == "open":
        url = arg["url"] if isinstance(arg, dict) else arg
        rc, out = cli("open", url, *(["--new"] if isinstance(arg, dict) and arg.get("new") else []))
    elif verb in ("click-text", "click-sel", "key"):
        rc, out = cli(verb, arg)
    elif verb == "click":
        rc, out = cli("click", *arg)
    elif verb == "scroll":
        rc, out = cli("scroll", arg)
    elif verb == "type":
        text, cps = (arg["text"], arg.get("cps")) if isinstance(arg, dict) else (arg, None)
        rc, out = cli("type", *(["--cps", cps] if cps else []), text)
    elif verb == "shot":
        rc, out = cli("shot", *([arg["out"]] if isinstance(arg, dict) and arg.get("out") else []))
    elif verb == "wait-text":
        t = arg.get("timeout", 5) if isinstance(arg, dict) else 5
        text = arg["text"] if isinstance(arg, dict) else arg
        return "" if wait_for(lambda: body_has(text), float(t)) else f"timeout {t}s waiting for text {text!r}"
    else:  # wait-url
        t = float(arg.get("timeout", 5))
        needle = arg["contains"].lower()
        return "" if wait_for(lambda: needle in page()[0].lower(), t) else f"timeout {t:g}s waiting for url containing {needle!r}"
    return out[:160] if rc else ""


def validate(plan) -> None:
    if not isinstance(plan, dict) or "site" not in plan or not isinstance(plan.get("steps"), list) or not plan["steps"]:
        raise ValueError("plan needs `site:` and a non-empty `steps:` list")
    for i, s in enumerate(plan["steps"], 1):
        keys = [k for k in s if k in VERBS] if isinstance(s, dict) else []
        if len(keys) != 1:
            raise ValueError(f"step {i}: exactly one of {sorted(VERBS)} (a fixed sleep does not exist; use wait-text or wait-url): {s!r}")


def run_plan(plan: dict, sleep=time.sleep) -> tuple[int, dict]:
    validate(plan)
    row = load_site(plan["site"])
    mode = resolve_mode(plan, row)
    rng = random.Random(os.environ.get("DESK_RUN_SEED"))
    t0 = time.monotonic()
    rep: dict = {"site": plan["site"], "mode": mode, "ok": False, "steps": []}
    lock = None
    if mode == "native":
        STATE.mkdir(parents=True, exist_ok=True)
        lock = open(STATE / f"desk-run-{plan['site']}.lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Refused(f"site '{plan['site']}' is already being driven (one account, one session)")
    lo, hi = row.get("jitter_ms", [0, 0])
    gap = 60.0 / row["max_apm"] if mode == "native" else 0.0
    last_act = 0.0
    try:
        for i, step in enumerate(plan["steps"], 1):
            verb = next(k for k in step if k in VERBS)
            if mode == "native":
                sleep(rng.uniform(lo, hi) / 1000)
                wait = gap - (time.monotonic() - last_act)
                if last_act and wait > 0:
                    sleep(wait)
            s0 = time.monotonic()
            err = do_step(step)
            last_act = time.monotonic()
            rep["steps"].append({"n": i, "do": verb, "ms": int((last_act - s0) * 1000), "ok": not err, **({"err": err} if err else {})})
            if err:
                rep["failed_step"] = i
                return 1, rep
            if mode == "native" and verb not in ("wait-text", "wait-url", "shot"):
                check_stop(row, f"step {i} {verb}")
        if plan.get("proof", True):
            rc, out = cli("shot")
            rep["proof"] = next((ln for ln in out.splitlines() if ln.endswith((".png", ".jpg"))), out[:120]) if not rc else f"shot failed: {out[:80]}"
        rep["ok"] = True
        return 0, rep
    finally:
        rep["total_ms"] = int((time.monotonic() - t0) * 1000)
        if lock:
            lock.close()


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    try:
        plan = yaml.safe_load(Path(argv[0]).read_text())
        rc, rep = run_plan(plan)
    except (ValueError, OSError, yaml.YAMLError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    except Refused as e:
        print(json.dumps({"ok": False, "refused": str(e)}))
        return 3
    except StopSign as e:
        print(json.dumps({"ok": False, "stop_sign": str(e)}))
        return 4
    print(json.dumps(rep))
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
