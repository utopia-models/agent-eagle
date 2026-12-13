#!/usr/bin/env python3
"""script_lint SCRIPT [--cues SHEET] — the check run on every set_script (knowledge#16394 f). Exit 1, one line per fault, naming the line.

Rules (Tyler's spoken-script style): no contractions; one sentence per line; with --cues, every cue's `on` phrase exists verbatim
in the script (case and punctuation ignored, words in order). Pure `lint_script` / `lint_cues`; the CLI wraps them.
`eagle-live-say` and quick_edit on a script file call `script_lint FILE` first and refuse the write on exit 1.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vsl_cue_lint

CONTRACTION = re.compile(r"\b(?:\w+n['’]t|\w+['’](?:s|re|ve|ll|d|m)|ain['’]t|y['’]all|o['’]clock)\b", re.I)
POSSESSIVE_OK = re.compile(r"\b(?:Tyler|Eagle|Horus|Eagle Live|Adam|company|client|team|agency)['’]s\b", re.I)
ABBREV = re.compile(r"\b(?:Mr|Mrs|Ms|Dr|St|vs|etc|e\.g|i\.e|Inc|Ltd|No)\.$", re.I)


def norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", s.lower().replace("’", "'").replace("'", "")))


def sentences(line: str) -> int:
    """Count sentence ends inside a line: a terminator followed by more text, abbreviations and decimals excluded."""
    n, parts = 0, re.split(r"(?<=[.!?])\s+(?=\S)", line.strip())
    for i, p in enumerate(parts[:-1]):
        if not ABBREV.search(p):
            n += 1
    return n + 1


def body_lines(text: str):
    for i, ln in enumerate(text.splitlines(), 1):
        s = ln.strip()
        if not s or s.startswith(("#", "|", ">", "<!--", "```", "---")):
            continue
        yield i, re.sub(r"^[-*]\s+", "", s)


def lint_script(text: str) -> list[str]:
    bad = []
    for i, ln in body_lines(text):
        for m in CONTRACTION.finditer(ln):
            if not POSSESSIVE_OK.fullmatch(m.group(0)):
                bad.append(f"line {i}: contraction {m.group(0)!r}")
        if sentences(ln) > 1:
            bad.append(f"line {i}: more than one sentence on the line")
    return bad


def lint_cues(script: str, sheet: str) -> list[str]:
    hay = " " + " ".join(norm(ln) for _, ln in body_lines(script)) + " "
    bad = []
    for r in vsl_cue_lint.rows(sheet):
        on = re.sub(r"\(\s*take starts\s*\)", "", r.get("on", ""), flags=re.I).strip(" -—;,'\"")
        if on and f" {norm(on)} " not in hay:
            bad.append(f"cue {r['id']}: phrase {on!r} is not in the script verbatim")
    return bad


def main(argv: list[str]) -> int:
    paths = [a for a in argv if not a.startswith("--")]
    cues = argv[argv.index("--cues") + 1] if "--cues" in argv and argv.index("--cues") + 1 < len(argv) else None
    if cues:
        paths.remove(cues)
    if len(paths) != 1:
        print(__doc__)
        return 2
    text = Path(paths[0]).read_text()
    bad = lint_script(text) + (lint_cues(text, Path(cues).read_text()) if cues else [])
    for b in bad:
        print(f"SCRIPT LINT FAIL {paths[0]}: {b}", file=sys.stderr)
    if not bad:
        print(f"script lint ok: {paths[0]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
