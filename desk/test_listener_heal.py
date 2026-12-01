#!/usr/bin/env python3
"""The 2026-11-21 18:06-18:09 MST laptop outage, as a replay. heal() (laptop_fix / laptop_state / laptop_do) force-killed every
eth-listen process and then started `eagle-listen`, a task that did not exist on ETH yet, with -ErrorAction SilentlyContinue:
the working listener died and nothing replaced it ("listener closed the connection with no answer", laptop_fix "still down
after restart"). heal() now sends laptop/eth-listener-heal.ps1, the same file the laptop's watchdog runs.
`ssh` is a stub on PATH that records the PowerShell it was sent and answers like the laptop; fast.py is a stub too.
python3 test_listener_heal.py"""
import base64
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAL = HERE.parent / "laptop" / "eth-listener-heal.ps1"
SELFHEAL = HERE.parent / "laptop" / "eth-selfheal.ps1"
SETUP = HERE.parent / "laptop" / "eth-fast-setup.sh"
TUNNEL = HERE.parent / "laptop" / "eth-tunnel.service"

SSH = """#!/usr/bin/env python3
import base64, os, sys
enc = sys.argv[-1].split("-EncodedCommand ", 1)[1]
open(os.environ["SSH_GOT"], "w").write(base64.b64decode(enc).decode("utf-16-le"))
print(os.environ["SSH_SAYS"])
"""
FAST = """#!/usr/bin/env python3
import os, sys
print("listener: ok 4242 dpi 1920x1200 (40 ms)" if os.environ["FAST_UP"] == "1" else "listener: DOWN no answer")
sys.exit(0 if os.environ["FAST_UP"] == "1" else 1)
"""


def run_fix(says, up="1"):
    d = Path(tempfile.mkdtemp())
    (d / "ssh").write_text(SSH); (d / "ssh").chmod(0o755)
    (d / "fast.py").write_text(FAST)
    env = {**os.environ, "PATH": f"{d}:{os.environ['PATH']}", "SSH_GOT": str(d / "got.ps1"), "SSH_SAYS": says,
           "FAST_UP": up, "HORUS_FAST": str(d / "fast.py"), "HORUS_FIX_S": "3", "HOME": str(d)}
    env.pop("HORUS_TOOLS_DRYRUN", None)
    p = subprocess.run([sys.executable, str(HERE / "bin" / "laptop_fix")], capture_output=True, text=True, env=env, timeout=60)
    got = (d / "got.ps1").read_text() if (d / "got.ps1").exists() else ""
    return p.returncode, p.stdout + p.stderr, got


class Heal(unittest.TestCase):
    def test_sends_the_shared_heal_script_not_a_blanket_kill(self):
        rc, out, got = run_fix("fixed :8765 wedged: pid 9024 holds the port; restarted via eagle-listen in 900 ms\nok :8766 answers")
        self.assertEqual(rc, 0, out)
        self.assertIn("function Repair-EthListener", got)
        self.assertEqual(got.strip().splitlines()[1:], HEAL.read_text().strip().splitlines())   # the file, verbatim
        # the 18:06 bug: kill every eth-listen process regardless of whether it answers
        self.assertNotRegex(got, r"CommandLine -like '\*eth-listen\.ps1\*'.*Stop-Process")
        self.assertIn("restarted via eagle-listen", out)

    def test_missing_task_is_a_loud_failure(self):
        rc, out, _ = run_fix("FAIL :8765 dead: nothing listens on the port; no scheduled task among eagle-listen, scout-listen (run eth-fast-setup.sh)",
                             up="0")
        self.assertEqual(rc, 1)
        self.assertIn("no scheduled task among eagle-listen, scout-listen", out)


class HealScript(unittest.TestCase):
    """PowerShell does not run on Ra: pin the order of operations the outage depended on."""
    s = HEAL.read_text()

    def body(self):
        return self.s[self.s.index("function Repair-EthListener"):]

    def test_answering_listener_is_left_alone_before_any_kill(self):
        b = self.body()
        self.assertLess(b.index("Test-EthPort $Port $PingS"), b.index("Stop-Process"))
        self.assertIn('return "ok :$Port answers"', b)

    def test_kills_the_port_owner_not_every_listener(self):
        b = self.body()
        self.assertIn("Get-NetTCPConnection -State Listen -LocalPort $Port", b)
        self.assertNotIn("CommandLine", b)

    def test_falls_back_to_scout_names_and_stops_before_start(self):
        # string keys: an [ordered] dictionary indexed by an int is positional, $EthListeners[8765] was $null (18:35 live test)
        self.assertIn("'8765' = @('eagle-listen', 'scout-listen')", self.s)
        self.assertIn("'8766' = @('eagle-eye', 'scout-eye')", self.s)
        self.assertNotRegex(self.s, r"\[ordered\]@\{\s*\d")
        b = self.body()
        self.assertLess(b.index("Stop-ScheduledTask"), b.index("Start-ScheduledTask"))
        self.assertIn("no scheduled task among", b)

    def test_reads_the_port_back(self):
        b = self.body()
        self.assertGreater(b.index("Test-EthPort $Port 2"), b.index("Start-ScheduledTask"))


class Watchdog(unittest.TestCase):
    def test_selfheal_uses_the_same_repair_every_10s_and_logs_the_cause(self):
        s = SELFHEAL.read_text()
        self.assertIn(". (Join-Path $PSScriptRoot 'eth-listener-heal.ps1')", s)
        self.assertIn("Repair-EthListener ([int]$port) $EthListeners[$port]", s)
        self.assertIn("eth-selfheal.log", s)
        self.assertRegex(s, r"Start-Sleep 10\b")
        # 2 pings x 4 s + 0.5 s + 10 s pass + <= 15 s restart read-back stays inside the 30 s budget in the normal case
        self.assertIn("[int]$PingS = 4", HEAL.read_text())

    def test_listener_repair_is_not_take_guarded(self):
        s = SELFHEAL.read_text()
        loop = s[s.index("foreach ($port in $EthListeners.Keys)"):s.index("foreach ($k in $items.Keys)")]
        self.assertNotIn("$rec", loop)

    def test_setup_installs_the_watchdog_and_removes_duplicates(self):
        s = SETUP.read_text()
        copy = next(l for l in s.splitlines() if l.startswith('scp -q "$D/eth-listen.ps1"'))
        self.assertIn("eth-listener-heal.ps1", copy)
        self.assertIn("eth-selfheal.ps1", copy)
        # step 2 as -EncodedCommand outgrew cmd.exe's 8191 chars ("The command line is too long.", 18:30): it runs as a file
        self.assertIn("-File C:/Users/Public/eth-fast-setup-step.ps1", s)
        self.assertFalse([l for l in s.splitlines() if "ssh " in l and "-EncodedCommand" in l and not l.lstrip().startswith("#")])
        self.assertIn("Reg horus-eth-selfheal", s)
        self.assertRegex(s, r"foreach \(\$n in 'scout-listen', 'scout-eye'\).*Unregister-ScheduledTask")

    def test_tunnel_fails_a_connect_in_10s(self):
        exec_line = next(l for l in TUNNEL.read_text().splitlines() if l.startswith("ExecStart="))
        self.assertIn("-o ConnectTimeout=10", exec_line)


if __name__ == "__main__":
    unittest.main()
