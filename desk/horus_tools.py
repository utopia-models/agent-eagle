#!/usr/bin/env python3
"""horus_tools.py — horus's named tools (knowledge#14461). One file; the verb is the name it is run under
(eagle/desk/bin/<verb> is a symlink to this file) or the first argument.

Tyler, 2026-11-17 00:10Z: "There needs to be tools integrated into Horus... you just have a bunch of rules that are
overlapping each other." Each tool does one thing, checks its own result by READING STATE BACK, and prints one line a
voice reply can be made of. Exit 0 = done and checked; 1 = failed or the read-back disagrees; 2 = usage.

  laptop_state                       the laptop: listener up?, the front window, every visible window, Eagle Live's size
                                     against its bottom-left slot, OBS running or NOT (the process, read now), browsers
  laptop_fix                         repair the laptop path myself (knowledge#14683): restart ETH's eagle-listen + eagle-eye
                                     tasks over `ssh eth`, then read `fast.py check` back until the listener answers (<=45 s).
                                     laptop_state and laptop_do run it on their own when the listener is down, then retry once.
  laptop_audio_check [--dry-silence]  END-TO-END audio proof (knowledge#14779): record the laptop's default mic (fast.py record) WHILE
                                     voice-v3 speaks a known line through the room to the laptop speakers; prints the level the mic
                                     heard (peak dBFS) and PASS above -40 dBFS, else FAIL (muted, wrong device, mouth off). The last
                                     result and its age ride on laptop_state. Speech stands in for the 1 kHz tone: voice-v3 /say
                                     speaks text only (no tone verb), and a spoken line proves the same chain (Kokoro -> room -> client -> speaker -> air -> mic).
  mic_gain [PCT]                     the laptop's default recording mic and its Windows input level; with PCT, set it and
                                     read it back (knowledge#14683: both 2026-11-16 takes peaked at 0.0 dB on the DJI at 100%)
  laptop_do VERB ARGS                act on the laptop, then read the windows back (shot = a frame, a read)
                                     shot | focus TITLE | close TITLE | key KEYS | type TEXT | click X Y | move X Y | scroll N
                                     | eagle-live-slot (Eagle Live back to the bottom-left quarter: half the width, half the height)
                                     | eagle_live TEXT | obs start NAME --said W | obs stop | obs status
                                     | desk TITLE (switch the Moonlight desk) | open eagle [PAGE] (an app window on Desk Horus)
                                     | open eagle-eye|occ|drive|obs|eagle_live|URL [--full] (the LAPTOP, through laptopd: Tier 1,
                                     one call, the front window read back + a proof shot; `focus NAME` does the same)
                                     focus/close read the front window back FROM THE LISTENER in the same call (fast.py verb,
                                     knowledge#14460), retry once on a mismatch, never from a screenshot; each call logs its ms to
                                     ~/.local/state/eagle-tools/laptop_do.jsonl (`laptop_do timings` = p50/p90).
  desk_do VERB ARGS                  act on Desk Horus (Ra's desk, deskd) and save a proof frame
                                     click X Y | key COMBO | type TEXT | scroll N | open URL | click-text TEXT | shot
                                     | tabs (every Chrome tab, a read) | close-extra (close every tab but the visible one)
  desk_run PLAN.yaml                 the whole task as ONE call (knowledge#15327): open/click/type/wait-for-text steps run by a local
                                     driver, per-step ms + proof frame as JSON. Mode comes from wi/registry/driver-modes.yaml: batch on
                                     our own tools, native input + jitter + stop signs on LinkedIn/Upwork/Google/claude.ai/Instagram/Facebook;
                                     batch on a native-only site is refused. Full grammar: `desk_run.py --help`.
  eagle_read                         what Eagle Eye shows on Desk Horus right now: tab title + URL + a proof frame
  eagle_open [PAGE]                  open an Eagle Eye page on Desk Horus (home, hunt/upwork, roosts …), read the tab back
  wall_state                         what the PROJECTOR shows right now: title, URL, view, zoom, scroll, TV painting?
                                     (projector-hub GET /api/state, view token; hub down -> UNKNOWN, never a memory)
  eagle_live_push TEXT                   one line onto Tyler's Eagle Live bar; says how many bars saw it
  vsl_rec start NAME --said "WORDS" [--script FILE]   start a VSL recording ONLY if Tyler's words are a start command addressed to
                                     Eagle/Horus (start/begin/go/record/capture/roll, ASR variants like "star catcher"); a line ABOUT
                                     recording or a negated one never starts; a 1 s tone on the laptop acks, no speech
  obs_mic [NAME]                     OBS's Mic input: list / point it at NAME (DJI, eMeet) and read it back, ~0.1 s
  vsl_rec start dryrun-NAME --dry-run --order "knowledge#N ..."   Architect-ordered rehearsal, auto-stops at 30 s, tagged DRY-RUN
  vsl_rec arm                        prints 'armed' and writes ~/.local/state/vsl/mouth-off (my mouth is off); nothing else
                                     (`vsl_rec start` writes the same file, `vsl_rec stop` removes it). The agent says only
                                     'Recording now' before start and 'Stopped.' after stop, and nothing during.
  vsl_rec status                     is OBS recording or streaming right now, and which take
  vsl_rec stop                       stop it (vsl stop: copy, review, desk back)
  vsl_take start NAME --said W | stop  the whole after-VSL sequence in ONE command (knowledge#15327, Q20): stop OBS, QA the take
                                     (length, 1080p, audio, no black), archive to Ra + Drive, label kept on PASS, post one line to Eagle Live.
  quick_edit FILE --old A --new B [--shot] [--msg M]   a small edit IN PLACE (job-post text, diagram state, Eagle Live script, an Eagle Eye
                                     column swap; knowledge#15102): edit the live file, read it back, take a proof frame of Desk
                                     Horus (--shot), then commit as the fleet bot and push in the BACKGROUND (never waits on git).
                                     `quick_edit status` lists commits not yet pushed / failed. Done = visible on the surface in < 60 s.
  asks                               Tyler's open asks, oldest first (fleetmail asks)
  heard [N] [--since HOURS]          the running log of his lines to me from the gateway's own rows: MT time, seq, heard back or NOT,
                                     his words (knowledge#15113). Read first after a compaction or a long background turn.
  say_lint TEXT                      PASS or FAIL before a reply goes out: over 25/35 words, an acknowledgement opener, markdown/URL.
  speak_gate [--need S] [--wait S]   QUIET (exit 0) once he has said no word for S s (4); TALKING (exit 1) after --wait. Run it before an
                                     unprompted mcp__ears__speak so a worker result never lands inside his pause.
  lane_ping AGENT TEXT               fleetmail one lane agent (upwork, sekhmet, atlas, rahman, purser)

HORUS_TOOLS_DRYRUN=1: every ACTING tool runs nothing, logs the command to $HORUS_TOOLS_DRYLOG and prints its success line; reads (laptop_state,
eagle_read, desk_do shot, wall_state, asks) still run, since they change nothing (the replay harness, replay.py).
Laptop actions go through fast.py (eagle/laptop). laptop_do is a lookup table of FIXED verbs on the resident listener (knowledge#14460):
no model between the ask and the action, no free-form PowerShell from the voice path, no screenshot to confirm.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KB = Path(os.environ.get("HORUS_KB") or os.environ.get("KNOWLEDGE_DIR") or next((d for d in (Path.home() / ".local/share/eagle-live/knowledge", Path("/srv/utopia-fleet/lib")) if d.is_dir()), Path("/srv/utopia-fleet/lib")))   # the knowledge checkout (records and registry)
FAST = Path(os.environ.get("HORUS_FAST", Path(__file__).resolve().parent.parent / "laptop/fast.py"))
EAGLE = os.environ.get("HORUS_EAGLE_URL", "http://127.0.0.1:8097")
# the display server on :18787 serves the bars (the ETH app connects there); eagle-live.service on :8786 has no bar (knowledge#14720)
EAGLE_LIVE = os.environ.get("HORUS_EAGLE_LIVE_URL", "http://127.0.0.1:8786")
PJ_HUB = os.environ.get("PJ_HUB", "http://127.0.0.1:8783").rstrip("/")   # projector-hub, the architect's unit on Ra
LANES = {"upwork", "sekhmet", "atlas", "rahman", "purser"}
DRY = os.environ.get("HORUS_TOOLS_DRYRUN") == "1"
FRAMES = Path.home() / ".cache/eagle-tools"   # proof frames: never the shared /tmp
T0 = time.time()


def ms() -> int:
    return int((time.time() - T0) * 1000)


READS = {"check", "windows", "record", "tabs", "shot", "asks", "status"}   # read verbs: run even in dry-run (they change nothing)


VSL_SHIM = Path(__file__).resolve().parent / "bin" / "vsl"


def run(cmd: list[str], env: dict | None = None, timeout: int = 60, read: bool = False) -> tuple[int, str]:
    """read=True: the caller vouches this command changes nothing (e.g. a Get-Process over `fast.py ps`)."""
    verb = cmd[2] if cmd[0] == "python3" and len(cmd) > 2 else (cmd[1] if len(cmd) > 1 else "")
    if DRY and not read and verb not in READS:   # the verb's own position, never an argument ("laptop_do type check" acts)
        with open(os.environ.get("HORUS_TOOLS_DRYLOG", os.devnull), "a") as f:   # the replay reads what would have run
            f.write(shlex.join(cmd) + "\n")
        return 0, ""
    if cmd and cmd[0] == "vsl" and VSL_SHIM.exists():   # order 10834: the picture is the laptop Chrome window, not Moonlight (vsl_laptop.py)
        cmd = [str(VSL_SHIM), *cmd[1:]]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})
    return p.returncode, (p.stdout + ("\n" + p.stderr if p.returncode else "")).strip()


def say(line: str, rc: int = 0) -> int:
    print(f"{line} ({ms()} ms)")
    return rc


NOT_TAKEN = re.compile(r"REFUSED: (\w+) is free but horus has not taken it")


def lease_retry(first: tuple[int, str], again) -> tuple[int, str]:
    """A refusal 'DEVICE is free but horus has not taken it': take that lease once and retry once. Never take a lease
    another agent holds: print who and stop. Any other failure comes back as it came."""
    rc, out = first
    m = NOT_TAKEN.search(out) if rc else None
    if not m or DRY:
        return first
    dev = m.group(1)
    _, st = run(["device-lease", "status"], read=True)
    row = next((ln.split() for ln in st.splitlines() if ln.split()[:1] == [dev]), [])
    if len(row) < 2 or row[1] not in ("free", "horus"):
        return 1, f"{dev} lease is held by {row[1] if len(row) > 1 else 'unknown'}, not taking it: {out}"
    trc, tout = run(["device-lease", "take", dev])
    if trc:
        return 1, f"device-lease take {dev} failed: {tout[-160:]}; {out}"
    return again()


def fast(*args: str) -> tuple[int, str]:
    # knowledge#14775: horus's verbs are one-shot, so each frees ETH when it returns (Eagle Live clickable within 2 s)
    args = (*args, "--release")
    return lease_retry(run(["python3", str(FAST), *args]), lambda: run(["python3", str(FAST), *args]))


def window_rows() -> list[list[str]]:
    """fast.py windows: hwnd, x, y, w, h, class, title per top-level window, front first (minimized ones included)."""
    rc, out = fast("windows")
    return [] if rc else [f for f in (ln.split("\t") for ln in out.splitlines()) if len(f) >= 7]


def windows(rows: list[list[str]] | None = None) -> list[str]:
    """Visible top-level windows, front first: a minimized one sits at -32000 and is left out."""
    return [f[6] for f in (window_rows() if rows is None else rows)
            if f[1] != "-32000" and f[6] not in ("Program Manager", "Windows Input Experience")]


# knowledge#14100, Tyler 2026-11-16 09:29Z: "Eagle Live is too fucking big. It doesn't take up the bottom left half... It's
# too tall right now. ... Horus has all these fucking browsers open ... You were telling me OBS is running. OBS is not
# fucking running." So laptop_state READS all three and says them; a claim about OBS is made from that line only.
SLOT_TOL = 0.06   # Eagle Live may exceed its slot (half the screen each way) by 6% before it counts as too big
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera")
PROCS_PS = ("Get-Process obs64,obs32," + ",".join(BROWSERS) + " -ErrorAction SilentlyContinue | "
            "Group-Object ProcessName | ForEach-Object { $_.Name + ' ' + $_.Count }")


def screen(check_out: str) -> tuple[int, int]:
    """The primary screen from `fast.py check` ('listener: ok PID dpi 1920x1200 (12 ms)'); 1920x1200 if unread."""
    m = re.search(r"\b(\d{3,5})x(\d{3,5})\b", check_out)
    return (int(m.group(1)), int(m.group(2))) if m else (1920, 1200)


def eagle_live_fit(rows: list[list[str]], sw: int, sh: int) -> str:
    """Eagle Live against its bottom-left slot: 'Eagle Live OK …' | 'Eagle Live TOO BIG …' | 'Eagle Live minimized' | 'Eagle Live NOT on screen'."""
    vz = next((f for f in rows if f[6] == "Utopia Eagle Live" and f[5] == "Tauri Window"), None)
    if not vz:
        return "Eagle Live NOT on screen"
    try:
        x, y, w, h = (int(v) for v in vz[1:5])
    except ValueError:
        return "Eagle Live size UNKNOWN"
    if x <= -30000:
        return "Eagle Live minimized"
    big = [what for what, have, limit in (("tall", h, sh / 2), ("wide", w, sw / 2)) if have > limit * (1 + SLOT_TOL)]
    where = f"{w}x{h} at {x},{y}"
    if big:
        return (f"Eagle Live TOO BIG ({where}; too {' and '.join(big)} for the bottom-left half {sw // 2}x{sh // 2}; "
                "fix: laptop_do eagle-live-slot)")
    return f"Eagle Live OK ({where})"


def procs() -> dict[str, int] | None:
    """{process name: count} for OBS and the browsers, read on the laptop now; None when the read failed."""
    rc, out = run(["python3", str(FAST), "ps", PROCS_PS], timeout=30, read=True)
    if rc:
        return None
    d = {}
    for ln in out.splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_.-]+)\s+(\d+)\s*$", ln)
        if m:
            d[m.group(1).lower()] = int(m.group(2))
    return d


# knowledge#14683 (Tyler 2026-11-17 05:15Z: horus "may repair itself"): a dead ETH listener is mine to restart, not a report
# to the Architect. The restart is laptop/eth-listener-heal.ps1, the same file the laptop's own watchdog (eth-selfheal.ps1)
# runs: a listener that answers /ping is left alone, a wedged one is killed by port owner, and the first task that EXISTS
# (eagle-*, then scout-*) is restarted and read back. The old inline script killed every listener and then started
# eagle-listen with -ErrorAction SilentlyContinue on a laptop where that task did not exist yet: the 2026-11-21 18:06-18:09
# outage ("listener closed the connection with no answer", laptop_fix "still down after restart").
FIX_S = float(os.environ.get("HORUS_FIX_S", "45"))
HEAL_PS1 = Path(__file__).resolve().parent.parent / "laptop" / "eth-listener-heal.ps1"


def fix_ps() -> str:
    return "$ProgressPreference = 'SilentlyContinue'\n" + HEAL_PS1.read_text()


def eth_ps(script: str, timeout: int = 30) -> tuple[int, str]:
    """PowerShell on ETH over horus's own `ssh eth` (the channel eth-fast-setup.sh uses; the listener may be the thing
    that is down, so this never goes through it)."""
    import base64
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    return run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "eth",
                f"powershell -NoProfile -EncodedCommand {enc}"], timeout=timeout)


def heal() -> tuple[bool, str]:
    """Restart the ETH listener and wait for `fast.py check` to answer ok. -> (ok, last check line)."""
    rc, out = eth_ps(fix_ps(), timeout=60)
    if DRY:
        return True, "listener: ok (dry run)"
    if rc:
        return False, f"ssh eth failed: {out.strip()[-160:]}"
    said = " | ".join(ln.strip() for ln in out.splitlines() if re.match(r"^(ok|fixed|FAIL) :", ln.strip()))
    if "FAIL :8765" in said:
        return False, said
    end, chk = time.time() + FIX_S, ""
    while time.time() < end:
        time.sleep(2)
        rc, chk = fast("check")
        if not rc:
            return True, f"{chk.strip()} ({said})"
    return False, f"{chk.strip()[:160]} ({said})"


MIC_PS = """Import-Module AudioDeviceCmdlets -ErrorAction Stop
{set}$d = Get-AudioDevice -Recording
'mic: ' + $d.Name + ' at ' + (Get-AudioDevice -RecordingVolume)
"""


def mic_gain(a: list[str]) -> int:
    if a and not (a[0].isdigit() and 5 <= int(a[0]) <= 100):
        return say("usage: mic_gain [PCT 5-100]", 2)
    rc, out = eth_ps(MIC_PS.format(set=f"Set-AudioDevice -RecordingVolume {int(a[0])} | Out-Null\n" if a else ""))
    line = next((ln.strip() for ln in out.splitlines() if ln.strip().startswith("mic: ")), "")
    if DRY:
        return say(f"done: mic_gain {' '.join(a)}".strip())
    if rc or not line:
        return say(f"mic_gain failed: {out.strip()[-160:]}", 1)
    ok = not a or line.rstrip("%").endswith(str(int(a[0])))
    return say(line if ok else f"asked for {a[0]}% but {line}", 0 if ok else 1)


AUDIO_LAST = Path(os.environ.get("HORUS_AUDIO_CHECK", Path.home() / ".local/state/eagle-tools/laptop_audio_check.json"))
V3_SAY_URL = os.environ.get("V3_SAY_URL", "http://127.0.0.1:8811/say")   # voice-v3 room horus on Ra
AUDIO_LINE = "Audio check. One, two, three, four, five, six."
AUDIO_PASS_DBFS = -40.0
AUDIO_REC_MS = 7000
LEVEL = re.compile(r"peak_dbfs=(-?[\d.]+) rms_dbfs=(-?[\d.]+)")


def audio_verdict(level_out: str, say_status: str) -> tuple[bool, str]:
    """(pass, one line). PASS needs a level measured above the floor AND voice-v3 having accepted the line; a recording
    that failed or a say that was refused is FAIL with what it said, never a PASS."""
    m = LEVEL.search(level_out)
    if not m:
        return False, f"FAIL: no level recorded ({level_out.strip()[-120:] or 'no answer'}); voice-v3 {say_status}"
    peak, rms = float(m.group(1)), float(m.group(2))
    if not say_status.startswith("accepted"):
        return False, f"FAIL: voice-v3 did not speak ({say_status}); mic heard peak {peak:.1f} dBFS rms {rms:.1f} dBFS"
    if peak > AUDIO_PASS_DBFS:
        return True, f"PASS: mic heard peak {peak:.1f} dBFS (rms {rms:.1f}), above {AUDIO_PASS_DBFS:.0f}"
    return False, (f"FAIL: mic heard peak {peak:.1f} dBFS (rms {rms:.1f}), at or below {AUDIO_PASS_DBFS:.0f}: "
                   "speakers muted, wrong playback device, or the client's mouth is off")


def say_to_room() -> str:
    """POST the known line to voice-v3 /say -> 'accepted ...' | 'refused: <why>' | 'unreachable: <err>'."""
    req = urllib.request.Request(V3_SAY_URL, json.dumps({"text": AUDIO_LINE, "early": False}).encode(),
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            b = json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            b = json.loads(e.read() or b"{}")
        except ValueError:
            b = {}
        return f"refused: {b.get('refused') or b.get('reason') or 'HTTP ' + str(e.code)}"
    except (OSError, ValueError) as e:
        return f"unreachable: {str(e)[:80]}"
    if b.get("spoken"):
        return f"accepted (waits {b.get('waits_for_quiet_s', 0)} s for quiet)"
    return f"refused: {b.get('reason') or b.get('refused') or 'not spoken'}"


def audio_last() -> str:
    """The last laptop_audio_check and its age, for laptop_state; says so when there is none."""
    try:
        d = json.loads(AUDIO_LAST.read_text())
        age = int(time.time() - float(d["t"]))
        ago = f"{age} s" if age < 120 else f"{age // 60} min" if age < 7200 else f"{age // 3600} h"
        return f"audio check {d['verdict']} {ago} ago ({d['line']})"
    except (OSError, ValueError, KeyError):
        return "audio check never run (laptop_audio_check)"


def laptop_audio_check(_a: list[str]) -> int:
    if DRY:
        return say("done: laptop_audio_check (dry run, nothing played)")
    import threading
    box: dict = {}
    t = threading.Thread(target=lambda: box.update(r=fast("record", str(AUDIO_REC_MS))), daemon=True)
    t.start()
    time.sleep(0.8)   # the recording is open before the line starts; /say itself waits for quiet if Tyler is talking
    status = say_to_room()
    t.join(AUDIO_REC_MS / 1000 + 20)
    rc, out = box.get("r", (1, "recording did not finish"))
    ok, line = audio_verdict(out if not rc else "", status) if not rc else (False, f"FAIL: recording failed: {out.strip()[-140:]}; voice-v3 {status}")
    try:
        AUDIO_LAST.parent.mkdir(parents=True, exist_ok=True)
        AUDIO_LAST.write_text(json.dumps({"t": time.time(), "verdict": "PASS" if ok else "FAIL", "line": line}))
    except OSError:
        pass
    return say(f"laptop_audio_check {line}", 0 if ok else 1)


def laptop_fix(_a: list[str]) -> int:
    ok, chk = heal()
    return say(f"laptop listener restarted: {chk}" if ok else f"laptop listener still down after restart: {chk}",
               0 if ok else 1)


def laptop_state(_a: list[str]) -> int:
    rc, out = fast("check")
    fixed = ""
    if rc:
        ok, out = heal()   # mine to repair (knowledge#14683): restart it, then answer
        if not ok:
            return say(f"laptop listener is down and my restart did not bring it back: {out[:120]}; OBS UNKNOWN", 1)
        fixed = "listener was down, I restarted it; "
    rows = window_rows()
    w = windows(rows)
    p = procs()
    if p is None:
        obs, br = "OBS UNKNOWN (the process read failed: never say it is running)", ""
    else:
        obs = "OBS running" if (p.get("obs64") or p.get("obs32")) else "OBS NOT running"
        n = {b: p[b] for b in BROWSERS if p.get(b)}
        br = ("; browsers: " + ", ".join(f"{b} x{c}" for b, c in n.items()) +
              " (eth-watch kills any not in a live call)") if n else "; browsers: none"
    fit = eagle_live_fit(rows, *screen(out))
    return say(f"{fixed}laptop up; front: {w[0] if w else 'nothing'}; showing: {' | '.join(w[:6]) or 'nothing'}; "
               f"{fit}; {obs}{br}; {audio_last()}")


# Eagle Live back in its launch slot (main.rs slot()): bottom-left of the work area, half the screen
# each way, topmost, and REMEMBERED in window.json, the app reopens there.
EAGLE_LIVE_SLOT_PS = r"""Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices;
public class VS { public delegate bool EP(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EP f, IntPtr l);
  [DllImport("user32.dll")] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  public static IntPtr ForPid(uint pid){ IntPtr f=IntPtr.Zero; EnumWindows((h,l)=>{ uint p; GetWindowThreadProcessId(h,out p);
      if(p==pid){ var s=new StringBuilder(256); GetWindowText(h,s,256); if(s.ToString()=="Utopia Eagle Live"){ f=h; return false; } } return true; }, IntPtr.Zero); return f; } }
