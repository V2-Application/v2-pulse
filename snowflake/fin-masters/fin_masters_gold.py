r"""Load finance's masters from \\file\04-DEPARTMENT\01-FINANCE\08. MASTERS into Snowflake (Finance, Dhyanu, 24-Dec-2026).

For every master in fin_masters_spec.MASTERS:
  read the Excel file (copied to a temp folder first), keep the spec's columns, mask the sensitive ones,
  load GOLD.FIN_MST_<KEY> through a staging table + swap, and (re)create PULSE.V_FIN_MST_<KEY> for V2Pulse.
A file that has not changed since its last good load is skipped. A file with no rows, or with fewer than half the rows
now loaded, is NOT loaded (the table keeps its rows; GOLD.FIN_MST_LOAD_LOG says why) unless --force.

Run:  python fin_masters_gold.py                 all masters
      python fin_masters_gold.py --only GL,BANK  some
      python fin_masters_gold.py --force         load even when unchanged / much smaller
      python fin_masters_gold.py --dry-run       read and report only, no Snowflake
Logs in as DHYANU_SVC / PROGRAMMER_DEV_ROLE through sf_admin.py (key file, no password in this script).
"""
import argparse
import datetime as dt
import fnmatch
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SF_ADMIN_DIR = os.environ.get("SF_ADMIN_DIR",
                              r"C:\Users\Administrator\Desktop\New folder\POS_SYNC_POSTING\VM_RUNNING_CODE\MIS_GAP_REPORTS\deploy")
sys.path.insert(0, SF_ADMIN_DIR)

import openpyxl  # noqa: E402
from openpyxl.utils import column_index_from_string  # noqa: E402
from openpyxl.worksheet import filters as _xl_filters  # noqa: E402


def _keep_filter_value(self, instance, value):
    # Finance sheets carry saved column filters openpyxl refuses (e.g. ELECTRICITY_MASTER: a value with no wildcard),
    # which aborts the read at the end of the sheet. We only read cell values, so keep the filter value as it is.
    instance.__dict__[self.name] = value


_xl_filters.CustomFilterValueDescriptor.__set__ = _keep_filter_value
from pyxlsb import convert_date, open_workbook  # noqa: E402

from fin_masters_spec import MASTERS, ROOT, columns  # noqa: E402

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
LOG = "V2RETAIL.GOLD.FIN_MST_LOAD_LOG"


# ------------------------------------------------------------------ file + sheet reading
def resolve(m):
    folder, name = m["src"]
    d = os.path.join(ROOT, folder)
    if name.startswith("newest:"):
        pat = name[len("newest:"):]
        cand = [f for f in os.listdir(d) if fnmatch.fnmatch(f.lower(), pat.lower()) and not f.startswith("~$")
                and os.path.isfile(os.path.join(d, f))]
        if not cand:
            raise FileNotFoundError("no file %s in %s" % (pat, d))
        name = max(cand, key=lambda f: os.path.getmtime(os.path.join(d, f)))
    return os.path.join(d, name)


def sheet_rows(path, sheet):
    """Rows of one sheet as lists (index 0 = column A). sheet may be a name or 0 (first sheet)."""
    if path.lower().endswith(".xlsb"):
        with open_workbook(path) as wb:
            name = wb.sheets[sheet] if isinstance(sheet, int) else sheet
            with wb.get_sheet(name) as sh:
                for r in sh.rows():
                    yield [c.v for c in r]
    else:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.worksheets[sheet] if isinstance(sheet, int) else wb[sheet]
        for r in ws.iter_rows(values_only=True):
            yield list(r)
        wb.close()


