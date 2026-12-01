"""B8 (knowledge#16078): a take with silence or the wrong mic fails QA; a good one passes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_qa as q

GOOD = {"audio": True, "mean": -22.0, "max": -3.0, "duration": 120.0, "silence": 8.0}


def test_good_take_passes():
    assert q.judge_audio(GOOD, "DJI Mic 2") == []


def test_silent_take_fails():
    assert any("SILENT" in b for b in q.judge_audio({**GOOD, "max": -70.0}))


def test_mostly_silence_fails():
    assert any("SILENCE" in b for b in q.judge_audio({**GOOD, "silence": 90.0}))


def test_room_mic_fails_on_level():
    assert any("WRONG MIC" in b for b in q.judge_audio({**GOOD, "mean": -52.0, "max": -30.0}))


def test_wrong_mic_name_fails():
    assert any("WRONG MIC" in b for b in q.judge_audio(GOOD, "Laptop Microphone Array"))


def test_no_audio_fails():
    assert q.judge_audio({**GOOD, "audio": False}) == ["NO AUDIO STREAM"]
