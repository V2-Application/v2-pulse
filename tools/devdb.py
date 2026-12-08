"""Local development Postgres (embedded binaries from the pgserver wheel).

    python scripts/devdb.py start    # init if needed, start on 127.0.0.1:55432, create roles + db, migrate
    python scripts/devdb.py stop
    python scripts/devdb.py reset    # stop, wipe, start again
"""
import pathlib
import shutil
import subprocess
import sys

import os

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / ".dev" / "pgdata"
LOG = ROOT / ".dev" / "postgres.log"
try:
    import pgserver
    BIN = pathlib.Path(pgserver.__file__).parent / "pginstall" / "bin"
except ImportError:   # 08-Dec-2026: pgserver has no Python 3.14 wheel - use an installed PostgreSQL (its own cluster in .dev/)
    BIN = pathlib.Path(os.environ.get("PULSE_DEV_PG_BIN", r"C:\Program Files\PostgreSQL\17\bin"))
PORT = int(os.environ.get("PULSE_DEV_PG_PORT", "55432"))   # 08-Dec-2026: another local Postgres may hold 55432


def run(*args, check=True, **kw):
    return subprocess.run([str(BIN / args[0]), *args[1:]], check=check, capture_output=True, text=True, **kw)


def psql(sql, db="postgres"):
    r = run("psql.exe", "-h", "127.0.0.1", "-p", str(PORT), "-U", "postgres", "-d", db, "-v", "ON_ERROR_STOP=1", "-qAtc", sql, check=False)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


def start():
    DATA.parent.mkdir(exist_ok=True)
    if not (DATA / "PG_VERSION").exists():
        run("initdb.exe", "-D", str(DATA), "-U", "postgres", "-A", "trust", "-E", "UTF8", "--locale=C")
    st = run("pg_ctl.exe", "-D", str(DATA), "status", check=False)
    if st.returncode != 0:
        # pg_ctl hands its stdout pipe to the postgres child on Windows, so capturing output
        # would wait forever for EOF; send it to DEVNULL instead.
        subprocess.run([str(BIN / "pg_ctl.exe"), "-D", str(DATA), "-o", f"-h 127.0.0.1 -p {PORT}", "-l", str(LOG),
                        "-w", "-t", "120", "start"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       stdin=subprocess.DEVNULL)
    if not psql("select 1 from pg_roles where rolname='pulse_owner'"):
        psql("create role pulse_owner login password 'pulse_owner'")
        psql("create role pulse_app login password 'pulse_app' nobypassrls")
    if not psql("select 1 from pg_database where datname='pulse'"):
        psql("create database pulse owner pulse_owner")
        psql("revoke all on schema public from public; grant connect on database pulse to pulse_app", db="pulse")
    sys.path.insert(0, str(ROOT))
    from pulse.migrate import migrate
    migrate()
    print(f"dev postgres ready on 127.0.0.1:{PORT}")


def stop():
    if (DATA / "PG_VERSION").exists():
        run("pg_ctl.exe", "-D", str(DATA), "stop", "-m", "fast", check=False)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "start"
    if cmd == "stop":
        stop()
    elif cmd == "reset":
        stop()
        shutil.rmtree(DATA, ignore_errors=True)
        start()
    else:
        start()
