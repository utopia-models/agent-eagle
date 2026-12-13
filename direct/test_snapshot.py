"""Replay test for the Eagle snapshot (knowledge#17904). Fails on a snapshot older than 2 minutes."""
import json, tempfile, unittest
from pathlib import Path
import changes, snapshot

T0 = 1_000_000.0
OK = {"queue": lambda: {"jobs": [{"key": "9263", "title": "t", "state": "waiting", "label": "Intro sends in 10:00", "remaining_s": 600}], "counts": {"waiting": 1}},
      "eagle_live": lambda: {"slug": "9263", "row": 3, "armed": False},
      "obs": lambda: {"recording": False, "state": "idle", "scene": "VSL"},
      "contract": lambda: {"version": 12, "sha": "26ba9c61d3be"},
      "domains": lambda: {"path": "x", "lines": [f"l{i}" for i in range(20)]}}


class T(unittest.TestCase):
    def test_fresh_passes_and_renders_every_part(self):
        s = snapshot.build(OK, now=lambda: T0)
        self.assertEqual(snapshot.check_fresh(s, now=lambda: T0 + 30), [])
        r = snapshot.render(s, now=lambda: T0 + 30)
        for part in ("waiting=1", "9263", "idle, scene VSL", "sha=26ba9c61d3be", "l19"):
            self.assertIn(part, r)

    def test_snapshot_older_than_2_min_fails(self):
        s = snapshot.build(OK, now=lambda: T0)
        self.assertTrue(snapshot.check_fresh(s, now=lambda: T0 + 121))
        self.assertEqual(snapshot.check_fresh(s, now=lambda: T0 + 119), [])

    def test_one_stale_section_fails(self):
        s = snapshot.build(OK, now=lambda: T0 + 200)
        s["obs"]["read_at"] = T0
        self.assertEqual(snapshot.check_fresh(s, now=lambda: T0 + 201), ["obs: read_at older than 120s"])

    def test_unreadable_source_is_marked_not_guessed(self):
        bad = dict(OK, obs=lambda: (_ for _ in ()).throw(ConnectionRefusedError("no obs")))
        s = snapshot.build(bad, now=lambda: T0)
        self.assertIn("unreadable: ConnectionRefusedError", snapshot.render(s, now=lambda: T0))

    def test_hook_json_shape(self):
        s = snapshot.build(OK, now=lambda: T0)
        out = json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": snapshot.render(s, now=lambda: T0)}})
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_change_log_appends_one_line_each(self):
        p = Path(tempfile.mkdtemp()) / "eagle-changes.jsonl"
        changes.log("intro row 2 shortened", "a b c", "a b", "cut that down", path=p)
        changes.log("take type", "intro", "entire", "do the entire one", path=p)
        rows = [json.loads(x) for x in p.read_text().splitlines()]
        self.assertEqual(len(rows), 2)
        self.assertEqual(set(rows[0]), {"ts", "what", "before", "after", "tyler_words"})
        with self.assertRaises(ValueError):
            changes.log("", "", "", "", path=p)


if __name__ == "__main__":
    unittest.main()
