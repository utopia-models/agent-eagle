#!/usr/bin/env python3
"""snapshot.py: Eagle's live state snapshot, injected on every UserPromptSubmit (knowledge#17904, Tyler card 23:15 MST: EAGLE DIRECT).

Pattern copied from the voice-v3 packet.py --hook: `--hook` prints {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
"additionalContext": ...}}. Unlike packet.py it reads LIVE every turn (no cache): five reads, each with a short timeout, none may
block the prompt. A source that cannot be read prints `unreadable: <why>`, never a guess.

Sections (each stamped with the time it was READ, `read_at`):
  queue     Eagle Eye jobs: state, countdown label (autosend.status), claimed         (VSL_JOBS_DIR, vsl/autosend.py)
  eagle_live    what Eagle Live has loaded: script id (slug), row, armed, clip banner         (GET $EAGLE_LIVE_URL/state, Ra 127.0.0.1:18787)
  obs       recording or idle, current scene                                           (obs-websocket v5, $OBS_HOSTPORT)
  contract  version + sha of the VSL contract                                          (vsl/contract/contract.py)
  domains   the last 20 lines of _shots/stream-vsl/DOMAINS.md                          ($DOMAINS_MD)

`check_fresh(snap, now)` is the replay test's gate: a snapshot older than MAX_AGE_S (120) is refused, so a hook that serves a
stale file fails loudly. Probe: `python3 snapshot.py --json`.  Tests: `python3 -m unittest test_snapshot` here.
"""
from __future__ import annotations

import base64, hashlib, json, os, socket, struct, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parent
MAX_AGE_S = 120
DOMAINS_LINES = 20
EAGLE_LIVE_URL = os.environ.get("EAGLE_LIVE_URL", "http://127.0.0.1:18787")
OBS_HOSTPORT = os.environ.get("OBS_HOSTPORT", "127.0.0.1:4455")
DOMAINS_MD = os.environ.get("DOMAINS_MD", "/home/agent/dev/utopia-models/_shots/stream-vsl/DOMAINS.md")
CONTRACT_DIR = Path(os.environ.get("VSL_CONTRACT_DIR", TOOLS.parent / "vsl" / "contract"))


def _sec(fn, now):
    """Run one reader; always a dict carrying read_at (and `error` when it could not read)."""
    try:
        d = fn()
        d["read_at"] = now()
        return d
    except Exception as e:  # a source down must not take the prompt down
        return {"error": f"{type(e).__name__}: {e}"[:200], "read_at": now()}


def read_queue():
    sys.path.insert(0, str(TOOLS / "vsl"))
    import autosend
    import datetime as dt
    jobs_dir = Path(os.environ.get("VSL_JOBS_DIR") or Path.home() / ".claude/state/net/vsl-jobs")
    nowdt = dt.datetime.now(dt.timezone.utc)
    rows = []
    for p in sorted(jobs_dir.glob("*.json")):
        try:
            j = json.loads(p.read_text())
        except ValueError:
            continue
        st = autosend.status(j, nowdt)
        rows.append({"key": j.get("key"), "title": (j.get("title") or "")[:60], "state": st["state"],
                     "label": st["label"], "remaining_s": st["remaining_s"]})
    return {"jobs": rows, "counts": {s: sum(1 for r in rows if r["state"] == s) for s in sorted({r["state"] for r in rows})}}


def read_eagle_live():
    with urllib.request.urlopen(EAGLE_LIVE_URL.rstrip("/") + "/state", timeout=3) as r:
        s = json.loads(r.read())
    keep = ("slug", "script", "script_id", "row", "cursor", "position", "armed", "clip_banner", "mode")
    return {k: s[k] for k in keep if k in s} or {"state_keys": sorted(s)[:20]}


