#!/usr/bin/env python3
"""vsl_take — the whole after-VSL sequence as ONE command (knowledge#15327, Tyler card Q20).

  vsl_take start NAME --said "TYLER'S WORDS"   arm (mouth off) + start OBS; says nothing (vsl_rec start's own rules)
  vsl_take stop  [--name NAME]                 at "stop": every step below, in order, one result line per step

  0 start    vsl_preflight first (black test frame, missing dirs, wrong mic/scene) refuses to arm on a FAIL
  1 stop     vsl_rec stop (OBS StopRecord, copy, mouth back on)
  2 qa       vsl_qa latest: length, 1080p, audio present, no black run. PASS/FAIL is the take's verdict
  3 archive  vsl_archive sync --once: laptop -> Ra (sha256) -> Drive (md5) -> prune the laptop (its own safety rules)
  4 label    PASS -> `vsl_archive keep TAKE --label kept` (a FAIL take is archived but never labelled kept)
  5 post     eagle_live_push one line with the verdict + Ra/Drive state (the OCC / Eagle Live bar Tyler already watches)

A failing step is reported and the later steps still run when they do not depend on it (archive runs even when QA
fails: the take is evidence either way). Exit 0 only when every step passed and the QA verdict is PASS.
Publishing and editing are out of scope. Steps are plain callables so the test runs them against fakes.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
# the VSL tree is still in knowledge (knowledge#19579)
KNOWLEDGE = Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib"))
ARCHIVE = KNOWLEDGE / "net/work/_tools/vsl/vsl_archive.py"


def sh(cmd: list[str], timeout: int = 900) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return 1, f"timed out after {timeout} s: {' '.join(cmd[:3])}"
    except FileNotFoundError as e:
        return 1, f"missing: {e.filename}"


def take_name(qa_out: str) -> str:
    m = re.search(r"^VSL QA (\S+)", qa_out, re.M)
    return m.group(1) if m else ""


QC = Path(os.environ.get("VSL_QC_FILE") or Path.home() / ".local/state/vsl/qc.json")


def write_qc(name: str, passed: bool, verdict: str, steps: list[str], path: Path = QC) -> None:
    """The QC tab's source (B8 of #14969): the last take's QA verdict, read by Eagle Live and the gateway."""
    import json, time
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"take": name, "pass": passed, "verdict": verdict, "steps": steps, "at": int(time.time())}, indent=1))


def finish(run=sh, name: str = "") -> tuple[int, list[str]]:
    """The pipeline. `run(cmd) -> (rc, out)`. Returns (exit code, one line per step)."""
    lines: list[str] = []
    ok = True

    def step(label: str, good: bool, detail: str) -> None:
        nonlocal ok
        ok = ok and good
        lines.append(f"{label}: {'ok' if good else 'FAIL'} {detail}".rstrip())

    rc, out = run([str(BIN / "vsl_rec"), "stop"], 600)
    step("stop", rc == 0, out[-120:])
    rc, mic = run([str(BIN / "obs_mic")], 60)
    in_use = re.search(r"(?:using|in use|now)[:\s]+(.+)", mic, re.I)
    os.environ["VSL_MIC_IN_USE"] = in_use.group(1).strip() if in_use else ""
    if not in_use:
        os.environ.pop("VSL_MIC_IN_USE")
    rc, qa = run([str(BIN / "vsl_qa"), name or "latest"], 1800)
    name = name or take_name(qa)
    verdict = re.search(r"verdict\s+(.*)", qa)
    qa_pass = rc == 0 and bool(verdict) and verdict.group(1).strip() == "PASS"
    step("qa", qa_pass, (verdict.group(1).strip() if verdict else qa[-120:]) + (f" ({name})" if name else ""))
    rc, out = run([sys.executable, str(ARCHIVE), "sync", "--once"], 3600)
    step("archive", rc == 0, out.splitlines()[-1][:120] if out else "")
    if qa_pass and name:
        rc, out = run([sys.executable, str(ARCHIVE), "keep", name, "--label", "kept"], 60)
        step("label", rc == 0, out[-80:])
    else:
        lines.append("label: skipped (take not PASS or unnamed)")
    write_qc(name, qa_pass, verdict.group(1).strip() if verdict else qa[-120:], lines)
    summary = f"VSL take {name or '?'}: {'PASS' if ok else 'CHECK'} — " + "; ".join(l.split(":")[0] + " " + ("ok" if ": ok" in l else "no") for l in lines)
    rc, out = run([str(BIN / "eagle_live_push"), summary], 60)
    step("post", rc == 0, out[-80:])
    return (0 if ok else 1), lines


def main(argv: list[str]) -> int:
    if argv[:1] == ["start"] and len(argv) >= 2:
        if not os.environ.get("VSL_SKIP_PREFLIGHT"):   # knowledge#16220: a black frame / no dir / wrong mic blocks the take
            rc, out = sh([sys.executable, str(HERE / "vsl_preflight.py")], 180)
            print(out)
            if rc:
                return 1
        return sh([str(BIN / "vsl_rec"), "start", *argv[1:]], 180)[0]
    if argv[:1] == ["stop"]:
        name = argv[argv.index("--name") + 1] if "--name" in argv and argv.index("--name") + 1 < len(argv) else ""
        rc, lines = finish(sh, name)
        print("\n".join(lines))
        return rc
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
