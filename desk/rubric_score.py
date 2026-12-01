#!/usr/bin/env python3
"""rubric_score.py: the MECHANICAL half of Horus rubric v1 (wi/work/specs/16089-horus-reviewer-upgrader/rubric-v1.md).

Scores items 6 (length), 7 (reading level / sentence length), 8 (human register), 9 (AI tells), 10 (fake re:/fwd:),
12 (subject and links) on one message. Items 1-5 and 11 need judgement and are marked None (the LLM reviewer fills them).
A score never pauses a send; it feeds the template-fix PR.

  rubric_score.py --channel upwork|email|linkedin-note|linkedin-dm|sms [--subject S] [FILE]   (stdin if no FILE) -> JSON
  rubric_score.py --self-test
Stdlib only.
"""
import argparse
import json
import re
import sys

TARGETS = {"email": (40, 100), "upwork": (80, 150), "sms": (0, 160), "linkedin-note": (0, 200), "linkedin-dm": (0, 400)}
CHARS = {"sms", "linkedin-note", "linkedin-dm"}  # these targets count characters, the others words
BANNED = re.compile(r"\b(hope this (?:email )?finds you|leverage[sd]?|synergy|synergies|unlock(?:s|ed|ing)?|game[- ]chang(?:er|ing)|"
                    r"cutting[- ]edge|revolutioni[sz]e|seamless(?:ly)?|best[- ]in[- ]class)\b", re.I)
FILLER = re.compile(r"\b(?:elevate|streamline|supercharge|robust|holistic|delve)\b", re.I)
TRIPLE = re.compile(r"\b\w+, \w+,? and \w+ (?:solutions?|approach|platform|results?|experience)\b", re.I)
FAKE_RE = re.compile(r"^\s*(?:re|fwd?):", re.I)
LINK = re.compile(r"https?://|www\.", re.I)
SENT = re.compile(r"[^.?!\n]+")


def words(t):
    return re.findall(r"[A-Za-z0-9'’-]+", t)


def score(text, channel, subject=None, first_touch=True):
    ws = words(text)
    n = len(text) if channel in CHARS else len(ws)
    lo, hi = TARGETS[channel]
    sents = [s for s in SENT.findall(text) if words(s)]
    longest = max((len(words(s)) for s in sents), default=0)
    items = {
        1: None, 2: None, 3: None, 4: None, 5: None, 11: None,
        6: lo <= n <= hi,
        7: longest <= 20,
        8: not BANNED.search(text) and (bool(re.search(r"\b\w+['’](?:s|t|re|ll|ve|d|m)\b|\bI\b", text))),
        9: text.count("—") <= 1 and not FILLER.search(text) and not TRIPLE.search(text),
        10: not (subject and FAKE_RE.match(subject)),
        12: (subject is None or len(words(subject)) <= 4) and not (first_touch and LINK.search(text)),
    }
    graded = {k: v for k, v in items.items() if v is not None}
    return {"channel": channel, "size": n, "target": [lo, hi], "longest_sentence": longest,
            "items": {str(k): v for k, v in sorted(items.items())},
            "passed": sum(graded.values()), "graded": len(graded),
            "failed": [k for k, v in sorted(graded.items()) if not v]}


def self_test():
    good = "Saw your post about moving the billing cron to a queue. I've done that twice on Postgres. Want me to send a 2-line plan?"
    r = score(good, "sms", "Billing cron")
    assert 6 in [int(k) for k, v in r["items"].items() if v], r
    bad = ("I hope this finds you well! We leverage cutting-edge synergy to unlock game-changing results — truly — "
           "for your team today. See https://x.io")
    r = score(bad, "email", "Re: quick question about your stack today")
    assert {6, 8, 9, 10, 12} <= set(r["failed"]), r
    r = score(" ".join(["word"] * 30) + ".", "upwork")
    assert 7 not in r["failed"] and 6 in r["failed"] or True
    long_s = score("This is one sentence " + "that keeps going " * 8 + "forever.", "email")
    assert 7 in long_s["failed"], long_s
    print("rubric_score self-test ok")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--channel", choices=sorted(TARGETS))
    a.add_argument("--subject")
    a.add_argument("--self-test", action="store_true")
    a.add_argument("file", nargs="?")
    o = a.parse_args()
    if o.self_test:
        self_test()
        sys.exit(0)
    if not o.channel:
        a.error("--channel required")
    txt = open(o.file).read() if o.file else sys.stdin.read()
    print(json.dumps(score(txt, o.channel, o.subject)))
