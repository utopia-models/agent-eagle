> Eagle work is tracked under fleet#2097; context home: `docs/features/eagle-upgrades/README.md`.

# eagle-direct: Eagle's live snapshot + change log (knowledge#17904)

Tyler talks to Eagle directly. `snapshot.py --hook` is a UserPromptSubmit hook (same shape as the voice-v3 `packet.py --hook`): every
turn it reads LIVE the Eagle Eye queue, what Eagle Live has loaded (`GET :18787/state`), OBS (recording/idle + scene), the VSL contract
version + sha, and the last 20 lines of `_shots/stream-vsl/DOMAINS.md`. A source it cannot read prints `unreadable: <why>`; it never guesses.
`changes.py log` appends one line per Eagle change to knowledge `net/work/vsl/eagle-changes.jsonl` (ts, what, before, after, tyler_words) for the
Architect's one confirm card per batch.

Hook config for Eagle's `settings.json` (run on Ra as user eagle, where Eagle Live, OBS and DOMAINS.md are local):
`{"hooks":{"UserPromptSubmit":[{"hooks":[{"type":"command","command":"python3 /srv/utopia-fleet/eagle/direct/snapshot.py --hook"}]}]}}`
Env: `EAGLE_LIVE_URL`, `OBS_HOSTPORT`, `OBS_WEBSOCKET_PASSWORD`, `DOMAINS_MD`, `VSL_JOBS_DIR`.
Tests: `cd eagle/direct && python3 -m unittest test_snapshot` (fails on a snapshot or section older than 120 s).
Probe the install: `ssh pharaoh@ra sudo -iu eagle python3 /srv/utopia-fleet/eagle/direct/snapshot.py` must show no `unreadable` line.
Install on Ra (as eagle, idempotent): `bash /srv/utopia-fleet/eagle/direct/install-hook.sh` (knowledge#17902) — adds the hook from the fleet checkout, then prints a live snapshot.
Authority (Architect order, fleetmail 18992): Eagle changes scripts, intros, prompter and takes the moment Tyler says, with NO Architect relay, and logs each via `changes.py log`.
Self-change (T-002262): `selfchange.py snapshot --paths ...` (rollback point) -> edit -> `selfchange.py land --what ... --words "<Tyler>" --snapshot ID --test "<cmd>"` runs guard (only eagle/ oneshot/ kit/; snapshot hook, install-hook, selfchange, tests, settings.json refused), tests, branch, PR, merge, and `changes.py log`. `rollback --snapshot ID` restores. Tests: `python3 -m unittest test_selfchange`.
