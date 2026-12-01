"""laptop_act + vsl_laptop (order 10834): cue verbs act on the laptop Chrome window; the picture is that window."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import laptop_act as la
import vsl_laptop as vl


def test_translate():
    assert la.translate("key", ["Right"]) == [["key", "Right"]]
    assert la.translate("click", ["10", "20"]) == [["click", "10", "20"]]
    assert la.translate("scroll", ["-3"]) == [["scroll", "-3"]]
    assert la.translate("move", ["5", "6"]) == [["move", "5", "6"]]
    assert la.translate("open", ["https://x.test/a"]) == [["key", "ctrl+l"], ["type", "https://x.test/a"], ["key", "enter"]]
    for v in ("click-text", "tab", "bogus"):
        try:
            la.translate(v, ["a"])
            assert False, v
        except la.Unsupported:
            pass


def test_run_focuses_chrome_once_then_acts():
    la._last_focus[0] = 0.0
    calls = []
    runner = lambda argv: (calls.append(argv) or (0, "ok"))  # noqa: E731
    assert la.run("key", ["Right"], runner=runner)[0] == 0
    assert la.run("scroll", ["2"], runner=runner)[0] == 0
    assert calls == [["focus", "Google Chrome"], ["key", "Right"], ["scroll", "2"]]


def test_run_surfaces_a_refusal():
    la._last_focus[0] = 0.0
    rc, out = la.run("key", ["Right"], runner=lambda a: (8, "a take is recording"))
    assert rc == 8 and "take is recording" in out
    assert la.run("click-text", ["x"], dry=True)[0] == 2


def test_fit_centres_without_crop():
    t = vl.fit(1920, 1140, 2560, 1368)
    assert abs(t["scaleX"] - 1.2) < 1e-6 and t["cropTop"] == t["cropLeft"] == 0 and abs(t["positionX"] - 128) < 1e-6


def test_pick_window_prefers_current_and_only_chrome():
    a = {"itemValue": "A - Google Chrome:Chrome_WidgetWin_1:chrome.exe"}
    b = {"itemValue": "B - Google Chrome:Chrome_WidgetWin_1:chrome.exe"}
    assert vl.pick_window([a, b], b["itemValue"]) is b and vl.pick_window([a, b], "gone") is a and vl.pick_window([], None) is None


def test_plan_picks_chrome_never_moonlight_or_alienware():
    m = types.SimpleNamespace(WINDOW_SOURCE="Desk window", CAPTURE_SOURCE="Alienware", Real=type("R", (), {}), ethps=None, print=None)
    items = [{"itemValue": "Server Ra - Desk horus - Moonlight:SDL_app:Moonlight.exe"},
             {"itemValue": "Hipaa - Google Chrome:Chrome_WidgetWin_1:chrome.exe"}]
    m._present = lambda obs, src, prop: items
    m.plan_devices = lambda obs: {"camera": 1, "mic": 1, "picture": ("Alienware", None)}
    m.apply_crop = lambda obs, source=None: "orig"
    vl.patch(m)
    obs = types.SimpleNamespace(get_input_settings=lambda s: types.SimpleNamespace(input_settings={"window": None}))
    pic = m.plan_devices(obs)["picture"]
    assert pic[0] == "Desk window" and "chrome.exe" in pic[1]["itemValue"]
    assert "Moonlight" not in m.Real.desk_state(None)[1] and m.Real.desk(None, True).startswith("no desk mode")
