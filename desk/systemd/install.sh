#!/usr/bin/env bash
# Install the Eagle job-queue path unit for the CURRENT user and read it back (knowledge#16220).
set -euo pipefail
D="$(dirname "$(readlink -f "$0")")"; U="$HOME/.config/systemd/user"; mkdir -p "$U"
ln -sfn "$D/eagle-jobq.path" "$D/eagle-jobq.service" "$U/"
systemctl --user daemon-reload && systemctl --user enable --now eagle-jobq.path
systemctl --user is-active eagle-jobq.path
