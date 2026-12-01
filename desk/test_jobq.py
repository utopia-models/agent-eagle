"""knowledge#16220: a job runs from the spool, retries, and survives a killed worker."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))


def load(tmp, monkeypatch):
    monkeypatch.setenv("JOBQ_DIR", str(tmp))
    import importlib, jobq
    importlib.reload(jobq)
    return jobq


def test_job_runs_and_result_is_written(tmp_path, monkeypatch):
    jq = load(tmp_path, monkeypatch)
    jid = jq.submit(["sh", "-c", "echo hi"])
    assert jq.run_all() == 1
    r = json.loads((tmp_path / "results" / f"{jid}.json").read_text())
    assert r["state"] == "done" and r["rc"] == 0 and "hi" in r["output_tail"]


def test_failing_job_retries_then_fails(tmp_path, monkeypatch):
    jq = load(tmp_path, monkeypatch)
    jid = jq.submit(["sh", "-c", "exit 3"], tries=3)
    jq.run_all()
    r = json.loads((tmp_path / "results" / f"{jid}.json").read_text())
    assert r["state"] == "failed" and r["rc"] == 3 and r["attempt"] == 3


def test_flaky_job_succeeds_on_retry(tmp_path, monkeypatch):
    jq = load(tmp_path, monkeypatch)
    flag = tmp_path / "flag"
    jid = jq.submit(["sh", "-c", f"test -e {flag} || {{ touch {flag}; exit 1; }}"], tries=2)
    jq.run_all()
    assert json.loads((tmp_path / "results" / f"{jid}.json").read_text())["state"] == "done"


def test_killed_worker_job_is_requeued_and_finishes(tmp_path, monkeypatch):
    """The worker died mid-job (a file left in running/): the next pass puts it back and runs it."""
    jq = load(tmp_path, monkeypatch)
    jid = jq.submit(["sh", "-c", "echo recovered"])
    q, r, _ = jq.dirs()
    (q / f"{jid}.json").rename(r / f"{jid}.json")
    old = time.time() - jq.STALE_S - 5
    os.utime(r / f"{jid}.json", (old, old))
    assert jq.run_all() == 1
    assert json.loads((tmp_path / "results" / f"{jid}.json").read_text())["state"] == "done"


def test_worker_survives_the_submitting_process(tmp_path):
    """Submit in one process that exits, run the worker in a fresh one: the job still completes."""
    env = {**os.environ, "JOBQ_DIR": str(tmp_path)}
    jq = str(Path(__file__).parent / "jobq.py")
    jid = subprocess.run([sys.executable, jq, "submit", "--", "sh", "-c", "echo ok"], env=env, capture_output=True, text=True).stdout.strip()
    subprocess.run([sys.executable, jq, "run"], env=env, check=True, capture_output=True)
    res = subprocess.run([sys.executable, jq, "result", jid], env=env, capture_output=True, text=True).stdout
    assert json.loads(res)["state"] == "done"


def test_state_survives_restart_and_job_resumes(tmp_path, monkeypatch):
    """J8: a job killed mid-task (worker restart) is re-run and resumes from its state file, not from a session."""
    jq = load(tmp_path, monkeypatch)
    script = ("import os,json,sys;p=os.environ['JOBQ_STATE'];"
              "st=json.load(open(p)) if os.path.exists(p) else {};"
              "st['step']=st.get('step',0)+1;json.dump(st,open(p,'w'));"
              "sys.exit(1 if int(os.environ['JOBQ_ATTEMPT'])==1 else 0)")
    jid = jq.submit([sys.executable, "-c", script], tries=3)
    jq.run_one()                                   # attempt 1 dies after writing step=1
    assert jq.load_state(jid)["step"] == 1
    jq2 = load(tmp_path, monkeypatch)              # "restart": fresh module, same files
    jq2.run_all()
    assert jq2.load_state(jid)["step"] == 2        # attempt 2 read step=1 and continued
    r = json.loads((tmp_path / "results" / f"{jid}.json").read_text())
    assert r["state"] == "done"
