#!/usr/bin/env python3
"""vsl_cue_lint.py — fail loudly when a cue sheet has a cue that can never fire or does nothing.

  vsl_cue_lint SHEET.md [--need-act]

SHEET is the horus-script.md table: | id | on (previous line says) | lead | do (before the next line) | wait for | on fail | [act] |
(headers matched by their first word, so `on (previous line says)` is `on`). Exit 1, one line per fault, when a cue has
  * an empty `on` phrase (it can never match a spoken line), or
  * neither a `do` nor an `act` (nothing to execute), or, with --need-act (vsl_drive's mode: it runs only the `act` column),
  * no `act`.
A sheet with no table rows at all is also a fault. The first row, `(take starts)`, is a marker and needs no phrase.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path


def col(h: str) -> str:
    h = re.sub(r"[^a-z]+", "_", h.lower()).strip("_")
    if re.match(r"on_?fail", h):
        return "on_fail"
    for k in ("id", "on", "do", "wait", "lead", "act"):
        if h == k or h.startswith(k + "_"):
            return k
    return h


def rows(md: str) -> list[dict]:
    out, head = [], None
    for ln in md.splitlines():
        if not ln.strip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if head is None:
            head = [col(c) for c in cells]
            continue
        d = dict(zip(head, cells))
        if d.get("id"):
            out.append(d)
    return out


def lint(md: str, need_act: bool = False) -> list[str]:
    rs = rows(md)
    if not rs:
        return ["no cue rows found (is the table header `| id | on ... |` present?)"]
    bad = []
    for i, r in enumerate(rs):
        on = re.sub(r"\(\s*take starts\s*\)", "", r.get("on", ""), flags=re.I).strip(" -—;,'\"")
        marker = i == 0 and re.search(r"take starts", r.get("on", ""), re.I)
        if not on and not marker:
            bad.append(f"cue {r['id']}: empty `on` phrase, it can never fire")
        has_do = bool(r.get("do", "").strip(" -—"))
        has_act = bool(r.get("act", "").strip(" -—"))
        if not (has_do or has_act):
            bad.append(f"cue {r['id']}: no `do` and no `act`, it does nothing")
        elif need_act and not has_act:
            bad.append(f"cue {r['id']}: no `act` (vsl_drive runs only the act column)")
    return bad


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    paths = [a for a in argv if not a.startswith("--")]
    if len(paths) != 1:
        print(__doc__)
        return 2
    bad = lint(Path(paths[0]).read_text(), "--need-act" in argv)
    for b in bad:
        print(f"LINT FAIL {paths[0]}: {b}", file=sys.stderr)
    if not bad:
        print(f"lint ok: {paths[0]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