'@
Add-Type -AssemblyName System.Windows.Forms
$p = Get-Process eagle-live -ErrorAction SilentlyContinue | Select-Object -First 1; if (-not $p) { 'NO EAGLE_LIVE'; exit 1 }
$h = [VS]::ForPid([uint32]$p.Id); if ($h -eq [IntPtr]::Zero) { 'NO EAGLE_LIVE WINDOW'; exit 1 }
$s = [System.Windows.Forms.Screen]::PrimaryScreen; $wa = $s.WorkingArea
$w = [int]($s.Bounds.Width / 2); $hh = [int]($s.Bounds.Height / 2); $x = $s.Bounds.Left; $y = $wa.Bottom - $hh
[VS]::ShowWindow($h, 9) | Out-Null; [VS]::SetWindowPos($h, [IntPtr](-1), $x, $y, $w, $hh, 0x0050) | Out-Null
[IO.File]::WriteAllText('C:\Users\Public\eagle-live\window.json', ('{{"x":{0},"y":{1},"w":{2},"h":{3}}}' -f $x, $y, $w, $hh))
"slot $x,$y ${w}x$hh"
"""


LISTENER_DOWN = re.compile(r"listener closed|Connection refused|timed out|no answer|URLError|RemoteDisconnected", re.I)


TIMINGS = Path(os.environ.get("HORUS_LAPTOP_TIMINGS", Path.home() / ".local/state/eagle-tools/laptop_do.jsonl"))


def timed(verb: str, fn) -> int:
    """Run one verb and append {verb, ms, rc} to the timings log: the acceptance (p90 <= 1.5 s over 20 asks) is read from it."""
    t = time.time()
    rc = fn()
    try:
        TIMINGS.parent.mkdir(parents=True, exist_ok=True)
        with TIMINGS.open("a") as f:
            f.write(json.dumps({"t": int(t), "verb": verb, "ms": int((time.time() - t) * 1000), "rc": rc}) + "\n")
    except OSError:
        pass
    return rc


def timing_report(path: Path | None = None) -> str:
    rows = []
    try:
        rows = [json.loads(ln) for ln in (path or TIMINGS).read_text().splitlines() if ln.strip()]
    except OSError:
        pass
    ms = sorted(r["ms"] for r in rows[-200:])
    if not ms:
        return "laptop_do timings: no asks logged yet"
    pick = lambda q: ms[min(len(ms) - 1, int(q * len(ms)))]
    return f"laptop_do timings over the last {len(ms)} asks: p50 {pick(.5)} ms, p90 {pick(.9)} ms, failed {sum(1 for r in rows[-200:] if r['rc'])}"


def verb_readback(verb: str, title: str, a: list[str], _tries: int = 2) -> int:
    """focus/close on the listener's own fixed verb; its answer IS the read-back ("ok front=..." / "FAIL ..."). One retry."""
    if DRY:
        return say(f"done: {verb} {title}")
    for n in range(_tries):
        rc, out = fast("verb", verb, title)
        out = out.strip()
        if not rc and "ok" in out.split(" ")[0]:
            front = out.split(" (round trip")[0].partition("front=")[2].strip() or out.split(" (round trip")[0][3:].strip()
            # "front window now:" is the words the voice gateway's laptop.focus executor (horusfast._focus) reads as success
            return say(f"done: {verb} {title}; front window now: {front}")
        if rc and LISTENER_DOWN.search(out):
            ok, chk = heal()
            if not ok:
                return say(f"laptop_do {verb} failed, listener down and my restart did not bring it back: {chk}", 1)
    why = out.split(" (round trip")[0].replace("FAIL ", "", 1)[:140]
    return say(f"laptop_do {verb} '{title}' did not take: {why}", 1)


