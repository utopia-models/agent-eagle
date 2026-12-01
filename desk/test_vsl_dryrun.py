"""vsl_dryrun reports (never fixes): a minimized laptop Chrome window, a BROKEN check line or a failing QA is a FAIL with the reason."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_dryrun as d


def fake(check="WORKS all", windows="1\t0\t0\t1920\t1200\tChrome_WidgetWin_1\tHipaa - Google Chrome\nOBS", qa="VSL QA t.mkv\n  verdict    PASS", log=None):
    def run(cmd, timeout=0):
        log is not None and log.append(" ".join(Path(c).name for c in cmd))
        if cmd[:2] == ["vsl", "check"]:
            return (1, check) if "BROKEN" in check else (0, check)
        if cmd[-1] == "windows":
            return 0, windows
        if cmd[0].endswith("vsl_qa"):
            return (0, qa) if "PASS" in qa else (1, qa)
        return 0, ""
    return run


def test_pass():
    r = d.dryrun(fake(), sleep=lambda s: None)
    assert r["verdict"] == "PASS" and not r["problems"]


def test_minimized_chrome_fails_and_names_it():
    r = d.dryrun(fake(windows="Hipaa - Google Chrome (minimized)"), sleep=lambda s: None)
    assert r["verdict"] == "FAIL" and "minimized" in r["problems"][0]


def test_broken_mic_and_black_take_fail():
    r = d.dryrun(fake(check="BROKEN mic silent", qa="verdict    FAIL: BLACK"), sleep=lambda s: None)
    assert r["verdict"] == "FAIL" and len(r["problems"]) == 2


def test_never_touches_a_window():
    log = []
    d.dryrun(fake(log=log), sleep=lambda s: None)
    assert not any(c.startswith(("layout", "AutoHotkey")) for c in log)


def test_fresh(tmp_path):
    (tmp_path / "dryrun.json").write_text('{"verdict":"PASS","at":%d}' % int(time.time()))
    assert d.fresh(tmp_path)
    (tmp_path / "dryrun.json").write_text('{"verdict":"PASS","at":1}')
    assert not d.fresh(tmp_path)


def test_absent_chrome_window_fails():
    r = d.dryrun(fake(windows="Moonlight 0,0\nOBS"), sleep=lambda s: None)
    assert r["verdict"] == "FAIL" and "Chrome window not found" in r["problems"][0]
