"""Eagle's take loop (#16114): load the next package within one poll of OBS stopping, show nothing mid-take."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_loop as vl

Q = [{"slug": "a"}, {"slug": "b"}]


def fake(states, log):
    it = iter(states)
    def run(cmd, timeout=0):
        name = Path(cmd[1] if cmd[0].endswith(("python3", "python")) or "python" in cmd[0] else cmd[0]).name
        if name == "vsl_rec":
            return 0, next(it)
        log.append(" ".join(Path(c).name for c in cmd))
        return 0, "ok"
    return run


def test_obs_state():
    assert vl.obs_state("vsl: OBS UNKNOWN (laptop unreachable)", 1)[0] == "unknown"
    assert vl.obs_state("vsl: not recording")[0] == "stopped"
    assert vl.obs_state("vsl: recording a.mkv")[0] == "recording"


def test_mid_take_shows_nothing():
    log = []
    rc, msg = vl.load(fake(["vsl: recording a.mkv"], log), queue_fn=lambda: Q)
    assert rc == 1 and "held" in msg and log == []


def test_unknown_counts_as_recording():
    log = []
    rc, _ = vl.load(fake(["vsl: OBS UNKNOWN (x)"], log), queue_fn=lambda: Q)
    assert rc == 1 and log == []


def test_stop_loads_next_without_a_phrase(tmp_path):
    log = []
    states = ["vsl: recording a.mkv", "vsl: recording a.mkv", "vsl: not recording", "vsl: not recording"]
    run = fake(states, log)
    rc = vl.watch(run, sleep=lambda s: None, max_polls=3, queue_fn=lambda: Q, state_path=tmp_path / "n.json")
    assert rc == 0
    assert json.loads((tmp_path / "n.json").read_text())["slug"] == "b"   # a was just recorded
    assert any(l.startswith("eagle_live_push") for l in log) and "laptop_do open eagle" in log
    assert any("vsl_slot.py done a" in l for l in log)


def test_no_load_when_nothing_was_recording(tmp_path):
    log = []
    vl.watch(fake(["vsl: not recording"] * 3, log), sleep=lambda s: None, max_polls=3, queue_fn=lambda: Q, state_path=tmp_path / "n.json")
    assert log == []
