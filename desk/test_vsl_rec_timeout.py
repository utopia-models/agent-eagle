"""vsl_rec: a vsl timeout prints one line and returns 1, never a traceback."""
import subprocess
import sys
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent))
import horus_tools as st


def boom(cmd, **kw):
    raise subprocess.TimeoutExpired(cmd, kw.get("timeout", 30))


def test_status_timeout(capsys):
    with mock.patch.object(st, "run", boom):
        assert st.vsl_rec(["status"]) == 1
    out = capsys.readouterr().out
    assert out.strip() == "vsl: OBS UNKNOWN (laptop unreachable, vsl status timed out after 30 s)"


if __name__ == "__main__":
    import io, contextlib
    class C:
        def readouterr(self): return type("o", (), {"out": buf.getvalue()})
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        pass
    buf = io.StringIO()
    with mock.patch.object(st, "run", boom), contextlib.redirect_stdout(buf):
        rc = st.vsl_rec(["status"])
    assert rc == 1 and buf.getvalue().strip() == "vsl: OBS UNKNOWN (laptop unreachable, vsl status timed out after 30 s)", buf.getvalue()
    print("ok")


def test_dry_run_gate(capsys):
    assert st.vsl_rec(["start", "dryrun-x", "--dry-run", "--order", "no issue"]) == 1
    assert st.vsl_rec(["start", "real", "--dry-run", "--order", "knowledge#15113"]) == 1
    assert st.vsl_rec(["start", "real", "--said", "hello"]) == 1
    assert st.DRY_ORDER.search("knowledge#15113 Architect order")
