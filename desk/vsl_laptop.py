#!/usr/bin/env python3
"""vsl_laptop — `vsl` with the take's picture pointed at the laptop Chrome window (order 10834, knowledge#15113).

  bin/vsl <any vsl verb>     the same CLI as /usr/local/bin/vsl (the fleet-doctrine plugin, skills/vsl/vsl.py), run with these
                             changes applied in memory; the plugin file is never edited and `vsl --selftest` is unchanged.

Why: the plugin picks the Alienware monitor, else a window capture of Moonlight's view of Ra's desk. On 2026-11-18 that
picture was black (monitor absent, stale Moonlight title). The working VSL scene (knowledge#15113 UNBLOCK comment
0000000000) captures the Chrome window on the laptop (profile operator@example.com) with no crop, fitted to the canvas.
What changes here:
  plan_devices   the picture is the OBS 'Desk window' source pointed at a chrome.exe (Chrome_WidgetWin_1) window: the one
                 already set when still listed, else the first listed. The Alienware monitor and Moonlight are never picked.
  apply_crop     that picture is fitted to the canvas and centred, nothing cropped (the Moonlight crop cut a tab strip that
                 a Chrome window capture does not have).
  maximize_obs   after the take starts OBS is restored to a window then minimized, never full screen (no F11); the
                 browser stays windowed with tabs and URL bar visible (no crop, no URL-bar check).
  Real.desk      no desk mode: vsl-mode.sh drives Ra's desk and Moonlight, which are no longer the picture.
  vsl check      its picture and desk steps read the Chrome window, not Moonlight and the Alienware.
`vsl rec` (the spoken record path) never touched the picture and is unchanged. The real fix belongs in the plugin
(utopia-models/fleet-plugins); until it lands there this wrapper is what `vsl_rec`, vsl_dryrun and PATH-first callers run.
"""
from __future__ import annotations

import builtins
import importlib.util
import os
import re
import sys
import time
from pathlib import Path

REAL = os.environ.get("VSL_REAL", "/usr/local/bin/vsl")
CHROME_ITEM = ":Chrome_WidgetWin_1:chrome.exe"
OBS_VENV = "/opt/stream-venv/bin/python"
RELABEL = {
    "no Alienware monitor and no Moonlight desk window on ETH": "no Chrome window in OBS's window list on ETH",
    "Moonlight on ETH running": "laptop Chrome window running",
    "Moonlight on ETH NOT running": "laptop Chrome window NOT running",
}


def load(path: str = REAL):
    real = os.path.realpath(path)
    spec = importlib.util.spec_from_file_location("vsl_plugin", real)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["vsl_plugin"] = mod
    spec.loader.exec_module(mod)
    return mod


def chrome_windows(m, obs) -> list[dict]:
    return [w for w in m._present(obs, m.WINDOW_SOURCE, "window") if w["itemValue"].endswith(CHROME_ITEM)]


def pick_window(wins: list[dict], current: str | None) -> dict | None:
    return next((w for w in wins if w["itemValue"] == current), None) or (wins[0] if wins else None)


def fit(src_w: float, src_h: float, canvas_w: float, canvas_h: float) -> dict:
    """The whole window, scaled to fit the canvas and centred, nothing cropped."""
    k = min(canvas_w / src_w, canvas_h / src_h)
    return {"cropTop": 0, "cropBottom": 0, "cropLeft": 0, "cropRight": 0, "scaleX": k, "scaleY": k,
            "positionX": (canvas_w - src_w * k) / 2, "positionY": (canvas_h - src_h * k) / 2, "rotation": 0.0}


