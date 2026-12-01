#!/usr/bin/env python3
"""vsl_preflight [--frame FILE] — run BEFORE a take starts (knowledge#16220, Eagle's self-review: the dry run failed vsl_qa as a
black run with 0.0 dB audio, and /home/agent/vsl-takes did not exist, so no off-laptop copy was possible).

Checks, each one line, exit 1 on any FAIL (vsl_take start refuses to arm on a FAIL):
  dirs    the Ra take dir (~/vsl-takes) exists and is writable (created here: a unit-less box still works) and the laptop
          output dir answers over ssh
  mic     OBS's Mic input is the expected DJI (obs_mic), not the laptop array
  frame   a test frame of the laptop screen (`laptop_do shot`, or --frame FILE) is not black: mean luma (YAVG) >= LUMA_MIN
  scene   OBS's scene is the window capture of the laptop Chrome (VSL_SCENE, default 'VSL')
`judge_preflight` is pure (the test feeds it measurements); `midtake_level` is the same idea for a take in progress:
call it on the growing take's last seconds and it says whether the mic is dead (peak under -50 dB) or clipping (>= -0.5 dB).
The take guard stays: this only READS (a shot, obs_mic, a file check); it never restarts anything.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
TAKES = Path(os.environ.get("VSL_TAKES") or Path.home() / "vsl-takes")
LUMA_MIN = 20.0         # measured: ffmpeg signalstats YAVG of a pure black frame = 16 (limited range); a real screen is far above
SCENE = os.environ.get("VSL_SCENE", "VSL")
DEAD_DB, CLIP_DB = -50.0, -0.5


def judge_preflight(s: dict) -> list[str]:
    """Reasons the take must not start. Pure. Keys: ra_dir_ok, laptop_dir_ok, mic, luma, scene (None = could not read)."""
    bad = []
    if not s.get("ra_dir_ok"):
        bad.append("NO RA TAKE DIR (the take could not be copied off the laptop)")
    if not s.get("laptop_dir_ok"):
        bad.append("LAPTOP OUTPUT DIR missing or the laptop does not answer")
    mic = s.get("mic")
    if mic is None:
        bad.append("MIC UNKNOWN (obs_mic gave no input name)")
    elif "dji" not in mic.lower():
        bad.append(f"WRONG MIC ({mic!r}, expected DJI)")
    luma = s.get("luma")
    if luma is None:
        bad.append("NO TEST FRAME (laptop shot failed)")
    elif luma < LUMA_MIN:
        bad.append(f"BLACK FRAME (mean luma {luma:.1f} < {LUMA_MIN:.0f})")
    scene = s.get("scene")
    if scene is not None and SCENE.lower() not in scene.lower():
        bad.append(f"WRONG SCENE ({scene!r}, expected {SCENE})")
    return bad


def midtake_level(peak_db: float | None) -> str:
    """'' when the level is fine, else the alarm. peak_db = ffmpeg max_volume of the take's last seconds."""
    if peak_db is None or peak_db < DEAD_DB:
        return f"MIC DEAD mid-take (peak {peak_db} dB < {DEAD_DB:.0f} dB)"
    if peak_db >= CLIP_DB:
        return f"MIC CLIPPING mid-take (peak {peak_db} dB)"
    return ""


def tail_peak(f: Path, seconds: int = 5) -> float | None:
    """max_volume of the last `seconds` of a (possibly growing) take."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-sseof", f"-{seconds}", "-i", str(f), "-vn", "-af",
                        "volumedetect", "-f", "null", "-"], capture_output=True, text=True, timeout=120)
    m = re.search(r"max_volume: (-?[\d.]+|-inf)", p.stderr)
    return float(m.group(1)) if m else None


def luma(frame: Path) -> float | None:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(frame), "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG",
                        "-f", "null", "-"], capture_output=True, text=True, timeout=60)
    m = re.search(r"YAVG=([\d.]+)", p.stderr)
    return float(m.group(1)) if m else None


def sh(cmd: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return 1, str(e)


def gather(frame: str | None = None) -> dict:
    s: dict = {}
    try:
        TAKES.mkdir(parents=True, exist_ok=True)
        s["ra_dir_ok"] = os.access(TAKES, os.W_OK)
    except OSError:
        s["ra_dir_ok"] = False
    rc, _ = sh(["ssh", "-o", "BatchMode=yes", "eth", r"if exist C:\Users\ethde\Videos\VSL\ echo ok"], 30)
    s["laptop_dir_ok"] = rc == 0 and _.strip().endswith("ok")
    rc, out = sh([str(BIN / "obs_mic")])
    m = re.search(r"(?:using|in use|now)[:\s]+(.+)", out, re.I)
    s["mic"] = m.group(1).strip() if rc == 0 and m else None
    if not frame:
        rc, out = sh([str(BIN / "laptop_do"), "shot"])
        m = re.search(r"laptop frame: (\S+)", out)
        frame = m.group(1) if rc == 0 and m else None
    s["luma"] = luma(Path(frame)) if frame and Path(frame).is_file() else None
    s["scene"] = None   # read only when obs_mic/obs status names it; None = not judged
    rc, out = sh([str(BIN / "laptop_do"), "obs", "status"])
    m = re.search(r"scene[:= ]+['\"]?([^'\";,]+)", out, re.I)
    if rc == 0 and m:
        s["scene"] = m.group(1).strip()
    return s


def main(argv: list[str]) -> int:
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 2
    frame = argv[argv.index("--frame") + 1] if "--frame" in argv and argv.index("--frame") + 1 < len(argv) else None
    bad = judge_preflight(gather(frame))
    print("vsl_preflight: " + ("PASS" if not bad else "FAIL: " + "; ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
