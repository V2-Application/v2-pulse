r"""
Daily copy of the department dashboard workbooks into Snowflake.

Originally written by Pratham (ran on his PC under his own login until 04-Dec-2026). Moved here on
15-Dec-2026: logs in as the service user DEPTDASH_SVC (see sf_connect.py), and a file listed in
MASTER.xlsx both on its own and inside a listed folder is loaded once per run, not twice.

MASTER.xlsx (next to this script) lists DEPARTMENT -> DASHBOARD PATH (file-share folders or single files).
For every department, every Excel file under its folder (sub-folders included, but never OLD or PROOF)
is read sheet by sheet and appended to V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW, one row per non-empty Excel row:
SNAPSHOT_DATE (IST today), DEPT, FILE_PATH, FILE_NAME, FILE_MODIFIED, SHEET_NAME, SHEET_ORDER, ROW_NUM, CELLS (array)
Each file version is logged in V2RETAIL.BRONZE.DEPT_DASHBOARD_FILES.

Append-only and safe to re-run: a file version (snapshot date + path + modified time) already loaded is skipped,
so a run later the same day only adds files that were saved again. Nothing is ever deleted.

Run: python sync_dept_dashboards.py            (load today)
     python sync_dept_dashboards.py --dry-run  (list what would be loaded, no Snowflake writes)
"""
import datetime as dt
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import openpyxl  # noqa: E402

from sf_connect import get_connection  # noqa: E402

MASTER = HERE / "MASTER.xlsx"
RAW = "V2RETAIL.BRONZE.DEPT_DASHBOARD_RAW"
FILES = "V2RETAIL.BRONZE.DEPT_DASHBOARD_FILES"
STG = "V2RETAIL.DEPTDASH_LOAD.DEPT_DASHBOARD_STG"  # session temp table; BRONZE hands new tables to DATA_PLATFORM_ADMIN
SKIP_DIRS = {"OLD", "PROOF"}
# Departments whose MASTER.xlsx entries cover far more than Pulse reads: only these files are loaded
# (dept -> (folder the file must be under, file names)). PROJECT PLANNING lists the whole 04-PROJECT PLANNING share
# (~3,800 archive reports, some 250,000 rows each; Pratham's runs never managed to load them). Pulse only reads
# PLANNING DASHBOARD.xlsx (SILVER.VW_DEPTDASH_PLANNING_*), and only the 02-MOTHER DASHBOARD copies were ever loaded,
# not the drafts in people's own folders (17-MY-FOLDER). Added 16-Dec-2026.
ONLY_FILES = {"PROJECT PLANNING": (r"\\file\02-RETAIL SUPPORT\00-DEPARTMENT\04-PROJECT PLANNING\02-MOTHER DASHBOARD",
                                   {"PLANNING DASHBOARD.XLSX"})}
# Departments whose folder keeps its archive in a sub-folder the OLD / PROOF rule does not catch: only the files right in
# the listed folder are loaded, no sub-folder. DC SHED-C VENDOR GRT keeps ~210 old monthly files (60 MB) in "00-OLD FILE";
# Pulse (PULSE.V_DC_VENDOR_GRT) reads only the current month's file. Added 22-Dec-2026.
TOP_ONLY = {"DC SHED-C VENDOR GRT": r"\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\02-REPORTS\01-DAILY\04-VENDOR GRT"}
EXCEL = {".xlsx", ".xlsm", ".xlsb"}
MAX_COLS = 400  # some sheets report 16,000+ used columns; real data never goes past a few dozen
BATCH = 5000         # rows per INSERT into the staging table
FLUSH_ROWS = 25000   # send the collected files to Snowflake once this many rows ...
FLUSH_FILES = 300    # ... or this many files are waiting (one round trip per group, not per file)
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def departments():
    wb = openpyxl.load_workbook(MASTER, read_only=True, data_only=True)
    out = []
    for r in wb.worksheets[0].iter_rows(min_row=2, values_only=True):
        if r and r[0] and r[1]:
            out.append((str(r[0]).strip().upper(), str(r[1]).strip()))
    wb.close()
    return out


def excel_files(folder):
    root = Path(folder)
    if root.is_file():  # MASTER.xlsx may also list single files
        yield root
        return
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).parts[:-1]
        if (p.is_file() and p.suffix.lower() in EXCEL and not p.name.startswith("~$")
                and not any(d.strip().upper() in SKIP_DIRS for d in rel)):
            yield p


def wanted(dept, path):
    """False for a file of a limited department (ONLY_FILES, TOP_ONLY) that Pulse does not read."""
    top = TOP_ONLY.get(dept)
    if top is not None:
        return str(Path(path).parent).rstrip("\\").upper() == top.rstrip("\\").upper()
    rule = ONLY_FILES.get(dept)
    if rule is None:
        return True
    under, names = rule
    p = str(path).upper()
    return p.startswith(under.upper() + "\\") and Path(path).name.strip().upper() in names


