"""laptop_audio_check (knowledge#14779): PASS only on a measured level above -40 dBFS with voice-v3 having spoken."""
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent))
import horus_tools as st

OK = "accepted (waits 0 s for quiet)"


def test_loud_passes():
    ok, line = st.audio_verdict("peak_dbfs=-12.3 rms_dbfs=-30.1 ms=7000 dev=default", OK)
    assert ok and line.startswith("PASS") and "-12.3" in line


def test_muted_fails_with_the_level():
    ok, line = st.audio_verdict("peak_dbfs=-71.0 rms_dbfs=-80.0 ms=7000", OK)
    assert not ok and line.startswith("FAIL") and "-71.0" in line


def test_silence_floor_fails():
    ok, line = st.audio_verdict("peak_dbfs=-120.0 rms_dbfs=-120.0 ms=7000", OK)
    assert not ok


def test_refused_say_never_passes_even_if_loud():   # Tyler talking in the room would be a loud mic
    ok, line = st.audio_verdict("peak_dbfs=-5.0 rms_dbfs=-20.0 ms=7000", "refused: mouth off")
    assert not ok and "mouth off" in line


def test_no_level_fails():
    ok, line = st.audio_verdict("record failed: waveInOpen 2", OK)
    assert not ok and line.startswith("FAIL")


def run_tool(rec, say_status):
    d = Path(tempfile.mkdtemp())
    with mock.patch.object(st, "DRY", False), mock.patch.object(st, "AUDIO_LAST", d / "last.json"), \
         mock.patch.object(st, "fast", lambda *a: rec), mock.patch.object(st, "say_to_room", lambda: say_status), \
         mock.patch.object(st.time, "sleep", lambda _s: None):
        rc = st.laptop_audio_check([])
        return rc, json.loads((d / "last.json").read_text()), d / "last.json"


def test_tool_records_result_and_state_reads_it_back():
    rc, rec, path = run_tool((0, "peak_dbfs=-20.0 rms_dbfs=-40.0 ms=7000"), OK)
    assert rc == 0 and rec["verdict"] == "PASS"
    with mock.patch.object(st, "AUDIO_LAST", path):
        assert "audio check PASS" in st.audio_last() and "ago" in st.audio_last()
    rc, rec, _ = run_tool((0, "peak_dbfs=-90.0 rms_dbfs=-95.0 ms=7000"), OK)
    assert rc == 1 and rec["verdict"] == "FAIL"
    rc, rec, _ = run_tool((1, "HTTP 500: record failed"), OK)
    assert rc == 1 and rec["verdict"] == "FAIL"


def test_never_run_says_so():
    with mock.patch.object(st, "AUDIO_LAST", Path("/nonexistent/x.json")):
        assert "never run" in st.audio_last()
