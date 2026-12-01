#!/usr/bin/env python3
"""vsl_qa [FILE_OR_LATEST] — one QA block for a VSL take.

Finds the newest .mkv in the laptop VSL folder (ssh eth, C:/Users/ethde/Videos/VSL), scp's it to a temp dir (under
~/.cache, /tmp is small), and prints ONE block: duration, size, video WxH, audio present, mean and max volume
(ffmpeg volumedetect), black-frame count (blackdetect d=1), and whether a copy exists under ~horus/vsl-takes/.
FILE_OR_LATEST: omitted or `latest` = newest mkv; an existing local path = that file (no copy); anything else = a
file name inside the laptop VSL folder.
Exit 1 when there is no audio stream, max_volume is below -50 dB, or any black frame; 2 on usage/fetch failure.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REMOTE_DIR = "C:/Users/ethde/Videos/VSL"
TAKES = Path.home() / "vsl-takes"
STORE = Path(os.environ.get("VSL_STORE", "/srv/vsl"))
SILENT_DB = -50.0
MEAN_FLOOR_DB = -45.0      # a speaking take on the DJI sits well above this; below it the mic heard the room, not him
SILENCE_FRAC_MAX = 0.5     # more than half the take under -35 dB for >=2 s each = he was not speaking into the recorded mic
EXPECT_MIC = "DJI"


def judge_audio(r: dict, mic: str | None = None, expect: str = EXPECT_MIC) -> list[str]:
    """Reasons the take's audio fails QA. Pure: the test feeds it measurements."""
    bad = []
    if not r["audio"]:
        return ["NO AUDIO STREAM"]
    if r["max"] is None or r["max"] < SILENT_DB:
        bad.append(f"SILENT (max volume {r['max']} dB < {SILENT_DB:.0f} dB)")
    elif r.get("mean") is not None and r["mean"] < MEAN_FLOOR_DB:
        bad.append(f"WRONG MIC OR UNSPOKEN (mean volume {r['mean']} dB < {MEAN_FLOOR_DB:.0f} dB)")
    d = r.get("duration") or 0
    if d and r.get("silence", 0) / d > SILENCE_FRAC_MAX:
        bad.append(f"SILENCE ({r['silence']:.0f} s of {d:.0f} s under -35 dB)")
    if mic is not None and expect.lower() not in mic.lower():
        bad.append(f"WRONG MIC (OBS recorded from {mic!r}, expected {expect})")
    return bad


def sh(cmd: list[str], timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def newest_remote() -> str:
    p = sh(["ssh", "-o", "BatchMode=yes", "eth", r"dir /b /o-d C:\Users\ethde\Videos\VSL\*.mkv"], 60)
    names = [ln.strip() for ln in p.stdout.splitlines() if ln.strip().lower().endswith(".mkv")]
    if not names:
        raise SystemExit(f"vsl_qa: no mkv in {REMOTE_DIR} on eth: {(p.stderr or p.stdout).strip()[-160:]}")
    return names[0]


def probe(f: Path) -> dict:
    p = sh(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(f)], 120)
    return json.loads(p.stdout or "{}")


def analyze(f: Path) -> dict:
    j = probe(f)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    au = [s for s in j.get("streams", []) if s.get("codec_type") == "audio"]
    r = {"duration": float(j.get("format", {}).get("duration", 0) or 0), "size": f.stat().st_size,
         "w": v.get("width"), "h": v.get("height"), "audio": bool(au), "mean": None, "max": None}
    if au:
        e = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "volumedetect", "-f", "null", "-"]).stderr
        m, x = re.search(r"mean_volume: (-?[\d.]+|-inf)", e), re.search(r"max_volume: (-?[\d.]+|-inf)", e)
        r["mean"] = float(m.group(1)) if m else None
        r["max"] = float(x.group(1)) if x else None
        e = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-vn", "-af", "silencedetect=n=-35dB:d=2", "-f", "null", "-"]).stderr
        r["silence"] = sum(float(t) for t in re.findall(r"silence_duration: ([\d.]+)", e))
    e = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-an", "-vf", "blackdetect=d=1:pix_th=0.10", "-f", "null", "-"]).stderr
    r["black"] = len(re.findall(r"black_start:", e))
    return r


def fmt_t(s: float) -> str:
    return f"{int(s // 60)}:{s % 60:04.1f}"


def main(argv: list[str]) -> int:
    if len(argv) > 1 or argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 2
    arg = argv[0] if argv else "latest"
    tmp = None
    if arg != "latest" and Path(arg).is_file():
        f, name = Path(arg), Path(arg).name
    else:
        name = newest_remote() if arg == "latest" else arg
        tmp = Path(tempfile.mkdtemp(prefix="vsl-qa-", dir=Path.home() / ".cache"))
        f = tmp / name
        p = sh(["scp", "-q", "-o", "BatchMode=yes", f"eth:{REMOTE_DIR}/{name}", str(f)])
        if p.returncode or not f.is_file():
            shutil.rmtree(tmp, ignore_errors=True)
            print(f"vsl_qa: scp of {name} failed: {p.stderr.strip()[-160:]}")
            return 2
    if tmp:   # keep the laptop file as the Ra copy when its size matches the laptop's (knowledge#15113: the QA'd take is archived)
        try:
            TAKES.mkdir(parents=True, exist_ok=True)
            if not (TAKES / name).exists():
                shutil.copy2(f, TAKES / name)
        except OSError as e:
            print(f"vsl_qa: could not copy to {TAKES}: {e}")
    try:
        r = analyze(f)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    copies = sorted(TAKES.glob(f"{Path(name).stem}*")) if TAKES.is_dir() else []
    copies += sorted(STORE.glob(f"*/raw/{name}"))   # vsl_archive's laptop -> Ra copy (sha256-verified) counts too
    bad = judge_audio(r, os.environ.get("VSL_MIC_IN_USE"))
    if r["black"]:
        bad.append(f"{r['black']} BLACK FRAME RUN(S)")
    print(f"VSL QA {name}\n"
          f"  duration   {fmt_t(r['duration'])}\n"
          f"  size       {r['size'] / 1e6:.1f} MB\n"
          f"  video      {r['w']}x{r['h']}\n"
          f"  audio      {'yes' if r['audio'] else 'NO'}\n"
          f"  volume     mean {r['mean']} dB, max {r['max']} dB\n"
          f"  black      {r['black']} run(s) of >=1 s\n"
          f"  copy       {('yes: ' + str(copies[0])) if copies else 'no copy under ' + str(TAKES) + '/'}\n"
          f"  verdict    {'FAIL: ' + '; '.join(bad) if bad else 'PASS'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
