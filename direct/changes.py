#!/usr/bin/env python3
"""changes.py: Eagle's change log (knowledge#17904). Every change Eagle makes to a script, intro, prompter or take appends ONE line to
net/work/vsl/eagle-changes.jsonl: {ts, what, before, after, tyler_words}. The Architect reads it and sends Tyler one confirm card per batch.
  python3 changes.py log --what "<one line>" --before "<old>" --after "<new>" --words "<Tyler's words>"
  python3 changes.py tail [N]
Path: $EAGLE_CHANGES (default: net/work/vsl/eagle-changes.jsonl in $KNOWLEDGE_DIR)."""
import argparse, datetime as dt, json, os, sys
from pathlib import Path

PATH = Path(os.environ.get("EAGLE_CHANGES") or Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib")) / "net/work/vsl/eagle-changes.jsonl")
FIELDS = ("what", "before", "after", "tyler_words")


def log(what, before, after, tyler_words, path=None, now=None):
    if not what or not tyler_words:
        raise ValueError("what and tyler_words are required")
    row = {"ts": (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ"), "what": what,
           "before": before, "after": after, "tyler_words": tyler_words}
    p = Path(path or PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")   # one write call, one line (O_APPEND keeps concurrent lines whole)
    return row


def main(argv):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("log")
    l.add_argument("--what", required=True); l.add_argument("--before", default=""); l.add_argument("--after", default=""); l.add_argument("--words", required=True)
    t = sub.add_parser("tail"); t.add_argument("n", nargs="?", type=int, default=10)
    a = ap.parse_args(argv)
    if a.cmd == "log":
        print(json.dumps(log(a.what, a.before, a.after, a.words), ensure_ascii=False))
    else:
        print("".join(PATH.read_text().splitlines(True)[-a.n:]), end="") if PATH.exists() else None
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
