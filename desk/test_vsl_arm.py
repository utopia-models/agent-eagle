"""vsl_rec arm writes the mouth-off file and prints 'armed'; stop removes it."""
import io, sys, tempfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent))
import horus_tools as st


def test_arm_then_stop():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "vsl" / "mouth-off"
        with mock.patch.object(st, "MOUTH_OFF", f), mock.patch.object(st, "run", lambda *a, **k: (0, "")):
            buf = io.StringIO()
            with redirect_stdout(buf):
                assert st.vsl_rec(["arm"]) == 0
            assert buf.getvalue().strip() == "armed" and f.exists()
            with redirect_stdout(io.StringIO()):
                assert st.vsl_rec(["stop"]) == 0
            assert not f.exists()


def test_start_writes_file():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "mouth-off"
        with mock.patch.object(st, "MOUTH_OFF", f), mock.patch.object(st, "run", lambda *a, **k: (0, "")):
            with redirect_stdout(io.StringIO()):
                assert st.vsl_rec(["start", "t", "--said", "start recording"]) == 0
            assert f.exists()


if __name__ == "__main__":
    test_arm_then_stop(); test_start_writes_file(); print("ok")
