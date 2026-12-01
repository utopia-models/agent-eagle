#!/usr/bin/env python3
"""jobq — Eagle's file-spool job queue (knowledge#16220). A worker that outlives the session that spawned it.

  jobq submit [--tries N] [--timeout S] [--name NAME] -- CMD ARGS...   write queue/<id>.json, print the id
  jobq run                                                             drain the queue once (what the systemd path unit runs)
  jobq result ID                                                       print results/<id>.json (state, rc, tries, output tail)
  jobq state ID [k=v ...]                                              read / merge the job's state file ($JOBQ_STATE, survives restarts)
  jobq list                                                            queued / running / done counts

Layout under $JOBQ_DIR (default ~/.local/state/eagle-jobs): queue/ (waiting), running/ (claimed by one worker via an atomic
rename, so two workers never run one job), results/ (the answer, kept). A job that exits non-zero is put back with
tries+1 until `tries` is used up (state `failed`). A `running/` file whose worker died (no heartbeat for STALE_S) is put back
by the next `run`, so a killed worker or session loses nothing. The worker is `jobq run` under
systemd (eagle-jobq.path watches queue/, eagle-jobq.service runs it headless), NOT a child of any Claude session.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(os.environ.get("JOBQ_DIR") or Path.home() / ".local/state/eagle-jobs")
STALE_S = 600


def state_path(jid: str) -> Path:
    """The job's context file. It lives beside the spool (not in any session), so a restart loses nothing."""
    p = ROOT / "state"
    p.mkdir(parents=True, exist_ok=True)
    return p / f"{jid}.json"


def load_state(jid: str) -> dict:
    try:
        return json.loads(state_path(jid).read_text())
    except (OSError, ValueError):
        return {}


def save_state(jid: str, **kv) -> dict:
    """Merge kv into the job's state, atomically (tmp + rename). A job calls this at each step; a retry reads it on start."""
    st = {**load_state(jid), **kv}
    tmp = state_path(jid).with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1))
    tmp.rename(state_path(jid))
    return st


def dirs() -> tuple[Path, Path, Path]:
    q, r, d = ROOT / "queue", ROOT / "running", ROOT / "results"
    for p in (q, r, d):
        p.mkdir(parents=True, exist_ok=True)
    return q, r, d


def submit(cmd: list[str], tries: int = 3, timeout: int = 1800, name: str = "") -> str:
    q, _, _ = dirs()
    jid = f"{int(time.time())}-{uuid.uuid4().hex[:6]}"
    tmp = q / f".{jid}.tmp"
    tmp.write_text(json.dumps({"id": jid, "name": name or Path(cmd[0]).name, "cmd": cmd, "tries": tries, "timeout": timeout,
                               "attempt": 0, "cwd": os.getcwd(), "submitted": int(time.time())}))
    tmp.rename(q / f"{jid}.json")   # atomic: the path unit and the worker never see a half-written job
    return jid


def requeue_stale(now: float | None = None) -> int:
    q, r, _ = dirs()
    n = 0
    for f in r.glob("*.json"):
        if (now or time.time()) - f.stat().st_mtime > STALE_S:
            try:
                f.rename(q / f.name)
                n += 1
            except OSError:
                pass
    return n


def run_one() -> str | None:
    """Claim and run the oldest queued job; return its id, or None when the queue is empty."""
    q, r, d = dirs()
    for f in sorted(q.glob("*.json")):
        claimed = r / f.name
        try:
            f.rename(claimed)     # atomic claim: only one worker wins
        except OSError:
            continue
        job = json.loads(claimed.read_text())
        job["attempt"] += 1
        claimed.write_text(json.dumps(job))
        env = {**os.environ, "JOBQ_ID": job["id"], "JOBQ_ATTEMPT": str(job["attempt"]),
               "JOBQ_STATE": str(state_path(job["id"]))}   # the job reads this file on start and resumes from it
        try:
            p = subprocess.run(job["cmd"], capture_output=True, text=True, timeout=job["timeout"], cwd=job.get("cwd") or None, env=env)
            rc, out = p.returncode, (p.stdout + p.stderr)
        except subprocess.TimeoutExpired:
            rc, out = 124, f"timed out after {job['timeout']} s"
        except OSError as e:
            rc, out = 127, str(e)
        if rc != 0 and job["attempt"] < job["tries"]:
            claimed.write_text(json.dumps(job))
            claimed.rename(q / f.name)    # retry: back on the queue, next pass
            return job["id"]
        res = {**job, "state": "done" if rc == 0 else "failed", "rc": rc, "output_tail": out[-2000:], "finished": int(time.time())}
        (d / f.name).write_text(json.dumps(res, indent=1))
        claimed.unlink(missing_ok=True)
        return job["id"]
    return None


def run_all() -> int:
    requeue_stale()
    n = 0
    while run_one() is not None:
        n += 1
        if n > 1000:
            break
    return n


def main(argv: list[str]) -> int:
    v = argv[:1]
    if v == ["submit"] and "--" in argv:
        i = argv.index("--")
        opts, cmd = argv[1:i], argv[i + 1:]
        if not cmd:
            print(__doc__); return 2
        kw = {}
        for flag, key, conv in (("--tries", "tries", int), ("--timeout", "timeout", int), ("--name", "name", str)):
            if flag in opts:
                kw[key] = conv(opts[opts.index(flag) + 1])
        print(submit(cmd, **kw))
        return 0
    if v == ["run"]:
        print(f"jobq: ran {run_all()} job pass(es)")
        return 0
    if v == ["result"] and len(argv) == 2:
        f = dirs()[2] / f"{argv[1]}.json"
        print(f.read_text() if f.is_file() else json.dumps({"id": argv[1], "state": "pending"}))
        return 0 if f.is_file() else 1
    if v == ["state"] and len(argv) >= 2:   # jobq state ID [key=value ...]: print, or merge then print
        if len(argv) > 2:
            save_state(argv[1], **dict(a.split("=", 1) for a in argv[2:] if "=" in a))
        print(json.dumps(load_state(argv[1])))
        return 0
    if v == ["list"]:
        q, r, d = dirs()
        print(f"queued {len(list(q.glob('*.json')))} running {len(list(r.glob('*.json')))} done {len(list(d.glob('*.json')))}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