# ------------------------------------------------------------------ value cleaning + masking
def _num_text(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def clean_text(v):
    if v is None:
        return None
    if isinstance(v, (dt.datetime, dt.date)):
        return v.strftime("%Y-%m-%d")
    s = re.sub(r"\s+", " ", _num_text(v)).strip()
    return s or None


def to_num(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        return None


def to_date(v, xlsb):
    if v is None:
        return None
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:
        try:
            return convert_date(v).date() if xlsb else (dt.date(1899, 12, 30) + dt.timedelta(days=int(v)))
        except Exception:
            return None
    s = str(v).strip()
    for f in ("%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%d-%b-%Y", "%d-%b-%y"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def mask_last4(v, keep=4):
    s = clean_text(v)
    if not s:
        return None
    d = re.sub(r"\D", "", s)
    if len(d) <= keep:
        return "X" * len(d)
    return "X" * (len(d) - keep) + d[-keep:]


def mask_email(v):
    s = clean_text(v)
    if not s or "@" not in s:
        return None if not s or s in ("-", "NA", "N/A") else "XXXX"
    user, dom = s.split("@", 1)
    return (user[:1] or "X") + "***@" + dom


def mask_pan(v):
    s = clean_text(v)
    if not s:
        return None
    s = s.upper()
    if re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", s):
        return s[:5] + "XXXX" + s[-1]
    return "X" * len(s) if len(s) > 2 else s


def convert(v, typ, xlsb):
    if typ == "num":
        return to_num(v)
    if typ == "date":
        return to_date(v, xlsb)
    if typ == "acct":
        return mask_last4(v)
    if typ == "phone":
        return mask_last4(v)
    if typ == "email":
        return mask_email(v)
    if typ == "pan":
        return mask_pan(v)
    return clean_text(v)   # text, code


# ------------------------------------------------------------------ master -> rows
def grid_part(path, sheet, hdr, cols, first=None, const=None, sheet_col=None):
    xlsb = path.lower().endswith(".xlsb")
    idx = {column_index_from_string(k) - 1: v for k, v in cols.items()}
    start = first or hdr + 1
    out = []
    for n, r in enumerate(sheet_rows(path, sheet), 1):
        if n < start:
            continue
        rec = {}
        for i, (col, typ, _l) in idx.items():
            rec[col] = convert(r[i] if i < len(r) else None, typ, xlsb)
        if const:
            rec.update(const)
        if sheet_col:
            rec[sheet_col] = sheet if isinstance(sheet, str) else None
        out.append(rec)
    return out


def compliance_rows(path):
    """Finance's COMPLIANCE TRACKER: GST sheets (month x state grid) and TDS sheets -> one row per return."""
    today = dt.date.today()
    xlsb = path.lower().endswith(".xlsb")
    with open_workbook(path) as wb:
        names = list(wb.sheets)
    out = []

    def filing(due, act, act_txt):
        if act:
            return "FILED ON TIME" if (due is None or act <= due) else "FILED LATE"
        if act_txt and act_txt.upper() in ("NA", "N/A"):
            return "NA"
        if due and due < today:
            return "PENDING (OVERDUE)"
        return "NOT DUE"

    for s in names:
        u = s.upper().replace(" ", "")
        entity = "V2S" if u.startswith("V2S") else "V2R"
        rows = list(sheet_rows(path, s))
        if "GST" in u:
            h = next((i for i, r in enumerate(rows) if r and str(r[0] or "").strip().upper() == "MONTH"), None)
            if h is None:
                continue
            states = [(j, str(v).strip()) for j, v in enumerate(rows[h]) if j >= 3 and v not in (None, "")]
            month = None
            for r in rows[h + 2:]:
                if not r or len(r) < 2:
                    continue
                if r[0] not in (None, ""):
                    month = to_date(r[0], xlsb)
                ret = clean_text(r[1])
                if not ret:
                    continue
                for j, st in states:
                    due_raw = r[j] if j < len(r) else None
                    act_raw = r[j + 1] if j + 1 < len(r) else None
                    if due_raw in (None, "") and act_raw in (None, ""):
                        continue
                    due, act = to_date(due_raw, xlsb), to_date(act_raw, xlsb)
                    act_txt = None if act else clean_text(act_raw)
                    out.append({"ENTITY": entity, "TAX": "GST", "MONTH": month, "RETURN_NAME": ret, "STATE": st.upper(),
                                "DUE_DATE": due, "ACTUAL_DATE": act, "ACTUAL_TEXT": act_txt, "ACK_NO": None, "AMOUNT": None,
                                "FILING": filing(due, act, act_txt)})
        elif "TDS" in u:
            h = next((i for i, r in enumerate(rows) if r and str(r[0] or "").strip().upper() == "FY"), None)
            if h is None:
                continue
            hd = [str(v or "").strip() for v in rows[h]]
            groups = [j for j, v in enumerate(hd) if v.lower().startswith("return ack")]
            for r in rows[h + 1:]:
                if not r or len(r) < 5 or r[1] in (None, ""):
                    continue
                month = to_date(r[1], xlsb)
                if month is None:
                    continue
                due, act = to_date(r[3], xlsb), to_date(r[4], xlsb)
                act_txt = None if act else clean_text(r[4])
                out.append({"ENTITY": entity, "TAX": "TDS", "MONTH": month, "RETURN_NAME": "TDS PAYMENT", "STATE": None,
                            "DUE_DATE": due, "ACTUAL_DATE": act, "ACTUAL_TEXT": act_txt, "ACK_NO": None,
                            "AMOUNT": to_num(r[5]), "FILING": filing(due, act, act_txt)})
                rdue = to_date(r[6], xlsb) if len(r) > 6 else None
                for g in groups:
                    a_raw = r[g - 1] if g - 1 < len(r) else None
                    ack = r[g] if g < len(r) else None
                    act = to_date(a_raw, xlsb)
                    act_txt = None if act else clean_text(a_raw)
                    form = hd[g].split()[-1]
                    out.append({"ENTITY": entity, "TAX": "TDS", "MONTH": month, "RETURN_NAME": "TDS RETURN " + form,
                                "STATE": None, "DUE_DATE": rdue, "ACTUAL_DATE": act, "ACTUAL_TEXT": act_txt,
                                "ACK_NO": clean_text(ack) if clean_text(ack) not in ("NA", "N/A") else None, "AMOUNT": None,
                                "FILING": filing(rdue, act, act_txt)})
    return out


def read_master(m, path):
    if m.get("custom") == "compliance":
        rows = compliance_rows(path)
    elif "parts" in m:
        rows = []
        for p in m["parts"]:
            rows += grid_part(path, p["sheet"], p["hdr"], p["cols"], p.get("first"), p.get("const"))
    else:
        sc = m["sheet_col"][0] if m.get("sheet_col") else None
        rows = []
        for s in m["sheets"]:
            rows += grid_part(path, s, m["hdr"], m["cols"], m.get("first"), None, sc)
    k = m["key_col"]
    return [r for r in rows if r.get(k) not in (None, "")]


# ------------------------------------------------------------------ Snowflake
SQLTYPE = {"num": "NUMBER(38,4)", "date": "DATE"}


def ddl(m, table):
    cols = ", ".join("%s %s" % (c, SQLTYPE.get(t, "VARCHAR")) for c, t, _ in columns(m))
    return ("create or replace table %s (%s, SOURCE_FILE VARCHAR, FILE_MODIFIED VARCHAR, LAST_REFRESHED VARCHAR)"
            % (table, cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    want = {x.strip().upper() for x in a.only.split(",")} if a.only else None
    todo = [m for m in MASTERS if not want or m["key"] in want]

    cur = conn = None
    if not a.dry_run:
        import pandas as pd  # noqa: F401
        from snowflake.connector.pandas_tools import write_pandas  # noqa: F401
        from sf_admin import connect
        conn = connect("DHYANU_SVC", "PROGRAMMER_DEV_ROLE")
        cur = conn.cursor()
        cur.execute("use secondary roles none")
        cur.execute("use warehouse COMPUTE_WH")
        cur.execute("create table if not exists %s (MASTER VARCHAR, FILE_PATH VARCHAR, FILE_MODIFIED VARCHAR, ROWS_READ NUMBER, "
                    "ROWS_BEFORE NUMBER, STATUS VARCHAR, NOTE VARCHAR, LOADED_AT TIMESTAMP_NTZ)" % LOG)

    tmp = tempfile.mkdtemp(prefix="finmst_")
    failed = 0
    try:
        for m in todo:
            key = m["key"]
            table, stg, view = ("V2RETAIL.GOLD.FIN_MST_%s" % key, "FIN_MST_%s__STG" % key, "V2RETAIL.PULSE.V_FIN_MST_%s" % key)
            try:
                src = resolve(m)
                mod = dt.datetime.fromtimestamp(os.path.getmtime(src)).strftime("%Y-%m-%d %H:%M:%S")
                if cur is not None and not a.force:
                    cur.execute("select FILE_PATH, FILE_MODIFIED from %s where MASTER = %%s and STATUS = 'LOADED' "
                                "order by LOADED_AT desc limit 1" % LOG, (key,))
                    last = cur.fetchone()
                    if last and last[0] == src and last[1] == mod:
                        print("%-15s unchanged since %s, skipped" % (key, mod))
                        continue
                local = os.path.join(tmp, key + os.path.splitext(src)[1])
                shutil.copy2(src, local)
                rows = read_master(m, local)
                print("%-15s %6d rows  %s (%s)" % (key, len(rows), src, mod))
                if a.dry_run:
                    if rows:
                        print("                first:", {k: v for k, v in list(rows[0].items())[:8]})
                    continue
                before = None
                cur.execute("select count(*) from V2RETAIL.INFORMATION_SCHEMA.TABLES where TABLE_SCHEMA = 'GOLD' and TABLE_NAME = %s",
                            ("FIN_MST_" + key,))
                if cur.fetchone()[0]:
                    cur.execute("select count(*) from " + table)
                    before = cur.fetchone()[0]
                status, note = "LOADED", None
                if not rows:
                    status, note = "EMPTY_KEPT", "file has no data rows; table left as it was"
                elif before and len(rows) < before / 2 and not a.force:
                    status, note = "SHRANK_KEPT", "file has %d rows, table has %d; not loaded (use --force)" % (len(rows), before)
                if status == "LOADED":
                    import pandas as pd
                    from snowflake.connector.pandas_tools import write_pandas
                    cols = [x[0] for x in columns(m)]
                    df = pd.DataFrame([[r.get(c) for c in cols] for r in rows], columns=cols)
                    for cname, typ, _ in columns(m):
                        if typ == "num":
                            df[cname] = pd.to_numeric(df[cname], errors="coerce")
                    df["SOURCE_FILE"] = src
                    df["FILE_MODIFIED"] = mod
                    df["LAST_REFRESHED"] = dt.datetime.now(IST).strftime("%d-%b-%Y %H:%M IST")
                    cur.execute(ddl(m, "V2RETAIL.GOLD." + stg))
                    ok, _c, n, _o = write_pandas(conn, df, stg, database="V2RETAIL", schema="GOLD",
                                                 auto_create_table=False, quote_identifiers=False)
                    if not ok or n != len(df):
                        raise RuntimeError("write_pandas wrote %s of %d rows" % (n, len(df)))
                    cur.execute("create table if not exists %s like V2RETAIL.GOLD.%s" % (table, stg))
                    cur.execute("alter table %s swap with V2RETAIL.GOLD.%s" % (table, stg))
                    cur.execute("drop table if exists V2RETAIL.GOLD." + stg)
                    cur.execute("create or replace view %s copy grants as select * from %s" % (view, table))
                    cur.execute("grant select on view %s to role PULSE_SVC_ROLE" % view)
                    print("                loaded %d rows (was %s)" % (n, before))
                else:
                    print("                %s: %s" % (status, note))
                cur.execute("insert into %s select %%s, %%s, %%s, %%s, %%s, %%s, %%s, current_timestamp()::timestamp_ntz" % LOG,
                            (key, src, mod, len(rows), before, status, note))
            except Exception as e:  # one bad file must not stop the others
                failed += 1
                print("%-15s ERROR %s" % (key, e))
                if cur is not None:
                    try:
                        cur.execute("insert into %s select %%s, null, null, null, null, 'ERROR', %%s, current_timestamp()::timestamp_ntz"
                                    % LOG, (key, str(e)[:900]))
                    except Exception:
                        pass
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if conn is not None:
            conn.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