def listed_file_skipped(dept, entry):
    """A MASTER.xlsx entry that is itself a file (not a folder) of a limited department, and not wanted."""
    return Path(entry).suffix.lower() in EXCEL | {".xls"} and not wanted(dept, entry)


def cell(v):
    if v is None:
        return None
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return int(v)
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def rows_of(path):
    """Yield (sheet_name, sheet_order, row_num, [cells]) for every row."""
    if path.suffix.lower() == ".xlsb":
        from pyxlsb import open_workbook
        with open_workbook(str(path)) as wb:
            for order, name in enumerate(wb.sheets, 1):
                with wb.get_sheet(name) as ws:
                    for i, r in enumerate(ws.rows(), 1):
                        yield name, order, i, [cell(c.v) for c in r[:MAX_COLS]]
        return
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for order, ws in enumerate(wb.worksheets, 1):
            for i, r in enumerate(ws.iter_rows(values_only=True, max_col=MAX_COLS), 1):
                yield ws.title, order, i, [cell(v) for v in r]
    finally:
        wb.close()


def trimmed(cells):
    while cells and cells[-1] is None:
        cells.pop()
    return cells


ERROR_SQL = ("INSERT INTO %s (SNAPSHOT_DATE, DEPT, FILE_PATH, FILE_NAME, FILE_MODIFIED, FILE_BYTES,"
             " STATUS, ERROR, LOADED_AT) VALUES (%%s,%%s,%%s,%%s,%%s,%%s,'error',%%s,%%s)" % FILES)
OK_SQL = "INSERT INTO %s VALUES (%%s,%%s,%%s,%%s,%%s,%%s,%%s,%%s,'ok',NULL,%%s)" % FILES
STG_SQL = "INSERT INTO " + STG + " VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"
RAW_SQL = ("INSERT INTO %s SELECT SNAPSHOT_DATE, DEPT, FILE_PATH, FILE_NAME, FILE_MODIFIED, "
           "SHEET_NAME, SHEET_ORDER, ROW_NUM, PARSE_JSON(CELLS_JSON), LOADED_AT FROM %s" % (RAW, STG))


def read_file(path, local, today, dept, modified, size, now):
    """Read one file (from its private copy). Returns (rows, ok_log_row, sheet_count)."""
    rows, sheets = [], set()
    for sheet, order, rnum, cells in rows_of(local):
        cells = trimmed(cells)
        if not cells:
            continue
        sheets.add(sheet)
        rows.append((today, dept, str(path), path.name, modified, sheet, order, rnum,
                     json.dumps(cells, ensure_ascii=False, default=str), now))
    ok = (today, dept, str(path), path.name, modified, size, len(sheets), len(rows), now)
    return rows, ok, len(sheets)


class Sender:
    """Collects read files and sends them to Snowflake in groups instead of one round trip per file.

    A group's RAW rows and its 'ok' FILES rows are committed together, so a crash can never leave rows
    in RAW without their FILES entry (which would make the next run load them again). If a group fails,
    its files are retried one by one, so one bad file still only fails itself."""

    def __init__(self, cur):
        self.cur = cur
        self.files = []   # [(rows, ok_log_row)]
        self.errors = []  # error FILES rows
        self.row_count = 0
        self.failed = 0   # files that read fine but failed in Snowflake
        self.failed_rows = 0

    def add(self, rows, ok):
        if not self.cur:
            return
        self.files.append((rows, ok))
        self.row_count += len(rows)
        if self.row_count >= FLUSH_ROWS or len(self.files) >= FLUSH_FILES:
            self.flush()

    def error(self, err_row):
        if self.cur:
            self.errors.append(err_row)

    def _send(self, files):
        cur = self.cur
        cur.execute("TRUNCATE TABLE " + STG)
        rows = [r for f_rows, _ in files for r in f_rows]
        for i in range(0, len(rows), BATCH):
            cur.executemany(STG_SQL, rows[i:i + BATCH])
        cur.execute("BEGIN")
        try:
            if rows:
                cur.execute(RAW_SQL)
            cur.executemany(OK_SQL, [ok for _, ok in files])
            cur.execute("COMMIT")
        except Exception:
            cur.execute("ROLLBACK")
            raise

    def flush(self):
        if not self.cur:
            return
        files, self.files, self.row_count = self.files, [], 0
        if files:
            try:
                self._send(files)
            except Exception as group_err:
                print("group of %d file(s) failed (%s); retrying one by one" % (len(files), group_err))
                for one in files:
                    try:
                        self._send([one])
                    except Exception as e:
                        ok = one[1]
                        self.failed += 1
                        self.failed_rows += len(one[0])
                        print("%-16s %-60s ERROR %s" % (ok[1], ok[3][:60], e))
                        self.errors.append(ok[:6] + (str(e)[:1000], ok[8]))
        if self.errors:
            errors, self.errors = self.errors, []
            self.cur.executemany(ERROR_SQL, errors)