LAPTOPD_DIR = Path(__file__).resolve().parent.parent / "laptop"


def laptopd_call(verb: str, args: list[str]) -> tuple[bool, dict]:
    """One Tier-1 verb through laptopd (laptop/laptopd.py: resident on Ra, no LLM turn) -> (ok, its JSON)."""
    if str(LAPTOPD_DIR) not in sys.path:
        sys.path.insert(0, str(LAPTOPD_DIR))
    import laptop   # laptop/laptop.py: POST /cmd, in-process when the service is down
    r = laptop.call(verb, args)
    return bool(r.get("ok")), r


def laptopd_name(words: list[str]) -> bool:
    """A name in laptop/laptop-names.json (eagle-eye, occ, drive, obs, eagle_live, or a spoken form of one)."""
    if str(LAPTOPD_DIR) not in sys.path:
        sys.path.insert(0, str(LAPTOPD_DIR))
    try:
        import laptopd
        return laptopd.resolve(" ".join(w for w in words if w != "--full"))[0] is not None
    except (ImportError, OSError, ValueError):
        return False


def laptop_open(rest: list[str]) -> int:
    """open/show a named window or a URL on the laptop through laptopd; the line carries the read-back front title."""
    if DRY:
        return say(f"done: open {' '.join(rest)}; front window now: (dry run)")
    ok, r = laptopd_call("open", rest)
    pr = r.get("proof") or {}
    if ok:
        return say(f"done: open {' '.join(rest)}; front window now: {pr.get('title', '?')}; proof {pr.get('shot', '-')}; {r.get('ms')} ms")
    return say(f"laptop_do open {' '.join(rest)} did not take: {str(r.get('detail', ''))[:160]}", 1)


