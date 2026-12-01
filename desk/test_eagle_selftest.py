"""knowledge#16220: the selftest catches a dangling bin symlink, a bad PATH and a bad KB; the real tree is clean."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import eagle_selftest as st


def test_real_bin_has_no_dangling_links():
    assert st.check_bin() == []


def test_dangling_symlink_is_caught(tmp_path):
    (tmp_path / "ok").write_text("#!/bin/sh\n"); os.chmod(tmp_path / "ok", 0o755)
    os.symlink("../gone.py", tmp_path / "scout")
    assert any("scout: dangling" in b for b in st.check_bin(tmp_path))


def test_path_check(tmp_path):
    assert st.check_path(tmp_path, f"/usr/bin:{tmp_path}") == ""
    assert "export PATH" in st.check_path(tmp_path, "/usr/bin")


def test_kb_must_hold_the_tools(tmp_path):
    assert st.check_kb(tmp_path) != ""
    assert st.check_kb(st.KB) == ""


def test_offline_main_passes_on_the_real_tree():
    assert st.main(["--offline"]) == 0
