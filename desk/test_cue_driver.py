"""cue_driver: the act grammar, and that no speech path is left (knowledge#15113)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import cue_driver as cd



def test_act_grammar():
    assert cd.parse_act("click tab2 ; click fleet-beat 10") == [("tab", 2), ("fleet-beat", 10)]


def test_no_speech_path_is_left():
    for name in ("find_cue", "score", "feed", "tail_live", "replay"):
        assert not hasattr(cd, name), name
    assert not hasattr(cd.Driver, "on_text")