def laptop_do(a: list[str], _healed: bool = False) -> int:
    if not a:
        return say("usage: laptop_do open eagle-eye|occ|drive|obs|eagle_live|URL [--full] | focus TITLE | close TITLE | desk TITLE "
                   "| open eagle PAGE (Desk Horus) | eagle_live TEXT | obs start|stop|status "
                   "| key KEYS | type TEXT | click X Y | scroll N | eagle-live-slot | timings", 2)
    verb, rest = a[0], a[1:]
    # Tier 1 (laptopd): a named window or a URL is one deterministic call with its own read-back + proof shot. `focus NAME`
    # is the voice gateway's "show NAME" (actions.yaml laptop.show -> laptop.focus), so a name there opens it too.
    if verb in ("open", "focus") and rest and (laptopd_name(rest) or (verb == "open" and rest[0].startswith(("http://", "https://")))):
        return timed("open", lambda: laptop_open(rest))
    if verb == "shot":   # a read: the laptop screen, 1:1 pixels
        out_jpg = str(FRAMES / f"laptop-{int(time.time())}.jpg")
        rc, out = fast("shot", out_jpg)
        return say(f"laptop frame: {out_jpg}" if not rc else f"laptop shot failed: {out[:160]}", 1 if rc else 0)
    if verb in ("focus", "close") and rest:   # one call: act AND read the front window back (retry once, then say it)
        return timed(verb, lambda: verb_readback(verb, " ".join(rest), a))
    if verb in ("arrange", "default-view"):   # NO DEFAULT VIEW (Tyler 2026-11-21, caps): no verb rearranges his screen wholesale
        return say(f"laptop_do {verb}: removed: no default view (Tyler 2026-11-21); move the one window he named", 2)
    if verb == "eagle_live" and rest:
        return timed(verb, lambda: eagle_live_push(rest))
    if verb == "obs" and rest[:1] in (["start"], ["stop"], ["status"]):
        return timed(verb, lambda: vsl_rec(rest if rest[0] != "start" else ["start", *rest[1:]]))
    if verb == "desk" and rest:   # switch the Moonlight desk: the window whose title carries the desk name
        return timed(verb, lambda: verb_readback("focus", " ".join(rest), a))
    if verb == "open" and rest[:1] == ["eagle"]:   # an Eagle Eye page on Desk Horus (Ra's desk Chrome), unchanged
        return timed(verb, lambda: eagle_open(rest[1:] or ["home"]))
    if verb == "timings" and not rest:
        return say(timing_report())
    if verb == "eagle-live-slot" and not rest:
        rc, out = fast("ps", EAGLE_LIVE_SLOT_PS)
    elif verb in ("focus", "key", "type") and rest:
        rc, out = fast(verb, " ".join(rest))
    elif verb == "click" and len(rest) == 2:
        rc, out = fast("click", *rest)
    elif verb == "move" and len(rest) == 2:   # the pointer glides to X Y (cue drivers: point at a thing, no click)
        rc, out = run(["python3", str(FAST), "do", "-"]) if DRY else \
            (lambda p: (p.returncode, p.stdout + p.stderr))(subprocess.run(
                ["python3", str(FAST), "do", "-"], input=f"move {rest[0]} {rest[1]}\n", capture_output=True, text=True, timeout=30))
    elif verb == "scroll" and len(rest) == 1:
        rc, out = run(["python3", str(FAST), "do", "-"]) if DRY else \
            (lambda p: (p.returncode, p.stdout + p.stderr))(subprocess.run(
                ["python3", str(FAST), "do", "-"], input=f"scroll {rest[0]}\n", capture_output=True, text=True, timeout=30))
    else:
        return say(f"laptop_do: unknown verb or arguments: {' '.join(a)}", 2)
    if rc and not _healed and LISTENER_DOWN.search(out):
        ok, chk = heal()   # the listener died under me: restart it and run the verb once more (knowledge#14683)
        if not ok:
            return say(f"laptop_do {verb} failed, listener down and my restart did not bring it back: {chk}", 1)
        return laptop_do(a, _healed=True)
    if rc:
        return say(f"laptop_do {verb} failed: {out.strip()[:160]}", 1)
    if DRY:
        return say(f"done: {verb} {' '.join(rest)}".strip())
    if verb == "eagle-live-slot":   # read it back: the rect the laptop reports now, against the slot
        _, chk = fast("check")
        fit = eagle_live_fit(window_rows(), *screen(chk))
        return say(f"done: eagle-live-slot; {fit}", 0 if fit.startswith("Eagle Live OK") else 1)
    w = windows()
    front = w[0] if w else "nothing"
    if verb == "focus" and " ".join(rest).lower() not in front.lower():
        return say(f"asked to focus '{' '.join(rest)}' but the front window is '{front}'", 1)
    return say(f"done: {verb}; front window now: {front}")