def main(dry_run):
    today = dt.datetime.now(IST).date()
    now = dt.datetime.now(IST).replace(tzinfo=None, microsecond=0)
    conn = None if dry_run else get_connection()
    cur = conn.cursor() if conn else None
    done = set()
    if cur:
        try:
            cur.execute("USE WAREHOUSE WH_SAP_LOAD")  # keep loads off COMPUTE_WH (V2Pulse); fall back if not allowed
        except Exception:
            pass
        cur.execute("SELECT FILE_PATH, TO_VARCHAR(FILE_MODIFIED, 'YYYY-MM-DD HH24:MI:SS') FROM %s "
                    "WHERE SNAPSHOT_DATE = %%s AND STATUS = 'ok'" % FILES, (today,))
        done = {(a, b) for a, b in cur.fetchall()}
        cur.execute("CREATE TEMPORARY TABLE IF NOT EXISTS " + STG + " ("
                    "SNAPSHOT_DATE DATE, DEPT VARCHAR, FILE_PATH VARCHAR, FILE_NAME VARCHAR, FILE_MODIFIED TIMESTAMP_NTZ,"
                    " SHEET_NAME VARCHAR, SHEET_ORDER NUMBER, ROW_NUM NUMBER, CELLS_JSON VARCHAR, LOADED_AT TIMESTAMP_NTZ)")

    tmp = Path(tempfile.mkdtemp(prefix="deptdash_"))
    totals = {"files": 0, "skipped": 0, "errors": 0, "rows": 0}
    sender = Sender(cur)
    try:
        for dept, folder in departments():
            if listed_file_skipped(dept, folder):  # checked before the share, so no "not reachable" noise
                continue
            if not Path(folder).exists():
                print("%-16s folder not reachable: %s" % (dept, folder))
                totals["errors"] += 1
                sender.error((today, dept, folder, None, None, None, "folder not reachable", now))
                continue
            try:
                load_entry(dept, folder, tmp, today, now, done, totals, sender)
            except OSError as e:  # share dropped while listing this entry's folder: log it, go on with the next entry
                totals["errors"] += 1
                print("%-16s %-60s ERROR %s" % (dept, folder[-60:], e))
                sender.error((today, dept, folder, None, None, None, ("share error while listing: %s" % e)[:1000], now))
        sender.flush()  # the last, partly filled group
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if conn:
            conn.close()
    return finish(dry_run, today, totals, sender)


def load_entry(dept, folder, tmp, today, now, done, totals, sender):
    """Read every wanted Excel file of one MASTER.xlsx entry (a folder or a single file) and hand it to the sender.
    A share error on one file is logged for that file only; one while listing the folder ends this entry (caller)."""
    for path in excel_files(folder):
        if not wanted(dept, path):
            continue
        try:
            st = path.stat()
        except OSError as e:
            totals["errors"] += 1
            print("%-16s %-60s ERROR %s" % (dept, path.name[:60], e))
            sender.error((today, dept, str(path), path.name, None, None, str(e)[:1000], now))
            continue
        modified = dt.datetime.fromtimestamp(st.st_mtime).replace(microsecond=0)
        key = (str(path), modified.strftime("%Y-%m-%d %H:%M:%S"))
        if key in done:
            totals["skipped"] += 1
            continue
        done.add(key)  # a file listed twice in MASTER.xlsx is loaded once per run
        local = tmp / ("f%d%s" % (totals["files"] + totals["errors"], path.suffix.lower()))
        try:
            shutil.copy2(path, local)  # read a private copy; never touch the shared file
            rows, ok, sheets = read_file(path, local, today, dept, modified, st.st_size, now)
        except Exception as e:  # one bad file must not stop the others
            totals["errors"] += 1
            print("%-16s %-60s ERROR %s" % (dept, path.name[:60], e))
            sender.error((today, dept, str(path), path.name, modified, st.st_size, str(e)[:1000], now))
            continue
        finally:
            local.unlink(missing_ok=True)
        totals["files"] += 1
        totals["rows"] += len(rows)
        print("%-16s %-60s %3d sheets %6d rows" % (dept, path.name[:60], sheets, len(rows)), flush=True)
        sender.add(rows, ok)


def finish(dry_run, today, totals, sender):
    totals["files"] -= sender.failed
    totals["errors"] += sender.failed
    totals["rows"] -= sender.failed_rows
    print("%s %s: %d file(s) %s, %d row(s), %d already loaded today, %d error(s)"
          % ("DRY RUN" if dry_run else "DONE", today, totals["files"],
             "would load" if dry_run else "loaded", totals["rows"], totals["skipped"], totals["errors"]))
    return 1 if totals["errors"] else 0


if __name__ == "__main__":
    sys.exit(main("--dry-run" in sys.argv))