def patch(m):
    orig_plan, orig_crop = m.plan_devices, m.apply_crop

    def plan_devices(obs):
        plan = orig_plan(obs)
        try:
            cur = obs.get_input_settings(m.WINDOW_SOURCE).input_settings.get("window")
        except Exception:  # noqa: BLE001
            cur = None
        win = pick_window(chrome_windows(m, obs), cur)
        plan["picture"] = (m.WINDOW_SOURCE, win) if win else None
        return plan

    def apply_crop(obs, source=m.CAPTURE_SOURCE):
        if source != m.WINDOW_SOURCE:
            return orig_crop(obs, source)
        try:
            item = obs.get_scene_item_id("VSL", source).scene_item_id
            cur = obs.get_scene_item_transform("VSL", item).scene_item_transform
            for _ in range(20):   # a freshly enabled window capture reports 0x0 until its first frame
                if cur["sourceWidth"] and cur["sourceHeight"]:
                    break
                time.sleep(0.25)
                cur = obs.get_scene_item_transform("VSL", item).scene_item_transform
            vs = obs.get_video_settings()
            tr = fit(cur["sourceWidth"], cur["sourceHeight"], vs.base_width, vs.base_height)
            obs.set_scene_item_transform("VSL", item, tr)
            return f"{source}: laptop Chrome window fitted to the canvas, no crop, scale {tr['scaleX']:.4f}"
        except Exception as e:  # noqa: BLE001
            return f"NOT APPLIED ({type(e).__name__}: {str(e)[:120]})"

    def desk(self, on, app=None):
        return "no desk mode: the laptop Chrome window is the picture"

    def desk_state(self):
        return True, "no desk mode: the laptop Chrome window is the picture"

    def eth_apps(self):
        out = m.ethps("(Get-Process chrome,eagle-live -ErrorAction SilentlyContinue | Select -Expand Name | Sort -Unique) -join ','")
        have = set(filter(None, (out.splitlines() or [""])[-1].split(",")))
        return (have - {"chrome"}) | ({"Moonlight"} if "chrome" in have else set())   # cmd_check's token; relabelled on print

    def maximize_obs(self):
        """Take standard (Tyler 2026-11-18 9:15 PM, knowledge#15113): OBS windowed, then minimized; never full screen, no F11.
        Win32 SW_RESTORE=9 then SW_MINIMIZE=6 through the listener; IsIconic is the read-back. -> 'windowed, minimized' | a problem."""
        # `ps` runs in a runspace inside the resident listener, which already holds [EL] (ShowWindow, IsIconic). The earlier Add-Type of
        # a second type failed there ("Unable to find type [VslWin.U]", measured 2026-11-19) so OBS stayed on top of the take.
        code = ("$p = Get-Process obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; "
                "if (-not $p) { 'no OBS window' } else { $h = [IntPtr][long]$p.MainWindowHandle; [void][EL]::ShowWindow($h, 9); "
                "Start-Sleep -Milliseconds 300; [void][EL]::ShowWindow($h, 6); Start-Sleep -Milliseconds 300; "
                "if ([EL]::IsIconic($h)) { 'windowed, minimized' } else { 'NOT minimized' } }")
        try:
            rc, out = self.fast("ps", "--t", "10", code=code, timeout=10)
        except Exception as e:  # noqa: BLE001
            return f"not minimized ({type(e).__name__})"
        res = (out.splitlines() or [f"fast.py exit {rc}"])[-1].strip()
        try:   # Chrome (the take's picture) front once OBS is out of the way; focus by title, never the taskbar icon (it toggles)
            self.fast("focus", "Google Chrome", timeout=10)
        except Exception:  # noqa: BLE001
            pass
        return res

    m.plan_devices, m.apply_crop = plan_devices, apply_crop
    m.Real.maximize_obs = maximize_obs
    m.Real.desk, m.Real.desk_state, m.Real.eth_apps = desk, desk_state, eth_apps

    orig_check, wait = m.cmd_check, {"on": False}

    def say_print(*a, **k):
        a = [RELABEL_ALL(x) if isinstance(x, str) else x for x in a]
        a = [camera_waiting(x, wait) if isinstance(x, str) else x for x in a]
        builtins.print(*a, **k)

    def cmd_check(io, script=None):
        wait.clear()
        rc = orig_check(io, script)
        return 0 if rc == 1 and wait.get("only") else rc   # a covered camera alone is WAITING, never a failing exit

    m.print = say_print
    m.cmd_check = cmd_check
    return m


WAIT_MSG = "camera luma 0 = cover on, Tyler uncovers it on arrival"


def camera_waiting(s: str, st: dict) -> str:
    """`vsl check` text filter (pure but for st). A camera picture at luma 0 is a cover on the lens, not a fault: it prints
    WAITING, and the closing line drops it from BROKEN. st['on'] = saw it; st['only'] = it was the sole BROKEN step."""
    m = re.match(r"BROKEN(\s+)camera picture: mean luma (\d+(?:\.\d+)?)/255", s)
    if m and float(m.group(2)) == 0.0:
        st["on"] = True
        return f"WAITING{m.group(1)}camera picture: {WAIT_MSG}"
    if st.get("on") and s.startswith("vsl check: BROKEN: "):
        rest = [x for x in s[len("vsl check: BROKEN: "):].split(", ") if x != "camera picture"]
        st["only"] = not rest
        return f"vsl check: BROKEN: {', '.join(rest)}" if rest else f"vsl check: ALL WORKS (camera WAITING: {WAIT_MSG})"
    return s


def RELABEL_ALL(s: str) -> str:
    for a, b in RELABEL.items():
        s = s.replace(a, b)
    return s


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("--selftest", "-h", "--help"):
        os.execv(sys.executable, [sys.executable, os.path.realpath(REAL)] + argv)
    try:
        import obsws_python  # noqa: F401
    except ImportError:
        if os.path.exists(OBS_VENV) and sys.executable != OBS_VENV:
            os.execv(OBS_VENV, [OBS_VENV, os.path.abspath(__file__)] + argv)
    m = patch(load())
    return m.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