def desk(*args: str) -> tuple[int, str]:
    go = lambda: run(["desk-input", *args], env={"DESK_INPUT_SHOT": "wait"})
    return lease_retry(go(), go)   # desk-input: refused: REFUSED: desk is free but horus has not taken it -> take once, retry once


def desk_do(a: list[str]) -> int:
    if not a:
        return say("usage: desk_do click X Y | key COMBO | type TEXT | scroll N | open URL | click-text TEXT | shot | tabs | close-extra", 2)
    verb, rest = a[0], a[1:]
    if verb == "shot":
        out_png = str(FRAMES / f"desk-{int(time.time())}.png")
        rc, out = run(["desk-input", "shot", out_png])
        return say(f"Desk Horus frame: {out_png}" if not rc else f"shot failed: {out[:160]}", 1 if rc else 0)
    if verb == "tabs":   # a read: every Chrome tab on Desk Horus, the visible one starred
        d = all_tabs()
        if d is None:
            return say("Desk Horus tabs: UNKNOWN (deskd tabs failed)", 1)
        vis, ts = d.get("visible"), d.get("tabs", [])
        listing = " | ".join(("*" if t.get("target") == vis else "") + (t.get("title") or t.get("url") or "?")[:40]
                             for t in ts)
        return say(f"Desk Horus: {len(ts)} tab{'s' if len(ts) != 1 else ''}: {listing or 'none'}")
    if verb == "close-extra":   # knowledge#14100: "Horus has all these fucking browsers open": keep the visible tab only
        d = all_tabs()
        if d is None:
            return say("close-extra: deskd tabs failed; nothing closed", 1)
        vis = d.get("visible")
        extra = [t for t in d.get("tabs", []) if t.get("target") != vis]
        if extra and not vis:   # no visible tab known: which one to keep would be a guess
            return say(f"close-extra: deskd names no visible tab; {len(extra)} left open", 1)
        bad = [t for t in extra if run(["desk-input", "close", t["target"]])[0]]
        if DRY:
            return say(f"closed {len(extra)} extra tab{'s' if len(extra) != 1 else ''} on Desk Horus")
        left = all_tabs()
        n = len(left.get("tabs", [])) if left is not None else -1
        return say(f"closed {len(extra) - len(bad)} extra tab(s); Desk Horus now has {n if n >= 0 else 'UNKNOWN'} tab(s)",
                   0 if not bad and n == 1 else 1)
    if verb in ("type", "click-text"):
        rest = [" ".join(rest)]
    rc, out = desk(verb, *rest)
    if rc:
        return say(f"desk_do {verb} failed: {out[:160]}", 1)
    if DRY:
        return say(f"done on Desk Horus: {' '.join(a)[:80]}")
    frame = next((ln for ln in out.splitlines() if ln.endswith((".png", ".jpg"))), "")
    return say(f"done on Desk Horus: {' '.join(a)[:80]}" + (f"; proof {frame}" if frame else ""))


def all_tabs() -> dict | None:
    """deskd's tab list {visible, tabs: [{target, title, url}]}; None when the read failed."""
    rc, out = run(["desk-input", "tabs"])
    if rc:
        return None
    try:
        return json.loads(out)
    except ValueError:
        return None


def tabs() -> dict:
    d = None if DRY else all_tabs()
    if not d:
        return {}
    vis = d.get("visible")
    return next((t for t in d.get("tabs", []) if t.get("target") == vis), {})


def eagle_read(_a: list[str]) -> int:
    t = tabs()
    out_png = str(FRAMES / f"eagle-{int(time.time())}.png")
    rc, _ = run(["desk-input", "shot", out_png])
    if not t:
        return say("Desk Horus has no visible Chrome tab (deskd tabs empty)", 1)
    is_eagle = t.get("url", "").startswith(EAGLE) or "Eagle Eye" in t.get("title", "")
    proof = f"; proof {out_png}" if not rc else "; NO proof frame"
    return say(f"{'Eagle Eye' if is_eagle else 'NOT Eagle Eye'}: '{t.get('title')}' {t.get('url')}{proof}", 0 if is_eagle else 1)


def eagle_open(a: list[str]) -> int:
    page = (a[0] if a else "").strip("/")
    page = "" if page in ("", "home") else page
    url = f"{EAGLE}/{page}"
    rc, out = desk("open", url)
    if rc:
        return say(f"eagle_open failed: {out[:160]}", 1)
    if DRY:
        return say(f"Eagle Eye {page or 'home'} is up")
    t = tabs()
    ok = t.get("url", "").split("#")[0].rstrip("/") == url.rstrip("/")
    return say(f"Eagle Eye {page or 'home'} is up: '{t.get('title')}'" if ok else
               f"opened {url} but the visible tab is '{t.get('url')}'", 0 if ok else 1)


def pj_token(fresh: bool = False) -> str:
    """The projector VIEW token (may watch, never steer): $PJ_VIEW_TOKEN, else a 0600 cache, else Infisical utopia/prod
    via `cred` (~2 s, so it is cached under ~/.cache, never a tracked file and never printed)."""
    t = os.environ.get("PJ_VIEW_TOKEN", "")
    if t:
        return t
    cache = FRAMES / "pj-view-token"
    if not fresh and cache.exists():
        return cache.read_text().strip()
    p = subprocess.run(["cred", "get", "utopia", "PROJECTOR_VIEW_TOKEN"], capture_output=True, text=True, timeout=20)
    t = p.stdout.strip()
    if t:
        cache.touch(mode=0o600)
        cache.chmod(0o600)
        cache.write_text(t)
    return t


def hub_state(timeout: float = 2.0) -> dict:
    for fresh in (False, True):
        req = urllib.request.Request(f"{PJ_HUB}/api/state", headers={"Authorization": "Bearer " + pj_token(fresh)})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
            return d.get("state") if isinstance(d.get("state"), dict) else d
        except urllib.error.HTTPError as e:
            if e.code != 401 or fresh:
                raise RuntimeError(f"projector-hub {e.code} at {PJ_HUB}")
    raise RuntimeError("unreachable")


