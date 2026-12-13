#!/usr/bin/env python3
"""Replay test (knowledge#14100): Tyler, 2026-11-16 09:29Z, said twice in one breath (and a third time 21:13Z):
"Eagle Live is too fucking big. It doesn't take up the bottom left half... It's too tall right now. In addition, Horus has
all these fucking browsers open... You were telling me OBS is running. OBS is not fucking running."

The situation is replayed against horus's own tools (horus_tools.py), with the laptop and Desk Horus faked at the
command boundary (fast.py / desk-input), so nothing touches a device:

  1. Eagle Live 960x1140 on the 1920x1200 panel (the whole left column): `laptop_state` must SAY it is too big / too tall
     and name the fix; a slot-sized Eagle Live must read OK.
  2. No obs64 process on the laptop: `laptop_state` must say "OBS NOT running" (read from the process list, now);
     with obs64 running it says "OBS running"; a failed read says UNKNOWN, never running.
  3. Browsers: `laptop_state` names browser processes on the laptop; `desk_do close-extra` closes every Desk Horus
     tab except the visible one (through deskd's `desk-input close TARGET`, which this change adds) and reads back.
  4. `laptop_do eagle-live-slot` puts Eagle Live back (half the screen each way, bottom-left) and checks the rect after.

Fails on main (laptop_state says nothing about Eagle Live's size, OBS or browsers; no eagle-live-slot, tabs or close-extra
verbs; deskd's CLI has no `close`). Passes with the change:

    python3 eagle/desk/test_eagle_live_obs_browsers.py
"""
import importlib.machinery
import importlib.util
import io
import os
import sys
import types
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.pop("HORUS_TOOLS_DRYRUN", None)
sys.path.insert(0, str(HERE))
import horus_tools as T  # noqa: E402
REAL_RUN = T.run

REPO = Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib"))
sys.modules.setdefault("websocket", types.SimpleNamespace(WebSocketException=Exception))   # deskd imports it at load
_loader = importlib.machinery.SourceFileLoader("deskd", str(REPO / "_infra/stream/desk/deskd"))
_spec = importlib.util.spec_from_loader("deskd", _loader)
D = importlib.util.module_from_spec(_spec)
_loader.exec_module(D)

MOON = ["101", "0", "0", "1920", "1140", "SDL_app", "Server Ra · Desk horus - Moonlight"]
TALL = ["202", "0", "0", "960", "1140", "Tauri Window", "Utopia Eagle Live"]   # what Tyler saw: the whole left column
SLOT = ["202", "0", "540", "960", "600", "Tauri Window", "Utopia Eagle Live"]   # the slot: bottom-left, half each way


class Laptop:
    """Fakes horus_tools.run at the command boundary: fast.py check/windows/ps, desk-input tabs/close."""

    def __init__(self, rows, procs="", ps_rc=0, tabs=None):
        self.rows, self.procs, self.ps_rc, self.tabs, self.calls = rows, procs, ps_rc, tabs, []

    def __call__(self, cmd, env=None, timeout=60, read=False):
        self.calls.append(cmd)
        if cmd[0] == "python3":
            verb = cmd[2]
            if verb == "check":
                return 0, "listener: ok 4242 dpi 1920x1200 (9 ms)"
            if verb == "windows":
                return 0, "\n".join("\t".join(r) for r in self.rows)
            if verb == "ps" and "Get-Process obs64" in cmd[3]:
                return self.ps_rc, self.procs
            if verb == "ps" and "SetWindowPos" in cmd[3]:
                self.rows = [SLOT if r[6] == "Utopia Eagle Live" else r for r in self.rows]
                return 0, "slot 0,540 960x600"
        if cmd[:2] == ["desk-input", "tabs"]:
            return 0, __import__("json").dumps(self.tabs)
        if cmd[:2] == ["desk-input", "close"]:
            self.tabs["tabs"] = [t for t in self.tabs["tabs"] if t["target"] != cmd[2]]
            return 0, ""
        raise AssertionError(f"unexpected command {cmd}")


