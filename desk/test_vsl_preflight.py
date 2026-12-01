"""knowledge#16220: the preflight blocks a take on a black frame / missing dir / wrong mic; mid-take level alarm."""
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_preflight as pf

OK = {"ra_dir_ok": True, "laptop_dir_ok": True, "mic": "DJI Mic 2", "luma": 80.0, "scene": "VSL"}


def test_good_passes():
    assert pf.judge_preflight(OK) == []


def test_black_frame_blocks():
    assert any("BLACK FRAME" in b for b in pf.judge_preflight({**OK, "luma": 0.4}))


def test_missing_dirs_block():
    b = pf.judge_preflight({**OK, "ra_dir_ok": False, "laptop_dir_ok": False})
    assert any("RA TAKE DIR" in x for x in b) and any("LAPTOP OUTPUT DIR" in x for x in b)


def test_wrong_or_unknown_mic_and_no_frame_block():
    assert any("WRONG MIC" in b for b in pf.judge_preflight({**OK, "mic": "Laptop array"}))
    assert any("MIC UNKNOWN" in b for b in pf.judge_preflight({**OK, "mic": None}))
    assert any("NO TEST FRAME" in b for b in pf.judge_preflight({**OK, "luma": None}))


def test_wrong_scene_blocks_unread_scene_does_not():
    assert any("WRONG SCENE" in b for b in pf.judge_preflight({**OK, "scene": "Moonlight"}))
    assert pf.judge_preflight({**OK, "scene": None}) == []


def test_midtake_level():
    assert "DEAD" in pf.midtake_level(-70.0) and "DEAD" in pf.midtake_level(None)
    assert "CLIPPING" in pf.midtake_level(0.0)
    assert pf.midtake_level(-6.0) == ""


def test_luma_measures_a_real_black_frame(tmp_path):
    black, grey = tmp_path / "b.png", tmp_path / "g.png"
    for f, c in ((black, "black"), (grey, "gray")):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c={c}:s=64x64", "-frames:v", "1", str(f)], check=True)
    assert pf.luma(black) < pf.LUMA_MIN < pf.luma(grey)
