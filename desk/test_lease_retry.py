"""lease_retry: take a free lease once and retry once; never take one another agent holds."""
import sys
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent))
import horus_tools as st

REF = (1, "desk-input: refused: REFUSED: desk is free but horus has not taken it (default owner architect), so nothing was sent")


def fake(status):
    calls = []
    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[:2] == ["device-lease", "status"]:
            return 0, status
        return 0, "taken"
    return run, calls


def test_free_takes_and_retries():
    run, calls = fake("desk        free         default owner architect\n")
    with mock.patch.object(st, "run", run), mock.patch.object(st, "DRY", False):
        assert st.lease_retry(REF, lambda: (0, "ok")) == (0, "ok")
    assert ["device-lease", "take", "desk"] in calls


def test_held_by_other_stops():
    run, calls = fake("desk        architect    since 1\n")
    with mock.patch.object(st, "run", run), mock.patch.object(st, "DRY", False):
        rc, out = st.lease_retry(REF, lambda: (0, "ok"))
    assert rc == 1 and "held by architect" in out and ["device-lease", "take", "desk"] not in calls


def test_other_failure_untouched():
    assert st.lease_retry((1, "boom"), lambda: (0, "ok")) == (1, "boom")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
