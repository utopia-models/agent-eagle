#!/usr/bin/env python3
"""prompt_lint.py — scan an agent-prompt text for the wording the two fleet pre-tool guards trip on.

  prompt_lint.py PROMPT_FILE        (exit 1 when any trigger is found; one line per trigger: file:line  guard  matched  -> hint)

Nothing here restates a pattern. Every regex is READ at run time from its source:
  persona guard  wi/registry/persona.yaml            `never_say` + `substitute` (the lists copygate/persona.py compile into Vale)
  seat guard     fleet-doctrine plugin scripts/reply_gate.py   PAID_ACCOUNT (a new/paid account, card or seat)
                 _process/floor/tool-rules.tsv       every row whose regex names a `seat` (oss-only-no-paid, no-unfunded-spend)
The knowledge checkout is found via $KNOWLEDGE_DIR, then /srv/utopia-fleet/lib, then /srv/utopia-fleet/lib.
A source that cannot be read is an error (exit 2), never a silent pass. The text is quote-straightened and whitespace-folded
(1 char to 1 char, so line numbers stay true) before matching, as persona.yaml's header says its patterns expect.
"""
from __future__ import annotations

import glob
import os
import re
import sys
from pathlib import Path

import yaml

HINTS = {
    "school": "drop the school; say what he builds: 'building AI infrastructure at Utopia Models'",
    "job-search": "drop job-search wording; he is a founder building AI infrastructure, not looking for work",
    "grad": "drop 'grad' / 'recent graduate'; state what he builds and ships",
    "begging": "drop the ask-for-a-favor framing; say what the work is and what the other side gets",
    "ai-assistant": "do not call the agent 'Tyler's AI assistant'; name yourself once, plainly, by your own role",
    "seat": "no paid account, plan, card or seat: name the flat subscription or owned hardware already in use, or build from OSS",
}


def knowledge_dirs() -> list[Path]:
    c = [os.environ.get("KNOWLEDGE_DIR", ""), "/srv/utopia-fleet/lib", "/srv/utopia-fleet/lib"]
    return [Path(os.path.expanduser(x)) for x in c if x]


def find(rel: str) -> Path:
    for d in knowledge_dirs():
        if (d / rel).is_file():
            return d / rel
    raise SystemExit(f"prompt_lint: cannot read {rel} under {', '.join(map(str, knowledge_dirs()))}")


def rules() -> list[tuple[str, str, re.Pattern, str]]:
    """(guard, kind, regex, hint)"""
    out = []
    y = yaml.safe_load(find("wi/registry/persona.yaml").read_text())
    for r in y.get("never_say", []):
        out.append(("persona", r["kind"], re.compile(r["pattern"], re.I), HINTS.get(r["kind"], "reword")))
    for r in y.get("substitute", []):
        out.append(("persona", "substitute", re.compile(r["instead_of"], re.I), f"say: {r['say']}"))
    plug = sorted(glob.glob(os.path.expanduser("~/.claude/plugins/cache/fleet-doctrine/fleet-doctrine/*/scripts/reply_gate.py")),
                  key=lambda p: [int(x) if x.isdigit() else 0 for x in re.split(r"[.\W]+", p.split("fleet-doctrine/")[-2])])
    if not plug:
        raise SystemExit("prompt_lint: fleet-doctrine reply_gate.py not found (seat source)")
    src = Path(plug[-1]).read_text()
    m = re.search(r"^PAID_ACCOUNT\s*=\s*re\.compile\((.*?)\n\)", src, re.S | re.M)
    if not m:
        raise SystemExit(f"prompt_lint: PAID_ACCOUNT not found in {plug[-1]}")
    ns: dict = {"re": re}
    exec("PAID_ACCOUNT = re.compile(" + m.group(1) + "\n)", ns)   # the literal pattern text from the hook, evaluated as written
    out.append(("seat", "paid-account", ns["PAID_ACCOUNT"], HINTS["seat"]))
    for ln in find("_process/floor/tool-rules.tsv").read_text().splitlines():
        if ln.startswith("#") or not ln.strip():
            continue
        cols = ln.split("\t")
        if len(cols) >= 4 and re.search(r"seat", cols[2], re.I):
            out.append(("seat", cols[0].split("@")[0], re.compile(cols[2], re.I), HINTS["seat"]))
    return out


def fold(text: str) -> str:
    return re.sub(r"\s", " ", text.translate(str.maketrans("‘’“”", "''\"\"")))


def scan(text: str) -> list[tuple[int, str, str, str, str]]:
    f, hits = fold(text), []
    for guard, kind, rx, hint in rules():
        for m in rx.finditer(f):
            hits.append((text.count("\n", 0, m.start()) + 1, guard, kind, m.group(0).strip(), hint))
    return sorted(set(hits))


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0].startswith("-"):
        print(__doc__)
        return 2
    hits = scan(Path(argv[0]).read_text())
    for line, guard, kind, hit, hint in hits:
        print(f"{argv[0]}:{line}  {guard}/{kind}  {hit[:80]!r}  -> {hint}")
    if not hits:
        print(f"prompt_lint: clean ({argv[0]})")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
