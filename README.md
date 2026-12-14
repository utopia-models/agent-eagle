<p><picture><source media="(prefers-color-scheme: dark)" srcset=".github/agent-eagle-lockup-dark.svg"><img src=".github/agent-eagle-lockup-light.svg" alt="Agent Eagle" height="40"></picture></p>

# Agent Eagle

The tools of Agent Eagle: the persona agent that runs the recording desk. It is a Claude session plus voice that arms a take, watches the picture and the microphone, reads the script off the teleprompter and refuses to start a take that would come out black, silent or off-script.

Published to be read and adapted. It is not a package: paths, hosts and users are placeholders.

| dir | what |
|---|---|
| `desk/` | the agent's named tools: `horus_tools.py` (laptop and desk plumbing), the VSL take loop (`vsl_take`, `vsl_preflight`, `vsl_qa`, `vsl_ready`), the cue driver, lint for scripts, cue sheets and agent prompts, the file-spool job queue (`jobq`, with its systemd path unit) and `eagle_selftest` (session-start self test) |
| `direct/` | the per-turn live snapshot hook and change log the agent reads at the start of each turn |
| `kit/` | the agent's lookup into the resource kit |

Read `desk/VSL-RUNBOOK.md` for how a take is run, then `desk/README.md`.

## Not here

Conversation transcripts, replay cases built from them, contact records and device addresses are private and were removed. Nothing in this repository holds a secret.

Pairs with [One-Shot](https://github.com/utopia-models/one-shot) (what turns the take into outreach), [Vizier](https://github.com/utopia-models/vizier) and [Eagle Eye](https://github.com/utopia-models/eagle-eye). Architecture: https://oss.utopiamodels.ai/architecture.html

License: Apache-2.0.
