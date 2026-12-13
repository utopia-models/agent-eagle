#!/usr/bin/env python3
"""horus_status — the live status block Horus's voice session never had (knowledge#15327, latency doc section 6.1).

Reads three live sources, prints <= 2.6 KB, and (with --hook) prints only when the block CHANGED since the last print:
  e  Eagle Eye hunts   /srv/eagle-eye/data/data.json       (hunts.<id>.sent / answered / status, updated)
  v  VSL studio rows   /srv/eagle-eye/data/studio.json     (clients[].name + stage)
  z  Eagle Live script     http://127.0.0.1:8786/prompter/context  (what is on the prompter now)

    horus_status.py            print the block
    horus_status.py --hook     UserPromptSubmit form: print only on change (state in ~/.cache/horus_status.sha)
    horus_status.py --self-test

A source that cannot be read prints `<id>: unreadable (<why>)`, never a zero it did not count. stdlib only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

EE = Path(os.environ.get("HORUS_EE_DIR", "/srv/eagle-eye/data"))
EAGLE_LIVE = os.environ.get("HORUS_EAGLE_LIVE_URL", "http://127.0.0.1:8786/prompter/context")
STATE = Path(os.environ.get("HORUS_STATUS_STATE", Path.home() / ".cache" / "horus_status.sha"))
MAX = 2600


def _load(p: Path):
    try:
        return json.loads(p.read_text()), None
    except Exception as ex:
        return None, f"{type(ex).__name__}: {str(ex)[:60]}"


def eagle(d: dict) -> str:
    out = []
    for k, h in (d.get("hunts") or {}).items():
        if h.get("sent") is None:
            out.append(f"{k} not measured")
        else:
            out.append(f"{k} {h['sent']} sent/{h.get('answered')} answered")
    return f"Eagle Eye ({d.get('updated', 'age unknown')}): " + "; ".join(out)


def studio(d: dict) -> str:
    rows = [f"{c.get('name')}: {c.get('stage') or c.get('status') or '?'}" for c in (d.get("clients") or [])[:12]]
    return "VSL studio: " + ("; ".join(rows) or "no clients")


def eagle_live(d) -> str:
    if isinstance(d, dict):
        t = d.get("title") or d.get("script") or d.get("name") or json.dumps(d)[:200]
        return f"Eagle Live prompter: {str(t)[:200]}"
    return f"Eagle Live prompter: {str(d)[:200]}"


def block(ee: Path = EE, eagle_live_url: str = EAGLE_LIVE) -> str:
    lines = []
    for label, fn, name in (("e", eagle, "data.json"), ("v", studio, "studio.json")):
        d, err = _load(ee / name)
        lines.append(fn(d) if d is not None else f"{label}: unreadable ({err})")
    try:
        with urllib.request.urlopen(eagle_live_url, timeout=2) as r:
            lines.append(eagle_live(json.loads(r.read())))
    except Exception as ex:
        lines.append(f"z: unreadable ({type(ex).__name__})")
    return ("[horus status]\n" + "\n".join(lines))[:MAX]


def hook(text: str, state: Path = STATE) -> str:
    h = hashlib.sha256(text.encode()).hexdigest()
    try:
        if state.read_text().strip() == h:
            return ""
    except OSError:
        pass
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(h)
    return text


def self_test() -> int:
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "data.json").write_text(json.dumps({"updated": "x", "hunts": {"upwork": {"sent": 55, "answered": 3}, "linkedin": {"sent": None}}}))
        b = block(t, "http://127.0.0.1:1/none")
        assert "upwork 55 sent/3 answered" in b and "linkedin not measured" in b, b
        assert "v: unreadable" in b and "z: unreadable" in b, b
        st = t / "s"
        assert hook(b, st) == b and hook(b, st) == "" and hook(b + "x", st), "delta-only"
    print("ok")
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        sys.exit(self_test())
    b = block()
    out = hook(b) if "--hook" in sys.argv else b
    if out:
        print(out)
