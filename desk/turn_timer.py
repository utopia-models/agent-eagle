#!/usr/bin/env python3
"""turn_timer.py — Claude Code hook for the voice turn speed rule (knowledge#16394 c). Blocks the 4th foreground tool call of a turn
that has not spawned an agent (a background Agent / run_in_background call), so the work goes to hands, not into a silent turn.

  UserPromptSubmit  -> resets the turn's counter
  PreToolUse        -> counts; exit 2 with the reason on stderr blocks the call
State: $HORUS_TURN_STATE (default ~/.local/state/eagle-tools/turn-<session>.json). `replay(events)` is the pure core the test feeds.
Wire in the horus settings hook block: UserPromptSubmit and PreToolUse both run `turn_timer.py`.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

LIMIT = 4


def spawns_agent(tool: str, inp: dict) -> bool:
    return tool in ("Agent", "Task") or bool(inp.get("run_in_background"))


def step(state: dict, ev: dict) -> tuple[dict, str]:
    """One hook event -> (new state, block reason or '')."""
    if ev.get("hook_event_name") == "UserPromptSubmit":
        return {"fg": 0, "agent": False}, ""
    tool, inp = ev.get("tool_name", ""), ev.get("tool_input") or {}
    if spawns_agent(tool, inp):
        return {**state, "agent": True}, ""
    fg = state.get("fg", 0) + 1
    state = {**state, "fg": fg}
    if fg >= LIMIT and not state.get("agent"):
        return state, f"turn speed rule: foreground tool call {fg} with no agent spawned; hand the work to a background Agent"
    return state, ""


def replay(events: list[dict]) -> list[str]:
    st, out = {"fg": 0, "agent": False}, []
    for e in events:
        st, why = step(st, e)
        out.append(why)
    return out


def main() -> int:
    ev = json.load(sys.stdin)
    sid = str(ev.get("session_id", "x")).replace("/", "_")
    base = Path(os.environ.get("HORUS_TURN_STATE") or Path.home() / ".local/state/eagle-tools")
    f = base / f"turn-{sid}.json"
    try:
        st = json.loads(f.read_text())
    except (OSError, ValueError):
        st = {"fg": 0, "agent": False}
    st, why = step(st, ev)
    base.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(st))
    if why:
        print(why, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