def _ws(hostport, password, requests):
    host, port = hostport.rsplit(":", 1)
    s = socket.create_connection((host, int(port)), timeout=3)

    def rn(n):
        b = b""
        while len(b) < n:
            c = s.recv(n - len(b))
            if not c:
                raise ConnectionError("closed")
            b += c
        return b

    def recv():
        h = rn(2); n = h[1] & 0x7F
        n = struct.unpack(">H", rn(2))[0] if n == 126 else struct.unpack(">Q", rn(8))[0] if n == 127 else n
        return json.loads(rn(n))

    def send(o):
        d = json.dumps(o).encode(); m = os.urandom(4); n = len(d)
        h = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n))
        s.sendall(h + m + bytes(b ^ m[i % 4] for i, b in enumerate(d)))

    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall(f"GET / HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: obswebsocket.json\r\n\r\n".encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        buf += s.recv(1)
    hello = recv()["d"]; ident = {"op": 1, "d": {"rpcVersion": 1}}
    if "authentication" in hello:
        a = hello["authentication"]
        sec = base64.b64encode(hashlib.sha256((password + a["salt"]).encode()).digest()).decode()
        ident["d"]["authentication"] = base64.b64encode(hashlib.sha256((sec + a["challenge"]).encode()).digest()).decode()
    send(ident)
    if recv()["op"] != 2:
        raise ConnectionError("identify refused")
    out = {}
    for rt in requests:
        send({"op": 6, "d": {"requestType": rt, "requestId": rt}})
        out[rt] = recv()["d"].get("responseData", {})
    s.close()
    return out


def read_obs():
    r = _ws(OBS_HOSTPORT, os.environ.get("OBS_WEBSOCKET_PASSWORD", ""), ["GetRecordStatus", "GetCurrentProgramScene"])
    rec = r["GetRecordStatus"]
    return {"recording": bool(rec.get("outputActive")), "state": "recording" if rec.get("outputActive") else "idle",
            "scene": r["GetCurrentProgramScene"].get("currentProgramSceneName") or r["GetCurrentProgramScene"].get("sceneName")}


def read_contract():
    sys.path.insert(0, str(CONTRACT_DIR))
    import contract
    import yaml
    up = yaml.safe_load((CONTRACT_DIR / "upwork.yaml").read_text())
    return {"version": up.get("version"), "sha": contract.sha()}


def read_domains():
    lines = Path(DOMAINS_MD).read_text().splitlines()
    return {"path": DOMAINS_MD, "lines": lines[-DOMAINS_LINES:]}


READERS = {"queue": read_queue, "eagle_live": read_eagle_live, "obs": read_obs, "contract": read_contract, "domains": read_domains}


def build(readers=None, now=time.time):
    rd = readers or READERS
    return {"generated_at": now(), **{k: _sec(fn, now) for k, fn in rd.items()}}


def check_fresh(snap, now=time.time, max_age=MAX_AGE_S):
    """-> list of problems; empty = fresh. The generated stamp AND every section's read_at must be inside max_age."""
    t, bad = now(), []
    if t - snap.get("generated_at", 0) > max_age:
        bad.append(f"snapshot older than {max_age}s")
    for k in READERS:
        s = snap.get(k)
        if not isinstance(s, dict) or "read_at" not in s:
            bad.append(f"{k}: missing")
        elif t - s["read_at"] > max_age:
            bad.append(f"{k}: read_at older than {max_age}s")
    return bad


def render(snap, now=time.time):
    def age(s):
        return f"{int(now() - s.get('read_at', 0))}s ago"
    out = [f"EAGLE LIVE SNAPSHOT (read this turn; every section prints its own age; a section marked unreadable is UNKNOWN, never assume it)"]
    q = snap["queue"]
    out.append(f"Eagle Eye queue ({age(q)}): " + (f"unreadable: {q['error']}" if "error" in q else
               (", ".join(f"{k}={v}" for k, v in q["counts"].items()) or "empty") +
               "".join(f"\n  - {r['key']} {r['state']} {r['label']}".rstrip() for r in q["jobs"][:12])))
    v = snap["eagle_live"]
    out.append(f"Eagle Live ({age(v)}): " + (f"unreadable: {v['error']}" if "error" in v else json.dumps({k: x for k, x in v.items() if k != 'read_at'})))
    o = snap["obs"]
    out.append(f"OBS ({age(o)}): " + (f"unreadable: {o['error']}" if "error" in o else f"{o['state']}, scene {o['scene']}"))
    c = snap["contract"]
    out.append(f"VSL contract ({age(c)}): " + (f"unreadable: {c['error']}" if "error" in c else f"v{c['version']} sha={c['sha']}"))
    d = snap["domains"]
    out.append(f"DOMAINS.md last {DOMAINS_LINES} lines ({age(d)}): " + (f"unreadable: {d['error']}" if "error" in d else "\n" + "\n".join(d["lines"])))
    out.append("Changes you make to a script, intro, prompter or take: log each with `python3 changes.py log ...` (net/work/vsl/eagle-changes.jsonl).")
    return "\n".join(out)


def main(argv):
    snap = build()
    if "--json" in argv:
        print(json.dumps(snap, indent=1)); return 0
    text = render(snap)
    if "--hook" in argv:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
