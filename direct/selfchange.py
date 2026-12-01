#!/usr/bin/env python3
"""selfchange.py: Eagle changes its own Eagle Eye / one-shot kits on the spot (T-002262, fleet#2097 rows 10,17,19).

  selfchange.py snapshot  --repo R --paths P...          copy the files to a snapshot dir, print its id (rollback point)
  selfchange.py land      --repo R --what W --words "<Tyler>" --snapshot ID [--test CMD] [--no-merge]
                          guard -> test -> branch+commit -> PR -> merge -> log via changes.py
  selfchange.py rollback  --repo R --snapshot ID         restore the snapshotted files

Guard: only eagle/, oneshot/, kit/ may change; the safety hook (eagle/direct/snapshot.py, install-hook.sh, settings.json,
selfchange.py itself, .github, tests) can never be edited by a self-change. A change is refused if the tests fail.
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys, time
from pathlib import Path

ALLOWED = ("eagle/", "oneshot/", "kit/")
PROTECTED = ("eagle/direct/snapshot.py", "eagle/direct/install-hook.sh", "eagle/direct/selfchange.py",
             "eagle/direct/test_selfchange.py", "eagle/direct/test_snapshot.py", ".claude/", ".github/")
SNAPDIR = Path(os.environ.get("EAGLE_SNAPSHOTS") or Path.home() / ".cache/eagle-selfchange")


def guard(paths):
    """Return a list of refusals (empty = allowed)."""
    bad = []
    for p in paths:
        n = os.path.normpath(p)
        if n.startswith("..") or os.path.isabs(n):
            bad.append(f"{p}: outside repo")
        elif n.endswith("settings.json") or any(n == q.rstrip("/") or n.startswith(q) for q in PROTECTED):
            bad.append(f"{p}: protected safety file")
        elif not n.startswith(ALLOWED):
            bad.append(f"{p}: not under {'|'.join(ALLOWED)}")
    return bad


def snapshot(repo, paths, snapdir=None):
    repo = Path(repo); bad = guard(paths)
    if bad:
        raise PermissionError("; ".join(bad))
    sid = time.strftime("%Y%m%dT%H%M%S")
    d = Path(snapdir or SNAPDIR) / sid
    for p in paths:
        src = repo / p
        if src.exists():
            (d / p).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, d / p)
    (d / "MANIFEST.json").write_text(json.dumps({"paths": list(paths), "existed": [(repo / p).exists() for p in paths]}))
    return sid


def rollback(repo, sid, snapdir=None):
    d = Path(snapdir or SNAPDIR) / sid
    m = json.loads((d / "MANIFEST.json").read_text())
    for p, ex in zip(m["paths"], m["existed"]):
        if guard([p]):
            continue
        t = Path(repo) / p
        if ex:
            shutil.copy2(d / p, t)
        elif t.exists():
            t.unlink()
    return m["paths"]


def changed(repo):
    out = subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True, check=True).stdout
    return [l[3:].split(" -> ")[-1] for l in out.splitlines()]


def land(repo, what, words, sid, test=None, merge=True, snapdir=None, run=subprocess.run):
    repo = str(repo); files = changed(repo)
    if not files:
        raise ValueError("nothing changed")
    bad = guard(files)
    if bad:
        rollback(repo, sid, snapdir) if sid else None
        raise PermissionError("refused, not landed: " + "; ".join(bad))
    if test:
        t = run(test, shell=True, cwd=repo, capture_output=True, text=True)
        if t.returncode:
            raise RuntimeError("tests failed, not landed:\n" + (t.stdout + t.stderr)[-600:])
    br = "eagle/self-" + time.strftime("%Y%m%d-%H%M%S")
    g = lambda *a: run(["git", "-C", repo, *a], capture_output=True, text=True, check=True).stdout
    g("checkout", "-q", "-b", br); g("add", "--", *files)
    g("commit", "-q", "-m", f"eagle self-change: {what}\n\nTyler: {words}")
    g("push", "-q", "-u", "origin", br)
    pr = run(["gh", "pr", "create", "-R", os.environ.get("EAGLE_REPO", "utopia-models/fleet"), "--head", br, "--title",
              f"eagle self-change: {what}"[:120], "--body", f"Tyler: {words}\nSnapshot: {sid}"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    if merge:
        run(["gh", "pr", "merge", pr, "--squash", "--delete-branch"], cwd=repo, check=True)
    sys.path.insert(0, str(Path(__file__).parent))
    import changes
    changes.log(what, f"snapshot {sid}", pr, words)
    return pr


def main(argv):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("snapshot", "land", "rollback"):
        s = sub.add_parser(n); s.add_argument("--repo", default=".")
    sub.choices["snapshot"].add_argument("--paths", nargs="+", required=True)
    l = sub.choices["land"]; l.add_argument("--what", required=True); l.add_argument("--words", required=True)
    l.add_argument("--snapshot", default=""); l.add_argument("--test"); l.add_argument("--no-merge", action="store_true")
    sub.choices["rollback"].add_argument("--snapshot", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "snapshot": print(snapshot(a.repo, a.paths))
        elif a.cmd == "rollback": print("\n".join(rollback(a.repo, a.snapshot)))
        else: print(land(a.repo, a.what, a.words, a.snapshot, a.test, not a.no_merge))
    except (PermissionError, RuntimeError, ValueError) as e:
        print(e, file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
