"""desk_run: batch refused on a native-only site, stop sign aborts, waits are conditions, timings reported."""
import json, os, stat, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent
FAKE = """#!/usr/bin/env bash
echo "$@" >> "$FAKE_LOG"
case "$1" in
  tabs) echo "{\\"visible\\":\\"t1\\",\\"tabs\\":[{\\"target\\":\\"t1\\",\\"url\\":\\"$FAKE_URL\\",\\"title\\":\\"$FAKE_TITLE\\"}]}" ;;
  eval) echo true ;;
  shot) echo /tmp/proof.png ;;
esac
"""


def run(plan: str, url="http://127.0.0.1:8097/", title="Eagle Eye"):
    d = Path(tempfile.mkdtemp())
    cli = d / "fake"; cli.write_text(FAKE); cli.chmod(cli.stat().st_mode | stat.S_IEXEC)
    (d / "p.yaml").write_text(plan)
    env = {**os.environ, "DESK_RUN_CLI": str(cli), "FAKE_LOG": str(d / "log"), "FAKE_URL": url, "FAKE_TITLE": title,
           "DESK_RUN_STATE": str(d), "DESK_RUN_SEED": "1"}
    p = subprocess.run([sys.executable, str(HERE / "desk_run.py"), str(d / "p.yaml")], capture_output=True, text=True, env=env)
    log = (d / "log").read_text() if (d / "log").exists() else ""
    return p.returncode, json.loads(p.stdout), log


def test_batch_runs_with_timings_and_proof():
    rc, rep, log = run("site: eagle-eye\nsteps:\n- open: http://x/\n- wait-text: {text: Eagle, timeout: 2}\n- click-text: Record\n")
    assert rc == 0 and rep["ok"] and rep["mode"] == "batch"
    assert [s["do"] for s in rep["steps"]] == ["open", "wait-text", "click-text"] and rep["proof"] == "/tmp/proof.png"
    assert "click-text Record" in log and rep["total_ms"] < 1000


def test_batch_refused_on_native_only_site():
    for site in ("linkedin", "upwork", "google", "claude-ai", "instagram", "facebook"):
        rc, rep, log = run(f"site: {site}\nmode: batch\nsteps:\n- open: http://x/\n")
        assert rc == 3 and "batch refused" in rep["refused"], site
        assert log == "", "nothing may reach the desk when refused"


def test_native_stop_sign_aborts():
    rc, rep, log = run("site: upwork\nsteps:\n- open: https://www.upwork.com/\n- click-text: Next\n", url="https://www.upwork.com/x", title="Just a moment...")
    assert rc == 4 and "stop sign" in rep["stop_sign"]
    assert "click-text" not in log


def test_wait_timeout_fails_step():
    rc, rep, _ = run("site: eagle-eye\nsteps:\n- wait-url: {contains: /nowhere, timeout: 0.2}\n")
    assert rc == 1 and rep["failed_step"] == 1


def test_fixed_sleep_not_a_step():
    rc, rep, _ = run("site: eagle-eye\nsteps:\n- sleep: 3\n")
    assert rc == 2
