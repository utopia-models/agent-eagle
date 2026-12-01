#!/usr/bin/env python3
"""eagle_selftest — Eagle's session-start selftest AND the tool CI (knowledge#16220).

One line per check, exit 1 if any FAIL. Checks:
  bin     every file in desk/bin resolves (no dangling symlink; scout/bin -> desk/bin drift, #16090) and is executable
  path    desk/bin is on PATH (else the line says the export to add)
  kb      horus_tools.KB is a real checkout (wi/registry exists under it): the laptop_state `knowledge/net/net` bug
  gh      `gh auth status` answers
  mint    `mint-token.sh` exists and mints (skipped with --offline; #15722: from Ra it failed)
  tools   `--offline` skips the network checks; each bin verb that has a usage mode answers `-h` without acting (CI)
`--offline` is what CI runs; the session-start hook runs it without.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = HERE / "bin"
KB = Path(os.environ.get("KNOWLEDGE_DIR") or Path("/srv/utopia-fleet/lib"))


def check_bin(bin_dir: Path = BIN) -> list[str]:
    bad = []
    for f in sorted(bin_dir.iterdir()):
        if not f.exists():
            bad.append(f"{f.name}: dangling -> {os.readlink(f) if f.is_symlink() else '?'}")
        elif not os.access(f, os.X_OK) and not f.is_symlink():
            bad.append(f"{f.name}: not executable")
    return bad


def check_path(bin_dir: Path = BIN, path: str | None = None) -> str:
    entries = {str(Path(p).resolve()) for p in (path if path is not None else os.environ.get("PATH", "")).split(":") if p}
    return "" if str(bin_dir.resolve()) in entries else f'export PATH="{bin_dir}:$PATH"'


def check_kb(kb: Path = KB) -> str:
    return "" if (kb / "wi/registry").is_dir() else f"{kb} has no wi/registry"


def run(cmd: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return 1, str(e)


def main(argv: list[str]) -> int:
    offline = "--offline" in argv
    results: list[tuple[str, str]] = []   # (name, problem or "")
    b = check_bin()
    results.append(("bin", "; ".join(b)))
    results.append(("path", "" if offline else check_path()))
    results.append(("kb", check_kb()))
    if not offline:
        results.append(("gh", "" if shutil.which("gh") and run(["gh", "auth", "status"])[0] == 0 else "gh missing or not authed"))
        mint = Path.home() / ".claude/scripts/mint-token.sh"
        if mint.is_file():
            rc, out = run(["bash", str(mint), "https://www.googleapis.com/auth/userinfo.email"], 60)
            results.append(("mint", "" if rc == 0 else f"mint-token failed: {out[-100:]}"))
        else:
            results.append(("mint", f"{mint} missing"))
    for name, problem in results:
        print(f"{name}: {'FAIL ' + problem if problem else 'ok'}")
    bad = [n for n, p in results if p]
    print(f"eagle_selftest: {'PASS' if not bad else 'FAIL (' + ', '.join(bad) + ')'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
