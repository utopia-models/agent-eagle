#!/usr/bin/env python3
"""script_list [--pending DIR] [--live FILE] — every pending VSL script with mtime and word count, and a `*LOADED*` marker on the one
Eagle Live holds (knowledge#16394 d). Loaded = the pending file whose text equals the live speaker script (whitespace-normalised); at most
one marker (the newest match). Exit 1 when the live script matches no pending file (marker would lie), 0 otherwise.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

STATE = Path(os.environ.get("EAGLE_LIVE_STATE", Path.home() / ".local/state/eagle-live-display"))


def words(t: str) -> int:
    return len(t.split())


def listing(pending: Path, live_text: str | None) -> list[dict]:
    rows = []
    for f in sorted(p for p in pending.iterdir() if p.is_file()):
        t = f.read_text(errors="replace")
        rows.append({"name": f.name, "mtime": f.stat().st_mtime, "words": words(t), "loaded": False, "_t": " ".join(t.split())})
    if live_text is not None:
        want = " ".join(live_text.split())
        hit = sorted((r for r in rows if r["_t"] == want), key=lambda r: -r["mtime"])
        if hit:
            hit[0]["loaded"] = True
    for r in rows:
        del r["_t"]
    return rows


def render(rows: list[dict]) -> str:
    out = [f"{'*LOADED*' if r['loaded'] else '        '}  {time.strftime('%Y-%m-%d %H:%M', time.localtime(r['mtime']))}  {r['words']:>5} words  {r['name']}"
           for r in rows]
    return "\n".join(out) or "no pending scripts"


def main(argv: list[str]) -> int:
    def opt(k, d):
        return Path(argv[argv.index(k) + 1]) if k in argv and argv.index(k) + 1 < len(argv) else d
    pending, live = opt("--pending", STATE / "pending"), opt("--live", STATE / "tyler-script.md")
    if not pending.is_dir():
        print(f"script_list: no pending dir {pending}", file=sys.stderr)
        return 1
    rows = listing(pending, live.read_text() if live.is_file() else None)
    print(render(rows))
    if live.is_file() and not any(r["loaded"] for r in rows):
        print("script_list: the live Eagle Live script matches no pending file", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
