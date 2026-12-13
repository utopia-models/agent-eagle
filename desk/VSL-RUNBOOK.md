# VSL runbook (Eagle / horus) - read, then follow without asking

Setup: `export PATH=/srv/utopia-fleet/eagle/desk/bin:$PATH`. The picture is the laptop
Chrome window (profile operator@example.com), not Moonlight (`bin/vsl` = vsl_laptop.py wrapper). Probe, never recall:
`vsl_rec status`, `vsl check`, `laptop_state`, `mic_gain`.

## A. "VSL for <client>" (set up the take; start nothing)
1. `~/.local/state/eagle-live-display/load-package.sh <slug>` (needs pending/<slug>-{tyler,horus}-script.md; it backs up the
   live prompter, pushes both scripts, turns prompter follow off). Missing files: say so in one line, stop.
2. Laptop Chrome window stays WINDOWED (never F11, never fullscreen; tabs and URL bar visible, Tyler 11-18) with TWO
   tabs (no OCC tab: the OCC is on the projector): 1 the diagram `https://architecture.utopiamodels.ai/command-center#beat=0`,
   2 the demo `https://client-demo.utopiamodels.ai` (click the tab's address bar, `laptop_do type` the URL, Enter). Tab 1
   active at the start. Cue map during the take: `ctrl+1` diagram, `ctrl+2` demo. OBS windowed, not fullscreen (if F11
   hit it: click inside OBS, `laptop_do key F11`, read `laptop_do shot`).
3. OBS scene `VSL`: demo window plus the camera picture-in-picture. `vsl check` runs in a background Agent
   (`run_in_background: true`); every BROKEN is fixed, a WAITING camera (luma 0) is just the lens cover.
4. Eagle Live bar showing: `laptop_state` (Eagle Live at its bottom-left slot, else `laptop_do eagle-live-slot`).
5. `mic_gain 15` (read back). Release the device lease after driving the laptop.
6. Say one line: "READY, <client>." Never `vsl_rec start`, never `vsl-live`.

## B. "Horus, start recording" (the voice gateway starts it, never me)
- The gateway (voice-v3 ears.py) runs `vsl rec`: countdown, OBS StartRecord, mute, then the OBS window is restored to a
  window and MINIMIZED, never fullscreen (Tyler 11-18 9:15 PM, knowledge#15113; supersedes #15181 maximize). I do nothing for the `[... vsl RECORDING ...]` line: no start,
  no stop, no spoken reply. A line like "let's do a VSL" is not a start. Only a start COMMAND addressed to Eagle/Horus starts a take:
  any of start/begin/go/record/recording/capture/roll/rolling, ASR variants included ("Agent Eagle, start capture",
  "star catcher", "began capture"), and nothing else in the line. A line ABOUT recording ("are we recording?", "I want to do
  a VSL", "we are not going to record") never starts one (`start_intent` in horus_tools.py, tests
  `test_vsl_rec_intent.py` replay the 2026-11-18 lines). The ack is a 1 s tone on the laptop, never speech
  (manual fallback only if he says it to me: `vsl_rec start NAME --said "<his words>"`; `vsl_rec stop --said "<his words>"` checks stop intent).
- Nothing listens to him: no speech-follow, no cue driver, no cue watcher (Tyler 2026-11-22: "I will talk and I will press Down"). Mouth off,
  silent for the whole take. `cue_driver.py --manual Cn` runs one laptop cue by hand; never open a window over the capture.

## C. "Stop recording"
1. `vsl_rec stop` (or `vsl_take stop`: stop, QA, archive to Ra + Drive, label kept on PASS, one Eagle Live line).
2. `vsl_qa latest` (length, 1080p, audio, black frames; exit 1 = FAIL). Copy to `~/vsl-takes/`. On Nova make the MP4
   world-readable: `ssh nova chmod a+r <path>`. The client file must be under 25 MB (`vsl export <take.mp4>`).
3. Transcript screen (rules from the upwork lane, fleetmail 11208), FAIL on any: spoken email, phone, link or domain;
   another client's name; Tyler's employer; a rate or hours; "LinkedIn", "Telegram",
   "message me", "call me", "off Upwork"; a claim of a demo part that was not running.
4. `lane_ping upwork 'take <name>: <path>, <size> MB (limit 25), transcript <PASS|FAIL: why>'` (single quotes).
5. QA or transcript FAIL: tell Tyler ONE line why and offer a retake; do not send the file.
6. Then `load-package.sh <next-slug>` (next is resul) and say one line.

## D. Voice rules
- One short sentence, under 25 words, his words; silent when nothing is asked. Times in MT. Call him Pharaoh.
- Never speak while he is talking: `speak_gate` before any unprompted speak. "Agent Eagle" is his ping to me.
- Anything over 3 seconds goes to ONE background Agent; say one line naming it. No searching in the foreground.
- "Drive my laptop" means act at once through `laptop_do`, no readback, no question.
- Never print a secret; never `vsl-live`; a dead listener is mine: `laptop_fix`.
