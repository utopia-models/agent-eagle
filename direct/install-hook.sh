#!/usr/bin/env bash
# install-hook.sh: wire snapshot.py --hook into Eagle's UserPromptSubmit (knowledge#17902). Run AS user eagle on Ra. Idempotent.
# The hook runs the fleet checkout, which gitops keeps at main.
set -euo pipefail
st="$HOME/.claude/settings.json"
snap=/srv/utopia-fleet/eagle/direct/snapshot.py
cmd="python3 $snap --hook"
python3 - "$st" "$cmd" <<'PY'
import json, sys
p, cmd = sys.argv[1:]
d = json.load(open(p)); h = d.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
if not any(x.get("command") == cmd for e in h for x in e.get("hooks", [])):
    h.append({"hooks": [{"type": "command", "command": cmd}]})
    json.dump(d, open(p, "w"), indent=2)
print("hook:", cmd)
PY
python3 "$snap" --hook </dev/null | head -12
