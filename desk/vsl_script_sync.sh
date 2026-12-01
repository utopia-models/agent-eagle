#!/usr/bin/env bash
# vsl_script_sync.sh [PACKAGE_DIR_IN_REPO] — make the repo copy follow the live Vizier scripts, through a PR.
#   Copies ~/.local/state/vizier-display/{tyler-script,horus-script}.md (read only) into PACKAGE_DIR (default
#   net/work/vsl/ai-automation) in a private sparse worktree under ~/wt, commits, pushes a branch and opens a PR.
#   Prints the PR number. Nothing under vizier-display is changed; nothing is merged here.
set -euo pipefail
PKG="${1:-net/work/vsl/ai-automation}"
SRC="${VIZIER_STATE:-$HOME/.local/state/vizier-display}"
REPO="${KNOWLEDGE_DIR:-/srv/utopia-fleet/lib}"
for f in tyler-script.md horus-script.md; do [ -s "$SRC/$f" ] || { echo "vsl_script_sync: $SRC/$f missing or empty" >&2; exit 1; }; done
WT="$HOME/wt/vsl-sync-$(date +%s)"; BR="horus/vsl-script-sync-$(date +%Y%m%d-%H%M%S)"
git -C "$REPO" fetch -q origin main
git -C "$REPO" worktree add -q --no-checkout -b "$BR" "$WT" origin/main
trap 'git -C "$REPO" worktree remove --force "$WT" 2>/dev/null || true' EXIT
cd "$WT"
git sparse-checkout init --cone && git sparse-checkout set "$PKG" && git checkout -q
git config user.name horus; git config user.email operator@example.com
mkdir -p "$PKG"; cp "$SRC/tyler-script.md" "$SRC/horus-script.md" "$PKG/"
git add "$PKG/tyler-script.md" "$PKG/horus-script.md"
git diff --cached --quiet && { echo "vsl_script_sync: repo copy already matches"; git -C "$REPO" branch -q -D "$BR" 2>/dev/null || true; exit 0; }
git commit -qm "vsl: repo scripts follow the live Vizier scripts ($PKG)"
git push -q -u origin "$BR"
gh pr create --head "$BR" --base main --title "vsl: repo scripts follow the live Vizier scripts" \
  --body "Copied from ~/.local/state/vizier-display (the files Vizier reads: VIZIER_SPEAKER_SCRIPT, VIZIER_HORUS_CUES) so the pull timer stops reverting them." 2>/dev/null | grep -o '[0-9]*$' \
  || gh api repos/utopia-models/knowledge/pulls -f head="$BR" -f base=main -f title="vsl: repo scripts follow the live Vizier scripts" -f body="Copied from the live vizier-display scripts." --jq .number
