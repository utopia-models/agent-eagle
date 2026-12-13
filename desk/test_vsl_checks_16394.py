import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import script_lint, script_list, turn_timer, vsl_ready


def test_lint_flags_line_numbers():
    bad = script_lint.lint_script("# T\nWe don't ship.\nOne. Two.\nClean line here.\nTyler's take is fine.\n")
    assert bad == ["line 2: contraction \"don't\"", "line 3: more than one sentence on the line"], bad
    assert not script_lint.lint_script("A line.\nAnother line.\n")


def test_lint_cues_verbatim():
    sheet = "| id | on | lead | act |\n|--|--|--|--|\n| C0 | (take starts) | | click tab1 |\n| C1 | we ship fast | 1 | click tab2 |\n| C2 | never said | 1 | click tab1 |\n"
    bad = script_lint.lint_cues("We ship fast.\n", sheet)
    assert bad == ["cue C2: phrase 'never said' is not in the script verbatim"], bad


def test_script_list_one_marker(tmp_path):
    for n, t in (("a.md", "alpha beta"), ("b.md", "gamma delta epsilon")):
        (tmp_path / n).write_text(t)
    rows = script_list.listing(tmp_path, "gamma  delta\nepsilon")
    assert [r["loaded"] for r in rows] == [False, True] and [r["words"] for r in rows] == [2, 3]
    assert sum(r["loaded"] for r in script_list.listing(tmp_path, "nothing")) == 0


def ev(tool, **inp):
    return {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": inp}


def test_turn_timer_blocks_fourth():
    P = {"hook_event_name": "UserPromptSubmit"}
    assert [bool(x) for x in turn_timer.replay([P, ev("Bash"), ev("Read"), ev("Bash"), ev("Bash")])] == [False, False, False, False, True]
    assert not any(turn_timer.replay([P, ev("Bash"), ev("Agent"), ev("Read"), ev("Bash"), ev("Bash"), ev("Bash")]))
    assert not any(turn_timer.replay([P, ev("Bash", run_in_background=True)] + [ev("Read")] * 5))
    assert turn_timer.replay([P] + [ev("Read")] * 4 + [P] + [ev("Read")] * 3)[-1] == ""


GOOD = dict(chrome=(True, False), tab1_url="architecture.utopiamodels.ai/command-center", tab2_url="architecture.utopiamodels.ai/",
            beat=0, obs=(True, False, False), eagle_live_first="hello", pending_first="hello", mic="DJI Mic", level_db=-12.0, cue_rc=0)


def test_ready_pass_and_each_fail():
    assert vsl_ready.judge(GOOD) == []
    for k, v, word in (("chrome", (True, True), "maximized"), ("beat", 3, "beat 3"), ("obs", (True, True, False), "in front"),
                       ("pending_first", "other", "eagle_live"), ("level_db", -70.0, "level"), ("cue_rc", 1, "cue"), ("tab1_url", None, "tab1_url")):
        r = vsl_ready.judge({**GOOD, k: v})
        assert r and word in " ".join(r), (k, r)
