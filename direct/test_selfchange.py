import subprocess, tempfile, unittest
from pathlib import Path
import selfchange as sc


class T(unittest.TestCase):
    def test_guard_protects_safety_hook(self):
        for p in ("eagle/direct/snapshot.py", "eagle/direct/install-hook.sh", "x/.claude/settings.json", "eagle/direct/selfchange.py", "../etc/x", "control/a.py"):
            self.assertTrue(sc.guard([p]), p)
        self.assertEqual(sc.guard(["eagle/hunts/oneshots/hunt.py", "oneshot/on_take.py", "kit/eagle-eye.pin"]), [])

    def test_snapshot_and_rollback(self):
        with tempfile.TemporaryDirectory() as r, tempfile.TemporaryDirectory() as s:
            f = Path(r, "oneshot/a.txt"); f.parent.mkdir(); f.write_text("old")
            sid = sc.snapshot(r, ["oneshot/a.txt", "oneshot/new.txt"], s)
            f.write_text("new"); Path(r, "oneshot/new.txt").write_text("x")
            sc.rollback(r, sid, s)
            self.assertEqual(f.read_text(), "old"); self.assertFalse(Path(r, "oneshot/new.txt").exists())

    def test_land_refuses_protected_and_failing_tests(self):
        with tempfile.TemporaryDirectory() as r, tempfile.TemporaryDirectory() as s:
            g = lambda *a: subprocess.run(["git", "-C", r, *a], check=True, capture_output=True)
            g("init", "-q"); Path(r, "eagle/direct").mkdir(parents=True); Path(r, "oneshot").mkdir()
            Path(r, "eagle/direct/snapshot.py").write_text("a"); Path(r, "oneshot/a").write_text("a")
            g("add", "."); g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "i")
            sid = sc.snapshot(r, ["oneshot/a"], s)
            Path(r, "eagle/direct/snapshot.py").write_text("hooked out")
            with self.assertRaises(PermissionError):
                sc.land(r, "w", "t", "", snapdir=s)
            g("checkout", "--", "."); Path(r, "oneshot/a").write_text("b")
            with self.assertRaises(RuntimeError):
                sc.land(r, "w", "t", sid, test="false", snapdir=s)


if __name__ == "__main__":
    unittest.main()