def call(fn, args, fake):
    T.run, buf = fake, io.StringIO()
    with redirect_stdout(buf):
        rc = fn(args)
    return rc, buf.getvalue()


class EagleLiveSize(unittest.TestCase):
    def test_too_tall_eagle_live_is_said(self):
        rc, out = call(T.laptop_state, [], Laptop([TALL, MOON], "chrome 3"))
        self.assertIn("Eagle Live TOO BIG", out)
        self.assertIn("too tall", out)
        self.assertIn("laptop_do eagle-live-slot", out)

    def test_slot_eagle_live_reads_ok(self):
        _, out = call(T.laptop_state, [], Laptop([SLOT, MOON]))
        self.assertIn("Eagle Live OK (960x600 at 0,540)", out)

    def test_eagle_live_slot_puts_it_back_and_reads_it(self):
        fake = Laptop([TALL, MOON])
        rc, out = call(T.laptop_do, ["eagle-live-slot"], fake)
        self.assertEqual(rc, 0, out)
        self.assertIn("Eagle Live OK (960x600 at 0,540)", out)
        self.assertTrue(any(c[2] == "ps" and "window.json" in c[3] for c in fake.calls if c[0] == "python3"))


class ObsState(unittest.TestCase):
    def test_obs_not_running_is_said(self):
        _, out = call(T.laptop_state, [], Laptop([SLOT, MOON], "chrome 2"))
        self.assertIn("OBS NOT running", out)
        self.assertNotIn("OBS running", out)

    def test_obs_running_is_read_not_assumed(self):
        _, out = call(T.laptop_state, [], Laptop([SLOT, MOON], "obs64 1"))
        self.assertIn("OBS running", out)

    def test_failed_read_is_unknown_never_running(self):
        _, out = call(T.laptop_state, [], Laptop([SLOT, MOON], "", ps_rc=1))
        self.assertIn("OBS UNKNOWN", out)
        self.assertNotIn("OBS running", out)

    def test_process_read_runs_in_dry_run(self):   # the replay harness runs tools dry; a read must still read
        rec = []
        T.run = REAL_RUN
        saved, T.DRY = T.DRY, True
        try:
            orig = T.subprocess.run
            T.subprocess.run = lambda cmd, **k: rec.append(cmd) or types.SimpleNamespace(returncode=0, stdout="obs64 1", stderr="")
            self.assertEqual(T.procs(), {"obs64": 1})
        finally:
            T.subprocess.run, T.DRY = orig, saved
        self.assertTrue(rec)


class Browsers(unittest.TestCase):
    def test_laptop_browsers_are_named(self):
        _, out = call(T.laptop_state, [], Laptop([SLOT, MOON], "chrome 3\nmsedge 1"))
        self.assertIn("browsers: chrome x3, msedge x1", out)

    def test_close_extra_keeps_only_the_visible_tab(self):
        tabs = {"visible": "B", "tabs": [{"target": t, "title": t, "url": "http://x/" + t} for t in "ABCD"]}
        fake = Laptop([], tabs=tabs)
        rc, out = call(T.desk_do, ["close-extra"], fake)
        self.assertEqual(rc, 0, out)
        self.assertEqual([t["target"] for t in fake.tabs["tabs"]], ["B"])
        self.assertIn("now has 1 tab", out)

    def test_close_extra_refuses_to_guess(self):
        tabs = {"visible": None, "tabs": [{"target": "A"}, {"target": "B"}]}
        fake = Laptop([], tabs=tabs)
        rc, out = call(T.desk_do, ["close-extra"], fake)
        self.assertEqual(rc, 1)
        self.assertEqual(len(fake.tabs["tabs"]), 2)

    def test_deskd_cli_has_close(self):
        got = []
        d = object.__new__(D.Desk)
        d.handle = lambda req, who=None: got.append(req) or {"ok": True, "ms": 1.0}
        rc, _, err = d.cli(["close", "T1"])
        self.assertEqual((rc, got), (0, [{"verb": "close", "target": "T1"}]), err)
        self.assertIn("close", D.WRITE_VERBS)   # a non-owner may not close the owner's tabs


if __name__ == "__main__":
    unittest.main(verbosity=2)
