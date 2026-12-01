#!/usr/bin/env python3
"""review_queue.py: batch-score a JSONL of sends against the mechanical half of rubric v1 (knowledge#16089).

Input rows: {"channel": "email|upwork|sms|linkedin-note|linkedin-dm", "text": "...", "subject": "...", "id": "..."}.
  review_queue.py FILE.jsonl   -> one JSON row per message plus a final {"summary": ...} row (per-item fail counts).
  review_queue.py --self-test
Never blocks a send; the output feeds the template-fix PR. Stdlib only.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rubric_score import score  # noqa: E402


def run(lines):
    fails, n, passed, graded = Counter(), 0, 0, 0
    out = []
    for ln in lines:
        if not ln.strip():
            continue
        r = json.loads(ln)
        s = score(r["text"], r["channel"], r.get("subject"))
        n += 1
        passed += s["passed"]
        graded += s["graded"]
        fails.update(s["failed"])
        out.append({"id": r.get("id"), **s})
    out.append({"summary": {"messages": n, "passed": passed, "graded": graded,
                            "fail_by_item": {str(k): v for k, v in sorted(fails.items())}}})
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--self-test"]:
        rows = run(['{"id":"a","channel":"sms","text":"Saw your post. I\'ve done this twice. Want a plan?"}',
                    '{"id":"b","channel":"email","subject":"Re: hi","text":"We leverage synergy."}'])
        assert rows[-1]["summary"]["messages"] == 2 and "10" in rows[-1]["summary"]["fail_by_item"], rows
        print("review_queue self-test ok")
        sys.exit(0)
    for row in run(open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin):
        print(json.dumps(row))
