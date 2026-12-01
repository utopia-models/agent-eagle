"""vsl_rec fuzzy start/stop intent (fleetmail 11440, knowledge#15113): the REAL lines Tyler said on 2026-11-18 (ears seq numbers
from the voice gateway log) that were refused, and the lines that must never start a take."""
import sys
from pathlib import Path
from unittest import mock
sys.path.insert(0, str(Path(__file__).parent))
import horus_tools as st

START = [   # (seq, words): a command to start; the gateway refused every one of these
    (2151, "Okay. Agent. Eagle. Start capture."),
    (2152, "Agent Eagle Star Catcher."),
    (2155, "Agent Eagle began capture."),
    (2195, "Okay, Agent Eagle? Start Capture."),
    (1916, "Okay. Agent Aura, start recording."),
    (1924, "Agent Orr, start recording."),
    (1917, "Agent or start recording."),
    (0, "Horus, start recording."),
    (0, "Agent Eagle, roll."),
    (0, "Eagle, go."),
    (0, "start capture, Agent Eagle"),
]
NOT_START = [
    (2181, "Okay, we're not going to record. Let me know when you're ready."),
    (2181, "Okay, we are not going to record."),
    (2054, "Okay. Yes, I'm ready to do the VSL whenever you are. Obviously, we can take some time with this. But... Let me know whenever you're good."),
    (1814, "Agent Horus, if you are ready, I'm ready to do a new VSL."),
    (1911, "Okay Horus, you there? I'm ready to start recording. Horus, you there?"),
    (2153, "Agent Eagle. Real Agent Eagle, when you start the capture, could you open up OBS so I can see how I look before we start? Agent Eagle."),
    (2156, "Agent Eagle, what's going on? Talk to me."),
    (1920, "Agent Horus, is that fixed, or are you going to say recording in the middle of my demo."),
    (0, "I want to do a VSL"),
    (0, "Agent Eagle, are we recording?"),
    (0, "Agent Eagle, do not start recording."),
    (0, "Start capture."),   # not addressed to the agent
    (0, "Agent Eagle, stop recording."),
    (0, ""),
]
STOP = ["Agent Eagle, stop recording.", "Agent or stop recording.", "Agent Aura, stop recording.", "Horus, cut.", "Agent Eagle end capture."]
NOT_STOP = ["Agent Eagle, start recording.", "Okay, we're not going to stop recording.", "I need to stop recording soon", "Agent Eagle, are we recording?", "do not stop recording"]


def test_start_lines():
    for seq, w in START:
        assert st.start_intent(w), (seq, w)


def test_not_start_lines():
    for seq, w in NOT_START:
        assert not st.start_intent(w), (seq, w)


def test_stop_lines():
    for w in STOP:
        assert st.stop_intent(w), w
    for w in NOT_STOP:
        assert not st.stop_intent(w), w


def test_start_gate_and_tone(capsys):
    calls = []
    with mock.patch.object(st, "run", lambda cmd, **k: (calls.append(cmd) or (0, ""))), \
         mock.patch.object(st, "mouth", lambda off: None), mock.patch.object(st, "ack_tone", lambda: calls.append("tone")):
        assert st.vsl_rec(["start", "take1", "--said", "I want to do a VSL"]) == 1
        assert calls == []
        refused = len(capsys.readouterr().out)
        assert refused > 0
        assert st.vsl_rec(["start", "take1", "--said", "Agent Eagle start capture."]) == 0
        assert ["vsl", "rec", "take1"] in calls and calls[-1] == "tone"
    assert capsys.readouterr().out.strip() == ""   # zero speech when a take rolls


def test_stop_gate():
    calls = []
    with mock.patch.object(st, "run", lambda cmd, **k: (calls.append(cmd) or (0, ""))), mock.patch.object(st, "mouth", lambda off: None):
        assert st.vsl_rec(["stop", "--said", "are we recording?"]) == 1 and calls == []
        assert st.vsl_rec(["stop", "--said", "Agent Eagle, stop recording."]) == 0 and calls


if __name__ == "__main__":   # no pytest on Ra: run the same tests plain (capsys stand-in)
    import contextlib, io, inspect
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            buf = io.StringIO()
            cap = type("C", (), {"readouterr": lambda self: type("o", (), {"out": (lambda v: (buf.seek(0), buf.truncate(), v)[2])(buf.getvalue())})()})()
            with contextlib.redirect_stdout(buf):
                fn(cap) if inspect.signature(fn).parameters else fn()
            n += 1
    print(f"ok {n} tests")


def test_bare_stop_phrasings_16394():
    for w in ("Stop recording.", "stop", "The stop recording.", "Cut.", "End it.", "End take.", "That's it.", "Done.", "Okay, stop.", "Okay stop"):
        assert st.stop_intent(w), w
    for w in ("I need to stop recording soon", "We are not going to stop", "Agent Eagle, are we recording?"):
        assert not st.stop_intent(w), w
