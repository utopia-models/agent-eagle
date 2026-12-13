> Eagle work is tracked under fleet#2097; context home: `docs/features/eagle-upgrades/README.md`.

# horus tools

Helpers for the horus agent: `horus_tools.py` (laptop/desk plumbing), `vsl_cue_lint.py` (refuses a cue sheet with an empty `on` or nothing to do), `prompt_lint.py`
(flags persona and seat wording in an agent prompt before it is sent), `patches/` (patches for files this repo does not own).

## Editing a VSL script (the supported path)

The pull timer `eagle-live-script-pull.timer` force-checks-out `origin/main` in `~/.local/share/eagle-live/knowledge` every 20 s, so a local edit
to `net/work/vsl/<take>/horus-script.md` or `tyler-script.md` there is reverted. Do not edit the repo checkout.

Eagle Live's tabs read the state directory (`~/.config/systemd/user/eagle-live-display.service`):
- `EAGLE_LIVE_SPEAKER_SCRIPT` = `~/.local/state/eagle-live-display/tyler-script.md` (the SPEAKER SCRIPT tab; the repo copy is only `EAGLE_LIVE_TYLER_SCRIPT`)

So write through the server: `eagle-live-say FILE` replaces the speaker script (`--undo` restores the
previous one; `eagle-live-say` alone prints the live state). Then run `vsl_script_sync.sh` to copy both files into the repo path (default `net/work/vsl/ai-automation`; pass another package dir as the
argument) in a private worktree and open a PR, so the repo copy follows. It reads the state files and never writes them. Merge the
PR with `gh api -X PUT repos/utopia-models/knowledge/pulls/N/merge -f merge_method=squash`.

## horus_status (knowledge#15327)
`bin/horus_status` prints Horus's live status block (Eagle Eye hunts, VSL studio rows, the Eagle Live prompter script);
`--hook` prints only on change, for a UserPromptSubmit hook in `hook-settings.horus.json` (latency doc section 6.1).
Not yet wired on Ra: no ssh path from hub-host to Ra as horus (tailnet policy), so the hook entry is a follow-up there.

## Eagle self-review upgrades (knowledge#16220)
- `vsl_preflight` (bin/vsl_preflight): run by `vsl_take start`; refuses to arm on a black test frame, missing Ra/laptop take dir, wrong mic or scene. `midtake_level()` = the mid-take mic-dead/clipping alarm.
- `jobq` (bin/jobq) + `systemd/` (`install.sh`): file-spool queue drained by a systemd path unit, so a worker survives its session; retries, stale-claim requeue, result file.
- `eagle_selftest` (bin/eagle_selftest): session-start selftest and tool CI (dangling bin links, PATH, KB checkout, gh, mint-token). `--offline` is the CI form.
- `../laptop/eth-selfheal.ps1`: laptop watchdog task (listener, eagle-eye, Eagle Live, OBS) with the take guard and a red line on the Eagle Live bar; installed by `eth-watch-install.sh`.
- NOT in this change (owner Eagle): the Ra-local recording path; #15722 mint-token from Ra.

## Repeated-complaint code checks (knowledge#16394)
- (a) `vsl_rec` start aliases + 1 s ack tone + silent take: `horus_tools.py` (landed in #16398, `test_vsl_rec_intent.py`).
- (b) `bin/vsl_ready`: shoots the laptop, exits 1 with one `FAIL item: why` line per failing item (Chrome windowed, tab URLs, beat 0, OBS windowed and behind, Eagle Live first line vs the pending file, DJI mic level, `cue_driver --dry-run`). Unreadable = FAIL. `judge()` is pure.
- (c) `turn_timer.py`: UserPromptSubmit + PreToolUse hook; blocks the 4th foreground tool call of a turn with no agent spawned. Wire both events in the horus hook settings.
- (d) `bin/script_list`: pending scripts with mtime and words, one `*LOADED*` marker = the file equal to Eagle Live's live script.
- (e) `cue_driver.py` (`--dry-run` / `--manual Cn` only: no speech mode, Tyler 2026-11-22).
- (f) `bin/script_lint SCRIPT [--cues SHEET]`: no contractions, one sentence per line, cue phrases verbatim; run it before `eagle-live-say`/set_script writes.
Tests: `test_vsl_checks_16394.py`.
