#!/usr/bin/env python3
"""knowledge#15102: quick_edit edits a live file in place, reads it back, and commits as the fleet bot in the BACKGROUND.
Uses a throwaway git repo as the allowed root; nothing is pushed (HORUS_EDIT_NOPUSH=1).   python3 test_quick_edit_15102.py"""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = str(HERE / "bin" / "quick_edit")


class QuickEdit(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.repo = self.d / "repo"
        self.repo.mkdir()
        g = lambda *c: subprocess.run(["git", "-C", str(self.repo), *c], check=True, capture_output=True)  # noqa: E731
        g("init", "-q"); g("config", "user.name", "x"); g("config", "user.email", "x@x")
        (self.repo / "post.md").write_text("Job: Senior Engineer\nRate: $50\n")
        (self.repo / "other.txt").write_text("keep\n")
        g("add", "-A"); g("commit", "-q", "-m", "seed")
        self.env = {**os.environ, "HORUS_EDIT_ROOTS": str(self.repo), "HORUS_EDIT_NOPUSH": "1", "HOME": str(self.d)}

    def qe(self, *a):
        t = time.time()
        p = subprocess.run([sys.executable, TOOL, *a], capture_output=True, text=True, env=self.env)
        return p.returncode, p.stdout, time.time() - t

    def test_edit_visible_at_once_commit_in_background_as_bot(self):
        (self.repo / "other.txt").write_text("dirty, must not be committed\n")
        rc, out, secs = self.qe(str(self.repo / "post.md"), "--old", "$50", "--new", "$65", "--msg", "rate to 65")
        self.assertEqual(rc, 0, out)
        self.assertIn("$65", (self.repo / "post.md").read_text())
        self.assertLess(secs, 5)
        for _ in range(50):   # the detached commit lands
            r = subprocess.run(["git", "-C", str(self.repo), "log", "-1", "--format=%an|%ae|%s"], capture_output=True, text=True)
            if "rate to 65" in r.stdout:
                break
            time.sleep(0.1)
        self.assertEqual(r.stdout.strip(), "utopia-models-fleet[bot]|301601089+utopia-models-fleet[bot]@users.noreply.github.com|rate to 65")
        files = subprocess.run(["git", "-C", str(self.repo), "show", "--name-only", "--format=", "HEAD"], capture_output=True, text=True).stdout.split()
        self.assertEqual(files, ["post.md"])   # never git add -A: the dirty file stays out

    def test_refuses_outside_roots_and_ambiguous_text(self):
        rc, out, _ = self.qe("/etc/hostname", "--old", "a", "--new", "b")
        self.assertEqual(rc, 1); self.assertIn("not under an editable root", out)
        (self.repo / "two.txt").write_text("x x\n")
        rc, out, _ = self.qe(str(self.repo / "two.txt"), "--old", "x", "--new", "y")
        self.assertEqual(rc, 1); self.assertIn("occurs 2 times", out)
        self.assertEqual((self.repo / "two.txt").read_text(), "x x\n")


if __name__ == "__main__":
    unittest.main()
