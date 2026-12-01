"""prompt_lint: a text carrying one trigger per guard is flagged with its line; a clean text is not."""
import subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).parent


def run(text):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "p.txt"
        p.write_text(text)
        return subprocess.run([sys.executable, str(HERE / "prompt_lint.py"), str(p)], capture_output=True, text=True)


def test_flags_and_clean():
    r = run("Write the note.\nHe is looking for a job.\nThen sign up for a paid account.\n")
    assert r.returncode == 1, r.stdout + r.stderr
    assert ":2  persona/" in r.stdout and ":3  seat/" in r.stdout, r.stdout
    r = run("Build the tab in the existing app.\nShip it.\n")
    assert r.returncode == 0 and "clean" in r.stdout, r.stdout + r.stderr


if __name__ == "__main__":
    test_flags_and_clean(); print("ok")
