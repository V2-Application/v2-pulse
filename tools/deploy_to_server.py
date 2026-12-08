"""Stage V2Pulse on the DataCenter share. Builds the web app, then copies code (never env.bat,
keys, venv or data). The server-side steps (setup / install / update .bat) run over RDP.

    python scripts/deploy_to_server.py            # code + web build
    python scripts/deploy_to_server.py --pgsql    # also copy the Postgres binaries (first install only)
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pgserver

ROOT = Path(__file__).resolve().parent.parent
DEST = Path(r"\\DataCenter.v2rd.com\Python\v2pulse")
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")


def crlf(folder: Path):
    """cmd.exe misreads labels and goto in LF-only batch files."""
    for f in folder.glob("*.bat"):
        b = f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        f.write_bytes(b)


def main():
    npm = shutil.which("npm") or shutil.which("npm.cmd")
    subprocess.run([npm, "run", "build"], cwd=ROOT / "web", check=True)
    crlf(ROOT / "deploy")
    DEST.mkdir(exist_ok=True)
    for name in ("pulse", "db", "deploy"):
        shutil.copytree(ROOT / name, DEST / name, ignore=SKIP, dirs_exist_ok=True)
    for name in ("requirements.txt",):
        shutil.copy2(ROOT / name, DEST / name)
    if not (DEST / "env.bat").exists():
        shutil.copy2(ROOT / "deploy" / "env.bat.example", DEST / "env.bat.example")
    if "--pgsql" in sys.argv:
        src = Path(pgserver.__file__).parent / "pginstall"
        shutil.copytree(src, DEST / "pgsql", dirs_exist_ok=True)
    print("Staged to", DEST)
    print("Next, over RDP as Administrator in D:\\Mahesh\\Python\\v2pulse: first install -> deploy\\README.md;"
          " later updates -> deploy\\update.bat")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