def wall_state(_a: list[str]) -> int:
    """What the projector shows (knowledge#14044). Tyler, 2026-11-15 23:09Z to horus: "What is currently on the
    projector? ... I just want to know what's on the projector." — answered from the hub's own state, this second."""
    try:   # a read: live under HORUS_TOOLS_DRYRUN too (it changes nothing)
        s = hub_state()
    except Exception as e:  # noqa: BLE001
        return say(f"projector: UNKNOWN, the hub did not answer ({str(e)[:100]}); say so, never guess", 1)
    title, url = (s.get("title") or "").strip(), s.get("url") or "?"
    bits = [f"'{title}' {url}" if title else url]
    if s.get("view"):
        bits.append(f"view {s['view']}")
    if s.get("zoom") not in (None, 1, 1.0):
        bits.append(f"zoom {s['zoom']}")
    if s.get("max_scroll"):
        bits.append(f"scrolled {s.get('scroll') or 0} of {s['max_scroll']}")
    tv = s.get("tv_viewers")
    if tv is not None:
        bits.append("the TV is painting it" if tv else "NOT reaching the TV (0 live viewers: he sees DashCast or nothing)")
    return say("projector shows " + "; ".join(bits))


def eagle_live_push(a: list[str]) -> int:
    text = " ".join(a).strip()
    if not text:
        return say("usage: eagle_live_push TEXT", 2)
    if DRY:
        with open(os.environ.get("HORUS_TOOLS_DRYLOG", os.devnull), "a") as f:
            f.write(f"POST {EAGLE_LIVE}/push {json.dumps({'text': text})}\n")
        return say("on Eagle Live (1 bar)")
    req = urllib.request.Request(f"{EAGLE_LIVE}/push", data=json.dumps({"text": text}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            n = json.load(r).get("clients", 0)
    except Exception as e:  # noqa: BLE001
        return say(f"eagle_live_push failed: {e}", 1)
    return say(f"on Eagle Live ({n} bar{'s' if n != 1 else ''})" if n else "Eagle Live has no bar connected; nobody saw it", 0 if n else 1)


MOUTH_OFF = Path(os.environ.get("VSL_MOUTH_OFF", Path.home() / ".local/state/vsl/mouth-off"))   # present = my mouth is off


def mouth(off: bool) -> None:
    if off:
        MOUTH_OFF.parent.mkdir(parents=True, exist_ok=True)
        MOUTH_OFF.write_text(f"{int(time.time())}\n")
    else:
        MOUTH_OFF.unlink(missing_ok=True)


DRY_ORDER = re.compile(r"(?:knowledge)?#\d{4,6}\b", re.I)

# knowledge#15113 / fleetmail 11440: a fuzzy start/stop intent instead of the rigid word "record". Tyler said "Agent Eagle start
# capture", "Star Catcher", "began capture" and every one was refused. A line starts a take only when it is a COMMAND addressed
# to the agent: an address, then nothing but start/stop-and-capture words. A line ABOUT recording ("are we recording", "I want
# to do a VSL", "we are not going to record", "let me know when you are ready") has other words in it, so it never matches.
ADDRESS = r"(?:agent\s+(?:eagle|horus|aura|orr|or|ego|eagles?)|eagle|horus)"
START_WORDS = {"start", "star", "begin", "began", "go", "record", "recording", "capture", "captured", "capturing", "catcher",
               "roll", "rolling"}
STOP_WORDS = {"stop", "end", "cut", "finish", "done"}
FILLER = {"okay", "ok", "now", "please", "the", "a", "it", "take", "and", "again", "real", "recording", "record", "capture",
          "catcher", "vsl", "up", "this", "that", "right", "yes", "yeah", "so", "all"}
NEGATION = re.compile(r"\b(not|no|never|don't|dont|won't|wont|isn't|isnt|cancel|nope)\b|n't\b")


def _command_words(said: str) -> list[str] | None:
    """The words of an addressed command with the address removed, or None when the line is not addressed / is negated."""
    t = re.sub(r"[^a-z' ]+", " ", said.lower().replace("\u2019", "'"))
    t = re.sub(r"\s+", " ", t).strip()
    if NEGATION.search(t) or not re.search(ADDRESS, t):
        return None
    return re.sub(ADDRESS, " ", t).split()


def _intent(said: str, words: set[str]) -> bool:
    rest = _command_words(said)
    if not rest or not any(w in words for w in rest):
        return False
    return all(w in words or w in FILLER for w in rest)


def start_intent(said: str) -> bool:
    return _intent(said, START_WORDS) and not stop_intent(said)


STOP_BARE = STOP_WORDS | {"that's", "thats", "it", "take", "recording", "record", "capture", "catcher", "obs", "okay", "ok", "the", "now",
                          "please", "this", "kill", "halt"}


def stop_intent(said: str) -> bool:
    """Architect order 11453 (knowledge#16394): a stop is a stop with or without the address ("Stop recording.", "Okay stop",
    "End it", "Cut", "That's it", "Done"). Only a negation or a line with other words in it ("I need to stop recording soon") is not."""
    if _intent(said, STOP_WORDS):
        return True
    t = re.sub(r"[^a-z' ]+", " ", said.lower().replace("\u2019", "'")).split()
    t = [w for w in t if not re.fullmatch(ADDRESS, w) and w not in ("agent", "eagle", "horus")]
    return bool(t) and not NEGATION.search(" ".join(t)) and (any(w in STOP_WORDS for w in t) or t[:2] in (["that's", "it"], ["thats", "it"])) and all(w in STOP_BARE for w in t)


TONE_PS = "[console]::Beep(1000,1000)"


def ack_tone() -> None:
    """A 1 s 1 kHz beep on the laptop: the only sound when a take rolls (my mouth stays off). Detached, best effort, never
    holds the start and never fails it. The laptop speaker is the one Tyler hears; there is no tone verb on voice-v3."""
    if DRY or os.environ.get("HORUS_NO_TONE"):
        return
    try:
        subprocess.Popen([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import horus_tools as h; h.eth_ps(h.TONE_PS, timeout=12)" % str(Path(__file__).resolve().parent)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass
DRY_MAX_SECS = 30


def restore_room() -> None:
    """knowledge#16394: a take stopped by hand (not by the gateway's own vsl_stop) left room scout in mode=recording, so none of the
    session's replies were spoken (lines.jsonl seq 2219-2224). The take's own start put it there (how=vsl-record); put it back.
    Root passes the gateway's wake gate (ears.py session_wake_refused); best effort, never fails the stop."""
    if DRY:
        return
    try:
        st = Path.home() / ".local/state/voice-v3"
        if json.loads((st / "switches.json").read_text()).get("mode") != "recording":
            return
        last = None
        for ln in (st / "lines.jsonl").read_text(errors="ignore").splitlines()[-400:]:
            if '"ev": "mode"' in ln:
                last = json.loads(ln)
        if last and last.get("how") == "vsl-record":
            subprocess.run(["sudo", "-n", "curl", "-s", "-m", "5", "-X", "POST", "http://127.0.0.1:8811/mode", "-H", "content-type: application/json",
                            "-d", '{"mode":"conversation"}'], capture_output=True, timeout=10)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass


def vsl_rec(a: list[str]) -> int:
    """A vsl call that times out means the laptop is unreachable: one line, exit 1, no traceback."""
    try:
        return _vsl_rec(a)
    except subprocess.TimeoutExpired as e:
        verb = a[0] if a else "?"
        print(f"vsl: OBS UNKNOWN (laptop unreachable, vsl {verb} timed out after {e.timeout:g} s)")
        return 1


def _vsl_rec(a: list[str]) -> int:
    if a[:1] == ["arm"]:   # does nothing but mark my mouth off until `vsl_rec stop`
        mouth(True)
        print("armed")
        return 0
    if a[:1] == ["status"]:   # a read: is OBS recording or streaming, and which take
        rc, out = run(["vsl", "status"], timeout=30)
        print(out.strip()[:600])
        return rc and 1
    if a[:1] == ["stop"]:
        if "--said" in a:   # his words given: only a stop intent addressed to the agent stops the take
            i = a.index("--said")
            words = a[i + 1] if i + 1 < len(a) else ""
            if not stop_intent(words):
                return say(f"not stopping: Tyler's words ('{words[:60]}') are not a stop command", 1)
        rc, out = run(["vsl", "stop", "--fast"], timeout=600)
        mouth(False)
        if not rc:
            restore_room()
        return say("stopped" if not rc else f"vsl stop failed: {out[-160:]}", rc and 1)
    if a[:1] != ["start"] or len(a) < 2:
        return say('usage: vsl_rec start NAME --said "TYLER\'S WORDS" [--script FILE] | vsl_rec start dryrun-NAME --dry-run --order "knowledge#N ..." | vsl_rec arm | vsl_rec stop', 2)
    name, rest = a[1], a[2:]
    said = ""
    if "--said" in rest:
        i = rest.index("--said")
        said = rest[i + 1] if i + 1 < len(rest) else ""
        rest = rest[:i] + rest[i + 2:]
    dry = "--dry-run" in rest   # knowledge#15113: an Architect-ordered, 30 s max rehearsal; every other path keeps the Tyler-word gate
    if dry:
        rest.remove("--dry-run")
        order = ""
        if "--order" in rest:
            i = rest.index("--order")
            order = rest[i + 1] if i + 1 < len(rest) else ""
            rest = rest[:i] + rest[i + 2:]
        if not DRY_ORDER.search(order) or not name.startswith("dryrun-"):
            return say("not recording: --dry-run needs --order naming a knowledge issue (knowledge#15113) and a take name starting dryrun-", 1)
        mouth(True)
        rc, out = run(["vsl", "rec", name], timeout=120)
        if rc:
            mouth(False)
            return say(f"vsl start failed: {out[-160:]}", 1)
        with open(Path.home() / ".local/state/vsl/dryrun-takes.log", "a") as f:
            f.write(f"{time.strftime('%FT%TZ', time.gmtime())}\tDRY-RUN\t{name}\t{order[:120]}\tauto-stop {DRY_MAX_SECS}s\n")
        # A plain Popen child is reaped when the calling shell/tool session ends (measured 2026-11-18: the take rolled 54 s,
        # the sleep never fired). A transient user unit outlives the caller; Popen stays the fallback when systemd-run is absent.
        stop_cmd = ["sh", "-c", f"sleep {DRY_MAX_SECS}; exec \"$0\" stop", str(Path(__file__).resolve().parent / "bin/vsl_rec")]
        unit = ["systemd-run", "--user", "--quiet", "-p", "KillMode=process", "-u", f"vsl-dryrun-autostop-{int(time.time())}", "-E", "FLEET_NOTIFY=off",
                "-E", f"PATH={os.environ.get('PATH', '')}", "-E", f"HORUS_KB={KB}", *stop_cmd]
        try:
            ok = subprocess.run(unit, capture_output=True, timeout=15).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if not ok:
            subprocess.Popen(stop_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        print(f"dry-run take {name} rolling (DRY-RUN, auto-stops in {DRY_MAX_SECS} s)")
        return 0
    if not start_intent(said):
        return say(f"not recording: Tyler's words ('{said[:60]}') are not a start command addressed to Eagle", 1)
    mouth(True)
    rc, out = run(["vsl", "rec", name], timeout=120)
    if rc:
        mouth(False)   # nothing started: my mouth is not off for a take that is not rolling   # Tyler 11-17 11:42 PM: start = OBS StartRecord only; vsl start ran layout.ahk (new Chrome, Moonlight hidden)
    if not rc:   # Tyler 11-17/11-18, said 3x (#15185): nothing is said once the take rolls; a 1 s tone is the only ack
        ack_tone()
        return 0
    return say(f"vsl start failed: {out[-160:]}", 1)


def obs_mic(a: list[str]) -> int:
    """OBS's Mic input: no argument lists what OBS offers and what it uses now; `obs_mic DJI` points it at that device and
    reads it back (`vsl mic`, one websocket request each, ~0.1 s). Tyler 2026-11-17 22:10-22:17 asked five times to put OBS
    on the DJI mic: the answer is this one call. If it says OBS lists no DJI, Windows is not presenting the device (it is
    off, not paired, or its receiver is unplugged): say that in one line; never cycle Windows devices (47 s, no effect)."""
    rc, out = run(["vsl", "mic", *a], timeout=40)
    return say(out.strip()[-300:] or "vsl mic gave no answer", rc and 1)


def asks(_a: list[str]) -> int:
    rc, out = run(["fleetmail", "asks"])   # "asks" is a read verb: live in dry-run too
    print(out)
    return rc and 1


def lane_ping(a: list[str]) -> int:
    if len(a) < 2 or a[0] not in LANES:
        return say(f"usage: lane_ping {{{','.join(sorted(LANES))}}} TEXT", 2)
    rc, out = run(["fleetmail", "send", a[0], " ".join(a[1:])])
    return say(f"sent to {a[0]}: {out.strip()}" if not rc else f"fleetmail failed: {out[:160]}", rc and 1)


# ── knowledge#15102: small edits in place. Tyler: "small changes to architecture diagrams ... takes 5 minutes". The live file is
# edited and read back at once (visible first); the commit and push are a detached background step as the fleet bot, so a
# slow git never holds the floor. Never `git add -A`: only the one file. Roots are an allowlist (HORUS_EDIT_ROOTS, ':'-separated).
BOT = ("utopia-models-fleet[bot]", "301601089+utopia-models-fleet[bot]@users.noreply.github.com")
EDIT_LOG = FRAMES / "quick-edit.log"


def edit_roots() -> list[Path]:
    env = os.environ.get("HORUS_EDIT_ROOTS")
    raw = env.split(":") if env else [str(KB), str(Path.home() / "dev/eagle-eye"), str(Path.home() / ".local/share/eagle-live")]
    return [Path(r).resolve() for r in raw if r]


def git_root(p: Path) -> Path | None:
    for d in [p.parent, *p.parent.parents]:
        if (d / ".git").exists():
            return d
    return None


def commit_push(path: str, msg: str) -> int:
    """The detached step: commit ONE file as the fleet bot, then push (rebase on a race). Logs one line to EDIT_LOG."""
    p = Path(path)
    root = git_root(p)
    ok, note = False, "no git root"
    if root is not None:
        g = ["git", "-C", str(root), "-c", f"user.name={BOT[0]}", "-c", f"user.email={BOT[1]}"]
        rel = str(p.relative_to(root))
        steps = [g + ["add", "--", rel], g + ["commit", "-q", "-m", msg, "--", rel]]
        if os.environ.get("HORUS_EDIT_NOPUSH") != "1":
            steps += [g + ["pull", "-q", "--rebase", "--autostash"], g + ["push", "-q", "origin", "HEAD"]]
        for c in steps:
            r = subprocess.run(c, capture_output=True, text=True, timeout=120)
            if r.returncode:
                note = (r.stderr or r.stdout).strip()[:160]
                break
        else:
            ok, note = True, "committed" + ("" if os.environ.get("HORUS_EDIT_NOPUSH") == "1" else " and pushed")
    EDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(EDIT_LOG, "a") as f:
        f.write(f"{time.strftime('%FT%TZ', time.gmtime())}\t{'ok' if ok else 'FAILED'}\t{path}\t{note}\n")
    return 0 if ok else 1


def quick_edit(a: list[str]) -> int:
    if a[:1] == ["_commit"]:
        return commit_push(a[1], a[2])
    if a[:1] == ["status"]:
        rows = EDIT_LOG.read_text().splitlines()[-5:] if EDIT_LOG.exists() else []
        bad = [r for r in rows if "\tFAILED\t" in r]
        print("\n".join(rows) or "no quick edits yet")
        return 1 if bad else 0
    usage = "usage: quick_edit FILE --old TEXT --new TEXT [--shot] [--msg MESSAGE] | quick_edit status"
    if not a or "--old" not in a or "--new" not in a:
        return say(usage, 2)
    opts, i, file = {}, 0, None
    while i < len(a):
        if a[i] in ("--old", "--new", "--msg") and i + 1 < len(a):
            opts[a[i]], i = a[i + 1], i + 2
        elif a[i] == "--shot":
            opts["--shot"], i = True, i + 1
        elif file is None and not a[i].startswith("--"):
            file, i = a[i], i + 1
        else:
            return say(usage, 2)
    if file is None:
        return say(usage, 2)
    p = Path(file).expanduser().resolve()
    if not any(p == r or r in p.parents for r in edit_roots()):
        return say(f"quick_edit refuses {p}: not under an editable root ({', '.join(str(r) for r in edit_roots())})", 1)
    try:
        text = p.read_text()
    except OSError as e:
        return say(f"quick_edit cannot read {p}: {e}", 1)
    old, new = opts["--old"], opts["--new"]
    n = text.count(old)
    if not old or n != 1:
        return say(f"quick_edit: the old text occurs {n} times in {p.name} (needs exactly 1); nothing changed", 1)
    tmp = p.with_name(p.name + ".qe-tmp")
    tmp.write_text(text.replace(old, new, 1))
    os.replace(tmp, p)
    back = p.read_text()
    if new not in back or old in back.replace(new, ""):
        return say(f"quick_edit: read-back of {p.name} disagrees; check the file", 1)
    proof = ""
    if opts.get("--shot"):
        out_png = str(FRAMES / f"edit-{int(time.time())}.png")
        rc, _ = run(["desk-input", "shot", out_png])
        proof = f"; proof frame {out_png}" if not rc else "; proof frame FAILED (look at the surface yourself)"
    msg = opts.get("--msg") or f"quick edit: {p.name}"
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "quick_edit", "_commit", str(p), msg],
                     start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return say(f"edited {p.name} in place, read back OK{proof}; commit and push run in the background")


def desk_run(a: list[str]) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import desk_run as dr
    return dr.main(a)


# ── knowledge#15113: the voice turn's own memory and manners. Measured 2026-11-18 (transcript + lines.jsonl): 27 of 27 canary and
# chaos lines were answered although they said "make no reply"; 30 of 137 replies ran over 35 words; replies played inside his
# thinking pauses (the gateway's QUIET_S is 1.0 s, the turn holder waits 2.5-4.0 s); a compaction (3 today) drops his earlier asks.
VOICE_LINES = Path(os.environ.get("HORUS_VOICE_LINES", str(Path.home() / ".local/state/voice-v3/lines.jsonl")))
ACK_OPEN = re.compile(r"^\W*(got it|on it|okay|ok|mm-?hm+|go on|listening|i'?m here|yes, pharaoh\?|standing by|noted|understood|sure|alright)\b", re.I)
MACHINE_LINE = re.compile(r"^(voice canary|chaos test|\(late)|make no reply|no reply needed", re.I)


def _tail_rows(path: Path, nbytes: int = 3_000_000) -> list[dict]:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            start = max(0, f.tell() - nbytes)
            f.seek(start)
            raw = f.read().decode("utf-8", "replace").splitlines()[1 if start else 0:]
    except OSError:
        return []
    rows = []
    for ln in raw:
        try:
            rows.append(json.loads(ln))
        except ValueError:
            pass
    return rows


def heard_rows(rows: list[dict], since: float, n: int) -> list[dict]:
    """His finals (machine lines dropped) with whether a reply was heard, newest last. answered comes from the gateway's linelat row for the same utt."""
    ans = {r.get("utt"): r for r in rows if r.get("ev") == "linelat"}
    fin_t = [r["t"] for r in rows if r.get("ev") == "final"]
    say_t = [r["t"] for r in rows if r.get("ev") in ("say", "midturn_say")]
    out = []
    for r in rows:
        if r.get("ev") != "final" or r.get("t", 0) < since or not r.get("text"):
            continue
        if MACHINE_LINE.match(r["text"].strip()) or r.get("via") in ("canary", "chaos"):
            continue
        lat = ans.get(r.get("utt"))
        nxt = min((x for x in fin_t if x > r["t"]), default=r["t"] + 600)
        if lat is not None:
            answered = bool(lat.get("answered"))
        else:   # no latency row: a spoken line before his next final counts as heard back, silence is unknown only when none was logged
            answered = True if any(r["t"] < x <= nxt for x in say_t) else None
        out.append({"t": r["t"], "seq": r.get("seq"), "text": r["text"].strip(),
                    "answered": answered,
                    "first_s": None if lat is None else lat.get("first_s")})
    return out[-n:]


def heard(a: list[str]) -> int:
    """heard [N] [--since HOURS]: the running log of what Tyler said to me, from the gateway's own rows (read now, never from memory).
    One line per ask: MT time, seq, answered or NOT HEARD BACK, his words. Read it first after a compaction or a long background turn."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    n, hours = 15, 6.0
    it = iter(a)
    for x in it:
        if x == "--since":
            hours = float(next(it, "6"))
        elif x.isdigit():
            n = int(x)
    rows = heard_rows(_tail_rows(VOICE_LINES), time.time() - hours * 3600, n)
    if not rows:
        return say("heard: no finals of his in that window (is the gateway log readable?)", 1)
    tz = ZoneInfo(os.environ.get("TYLER_TZ", "America/New_York"))
    for r in rows:
        when = datetime.fromtimestamp(r["t"], tz).strftime("%-I:%M %p")
        tag = "?" if r["answered"] is None else ("heard back" if r["answered"] else "NOT HEARD BACK")
        print(f"{when} #{r['seq']} [{tag}] {r['text'][:160]}")
    open_ = sum(1 for r in rows if r["answered"] is False)
    print(f"-- {len(rows)} lines, {open_} not heard back")
    return 0


def lint_reply(text: str) -> list[str]:
    """Voice-reply rules from CLAUDE.md and the ears channel: why a line should not be spoken as written. Empty list = fine."""
    t = (text or "").strip()
    if not t:
        return []
    bad, words = [], len(t.split())
    if words > 35:
        bad.append(f"{words} words (max 35, aim 25)")
    elif words > 25:
        bad.append(f"{words} words (aim 25)")
    if ACK_OPEN.match(t):
        bad.append("opens with an acknowledgement")
    if re.search(r"[`*#]|https?://|^\s*[-\u2022] ", t, re.M):
        bad.append("markdown, a URL or a list (it is spoken aloud)")
    if t.lower().count("pharaoh") > 1:
        bad.append("his name more than once")
    return bad


def say_lint(a: list[str]) -> int:
    """say_lint TEXT: PASS, or FAIL with the reasons, before a reply or an unprompted speak goes out."""
    bad = lint_reply(" ".join(a))
    print("PASS" if not bad else "FAIL: " + "; ".join(bad))
    return 1 if bad else 0


def quiet_for(rows: list[dict], now: float) -> float:
    """Seconds since his last heard word or part (interim, part, final) in the gateway log; large when none."""
    last = max((r["t"] for r in rows if r.get("ev") in ("interim", "part", "final") and r.get("t", 0) <= now), default=0.0)
    return now - last if last else 1e9


def speak_gate(a: list[str]) -> int:
    """speak_gate [--need S=4] [--wait S=20]: exit 0 and QUIET when he has said no word for S seconds (4 = the turn holder's open-part
    wait, so his thinking pause is not mistaken for the end); else wait up to --wait for it, then exit 1 TALKING. Run it before an
    UNPROMPTED mcp__ears__speak (a worker result, a milestone); a reply to his final needs no gate, the gateway already holds that."""
    need, wait = 4.0, 20.0
    it = iter(a)
    for x in it:
        if x == "--need":
            need = float(next(it, "4"))
        elif x == "--wait":
            wait = float(next(it, "20"))
    end = time.time() + wait
    while True:
        q = quiet_for(_tail_rows(VOICE_LINES, 400_000), time.time())
        if q >= need:
            return say(f"QUIET {min(q, 999):.1f}s")
        if time.time() >= end:
            return say(f"TALKING (last word {q:.1f}s ago, need {need:.0f}s): hold the line", 1)
        time.sleep(0.5)


TOOLS = {f.__name__: f for f in (laptop_state, laptop_fix, laptop_audio_check, mic_gain, obs_mic, laptop_do, desk_do, desk_run, eagle_read, eagle_open, wall_state, eagle_live_push,
                                 vsl_rec, asks, lane_ping, quick_edit, heard, say_lint, speak_gate)}


def main() -> int:
    FRAMES.mkdir(parents=True, exist_ok=True)
    name, args = Path(sys.argv[0]).name, sys.argv[1:]
    if name not in TOOLS:
        if not args or args[0] not in TOOLS:
            print(__doc__)
            return 2
        name, args = args[0], args[1:]
    return TOOLS[name](args)


if __name__ == "__main__":
    sys.exit(main())
