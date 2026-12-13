#!/usr/bin/env python3
"""knowledge#14460: laptop_do's fixed verbs read back from the listener (no screenshot), retry once, say the failure in one
sentence, and log their ms. fast.py is replaced by a stub that answers like the listener's POST /verb.   python3 test_laptop_do_14460.py"""
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
LISTEN = HERE.parent / "laptop" / "eth-listen.ps1"
SETUP = HERE.parent / "laptop" / "eth-fast-setup.sh"
STUB = """#!/usr/bin/env python3
import sys, os
n = os.environ["STUB_N"]; c = int(open(n).read() or 0) if os.path.exists(n) else 0; open(n, "w").write(str(c + 1))
open(os.environ["STUB_LOG"], "a").write(" ".join(sys.argv[1:]) + "\\n")
ok = os.environ["STUB_MODE"] == "ok" or (os.environ["STUB_MODE"] == "retry" and c >= 1)
print("ok front=Zoom (round trip 12 ms)" if ok else "FAIL asked 'Zoom', front is 'Notepad' ()")
sys.exit(0 if ok else 1)
"""


class LaptopDo(unittest.TestCase):
    def run_do(self, mode, *args):
        d = Path(tempfile.mkdtemp())
        stub = d / "fast.py"; stub.write_text(STUB)
        env = {**os.environ, "STUB_MODE": mode, "STUB_N": str(d / "n"), "STUB_LOG": str(d / "log"),
               "HORUS_LAPTOP_TIMINGS": str(d / "t.jsonl"), "HOME": str(d), "HORUS_FAST": str(stub)}
        p = subprocess.run([sys.executable, str(HERE / "bin" / "laptop_do"), *args], capture_output=True, text=True, env=env, timeout=60)
        log = (d / "log").read_text() if (d / "log").exists() else ""
        t = (d / "t.jsonl").read_text() if (d / "t.jsonl").exists() else ""
        return p.returncode, p.stdout, log, t

    def test_focus_reads_back_in_one_call(self):
        rc, out, log, t = self.run_do("ok", "focus", "Zoom")
        self.assertEqual(rc, 0, out)
        self.assertIn("front window now: Zoom", out)
        self.assertEqual(log.count("verb focus Zoom"), 1)
        self.assertNotIn("shot", log)
        self.assertEqual(json.loads(t.splitlines()[0])["verb"], "focus")

    def test_mismatch_retries_once_then_says_it(self):
        rc, out, log, _ = self.run_do("fail", "close", "Zoom")
        self.assertEqual(rc, 1)
        self.assertEqual(log.count("verb close Zoom"), 2)
        self.assertIn("did not take", out)
        self.assertEqual(len(out.strip().splitlines()), 1)

    def test_retry_succeeds_second_time(self):
        rc, out, log, _ = self.run_do("retry", "focus", "Zoom")
        self.assertEqual(rc, 0, out)
        self.assertEqual(log.count("verb focus Zoom"), 2)


class Listener(unittest.TestCase):
    """The PowerShell cannot run here; pin the properties the issue's bugs depend on."""
    s = LISTEN.read_text(encoding="utf-8")

    def test_type_is_data_not_keystroke_syntax(self):
        self.assertIn("function TypeText", self.s)
        self.assertRegex(self.s, r"'type'\s+\{ TypeText \$a \}")
        self.assertNotIn("'+^%~(){}[]'.Contains", self.s)

    def test_one_bad_action_cannot_kill_the_listener(self):
        self.assertRegex(self.s, r"try \{ switch \(\$c\)")
        self.assertIn("action error", self.s)

    def test_verb_route_and_close_guards_eagle_live(self):
        self.assertIn("'POST /verb'", self.s)
        self.assertIn("Eagle Live is never closed", self.s)

    def test_scheduled_task_trigger_is_one_flat_array(self):
        self.assertRegex(SETUP.read_text(), r"\$t = @\(\(New-ScheduledTaskTrigger -AtLogOn[^\n]*Minutes 5\)\)\)")


if __name__ == "__main__":
    unittest.main()
