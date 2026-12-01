import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_laptop as vl


def run(lines):
    st = {}
    return [vl.camera_waiting(x, st) for x in lines], st


def test_luma_zero_is_waiting_not_broken():
    out, st = run(["BROKEN  camera picture: mean luma 0.0/255: black (a closed shutter)", "vsl check: BROKEN: camera picture"])
    assert out[0] == "WAITING  camera picture: " + vl.WAIT_MSG
    assert out[1].startswith("vsl check: ALL WORKS") and st["only"]


def test_other_breakage_stays_broken():
    out, st = run(["BROKEN  camera picture: mean luma 0/255", "vsl check: BROKEN: camera picture, mic"])
    assert out[1] == "vsl check: BROKEN: mic" and not st["only"]


def test_dim_but_nonzero_luma_stays_broken():
    out, _ = run(["BROKEN  camera picture: mean luma 12.0/255: black"])
    assert out[0].startswith("BROKEN")
