"""vsl_take stop runs stop -> qa -> archive -> label -> post in order; a FAIL take is archived but not labelled kept."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import vsl_take as vt

QA_PASS = "VSL QA take1.mkv\n  verdict    PASS"
QA_FAIL = "VSL QA take1.mkv\n  verdict    FAIL: SILENT"


def fake(qa_rc, qa_out, log):
    def run(cmd, timeout=0):
        log.append(" ".join(Path(c).name for c in cmd))
        if cmd[0].endswith("vsl_qa"):
            return qa_rc, qa_out
        return 0, "done"
    return run


def test_pass_runs_every_step_in_order_and_labels_kept():
    log = []
    rc, lines = vt.finish(fake(0, QA_PASS, log))
    assert rc == 0
    assert [l.split()[0].replace("python3", "python") for l in log] == ["vsl_rec", "obs_mic", "vsl_qa", "python", "python", "eagle_live_push"]
    assert "keep take1.mkv --label kept" in log[4]
    assert log[3].endswith("sync --once")


def test_fail_still_archives_but_never_labels_kept():
    log = []
    rc, lines = vt.finish(fake(1, QA_FAIL, log))
    assert rc == 1
    assert not any("keep" in l for l in log) and any("sync" in l for l in log)
    assert "label: skipped" in lines[3] and lines[1].startswith("qa: FAIL")


def test_verdict_written_to_qc_tab(tmp_path):
    vt.write_qc("take1.mkv", False, "FAIL: SILENT", ["qa: FAIL"], tmp_path / "qc.json")
    import json
    d = json.loads((tmp_path / "qc.json").read_text())
    assert d["pass"] is False and d["take"] == "take1.mkv" and "SILENT" in d["verdict"]
