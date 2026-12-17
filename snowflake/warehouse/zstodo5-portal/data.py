"""Upload parsing, validation and Snowflake loaders for the ZSTODO5 portal."""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import re

import pandas as pd
import snowflake.connector

from engine import Quant, norm_wdatu

HERE = os.path.dirname(os.path.abspath(__file__))
AUTO = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# Column order of the SAP template (TY_UPLOAD): SRNO ALLOC_D ALLOC_N LIFNR MATNR MENGE WERKS SALE_D ABATCH
COLS = ["srno", "alloc_d", "alloc_n", "lifnr", "matnr", "qty", "werks", "sale_d", "abatch"]
HEADERS = ["Serial No", "Allocation Date", "Allocation Number", "VENDOR", "MATERIAL NO",
           "QUANTITY", "RECEIVING STORE", "Sale/Display", "Batch"]
ALIASES = {
    "srno": ["serialno", "srno", "slno", "sno"],
    "alloc_d": ["allocationdate", "allocdate", "allocdt"],
    "alloc_n": ["allocationnumber", "allocno", "allocationno", "allocnumber"],
    "lifnr": ["vendor", "lifnr", "sourcedc", "supplyingplant", "dc"],
    "matnr": ["materialno", "material", "article", "matnr", "articleno"],
    "qty": ["quantity", "qty", "menge"],
    "werks": ["receivingstore", "store", "werks", "receivingplant", "site"],
    "sale_d": ["saledisplay", "sale", "saled"],
    "abatch": ["batch", "abatch"],
}
BLOCKED_DC = {"DH26"}


def connect():
    cfg = json.load(open(os.path.join(AUTO, "snowflake_config.json")))
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"],
        role=cfg["role"], authenticator=cfg["authenticator"],
        private_key_file=os.path.join(AUTO, "keys", "anupam_rsa.p8"),
        database="V2RETAIL",
        network_timeout=900,   # a stalled result download fails after 15 min instead of hanging the portal (23-10-2026)
    )


def norm_matnr(v):
    s = str(v).strip()
    if re.fullmatch(r"\d+(\.0+)?", s):
        s = s.split(".")[0].lstrip("0")
    return s.upper()


def _norm_key(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
        return ""
    if isinstance(v, (dt.date, dt.datetime, pd.Timestamp)):
        return v.strftime("%Y%m%d")
    s = str(v).strip()
    for fmt in ("%d.%m.%Y", "%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y%m%d", "%d.%m.%y"):
        try:
            return dt.datetime.strptime(s.split(" ")[0], fmt).strftime("%Y%m%d")
        except ValueError:
            pass
    if re.fullmatch(r"\d{5}(\.0+)?", s):          # excel serial
        return (dt.date(1899, 12, 30) + dt.timedelta(days=int(float(s)))).strftime("%Y%m%d")
    return "BAD:" + s


def read_upload(filename, raw: bytes) -> pd.DataFrame:
    name = filename.lower()
    df = None
    if name.endswith((".xlsx", ".xlsm")):
        df = pd.read_excel(io.BytesIO(raw), dtype=object, header=None)
    elif name.endswith(".xls"):
        try:
            df = pd.read_excel(io.BytesIO(raw), dtype=object, header=None)
        except Exception:
            df = None                              # SAP "XLS" is tab text
    if df is None:
        text = raw.decode("utf-8-sig", errors="replace")
        sep = "\t" if "\t" in text.splitlines()[0] else ","
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype=object, header=None, skip_blank_lines=True)
    df = df.dropna(how="all")
    # header row: map by name when recognised, else positional (SAP behaviour)
    first = [_norm_key(x) for x in df.iloc[0].tolist()]
    mapping = {}
    for i, h in enumerate(first):
        for col, al in ALIASES.items():
            if h in al and col not in mapping:
                mapping[col] = i
    has_header = len(mapping) >= 4 or not str(df.iloc[0, 0]).strip().replace(".0", "").isdigit()
    if has_header:
        df = df.iloc[1:]
    # SAP (TEXT_CONVERT_XLS_TO_SAP) reads purely by position, whatever the header text says
    # (e.g. BDC-QTY / DISPATCH DAY / Remark). Use header names only if all 9 are recognised
    # AND they are in a different order; otherwise positional like SAP.
    if len(mapping) == len(COLS) and [mapping[c] for c in COLS] != list(range(len(COLS))):
        df = pd.DataFrame({c: df.iloc[:, mapping[c]] for c in COLS})
    else:
        df = df.iloc[:, :9]
        df.columns = COLS[: df.shape[1]]
        for c in COLS:
            if c not in df.columns:
                df[c] = ""
    return df.reset_index(drop=True)


def clean_rows(df):
    rows = []
    for i, r in df.iterrows():
        def s(c):
            v = r[c]
            return "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()
        qty_s = s("qty").replace(",", "")
        try:
            qty = float(qty_s) if qty_s else 0.0
        except ValueError:
            qty = -1.0
        srno_s = s("srno")
        try:
            srno = int(float(srno_s)) if srno_s else 0
        except ValueError:
            srno = 0
        rows.append(dict(line=i + 2, srno=srno, alloc_d=_date(r["alloc_d"]), alloc_n=s("alloc_n").upper(),
                         lifnr=s("lifnr").upper(), matnr=norm_matnr(s("matnr")) if s("matnr") else "",
                         qty=qty, werks=s("werks").upper(), sale_d=s("sale_d").upper(),
                         abatch=s("abatch").upper()))
    return rows


FIFO_CFG = os.path.join(HERE, "config", "fifo_categories.json")
# Business master (GM MAJ CAT list for FIFO). Read at every build (cached by file time); JSON = fallback if share is down.
FIFO_MASTER = r"\\file\0-V2\04-DEPARTMENT\09-IT\06-TASK-TRACKER\03-BRD\01 MM\0000-GM-MAJ CAT FIFO IN STO DO - MASTER"
_fifo_cache = {}


def _fifo_master_file():
    try:
        xs = [f for f in os.listdir(FIFO_MASTER) if f.lower().endswith((".xlsx", ".xlsm", ".xls")) and not f.startswith("~$")]
    except OSError:
        return None
    if not xs:
        return None
    return max((os.path.join(FIFO_MASTER, f) for f in xs), key=os.path.getmtime)   # newest file in the folder wins


def _read_fifo_master(path, cur):
    """Excel cols SEG / DIV / SUB DIV / MJ CAT / SSN / MAJ STATUS -> {MATKL: MAJ CAT} for status ACT / T-ACT."""
    df = pd.read_excel(path, dtype=str, header=None).fillna("")
    hdr = next(i for i, r in df.iterrows() if any(str(v).strip().upper() in ("MJ CAT", "MAJ CAT", "MAJ_CAT") for v in r))
    df.columns = [str(c).strip().upper() for c in df.iloc[hdr]]
    df = df.iloc[hdr + 1:]
    mc_col = next(c for c in df.columns if c in ("MJ CAT", "MAJ CAT", "MAJ_CAT"))
    st_col = next((c for c in df.columns if "STATUS" in c), None)
    cats, skipped = [], []
    for _, r in df.iterrows():
        mc = str(r[mc_col]).strip().upper()
        if not mc:
            continue
        st = str(r[st_col]).strip().upper() if st_col else "ACT"
        (cats if st in ("ACT", "T-ACT", "") else skipped).append(mc)
    cats = sorted(set(cats))
    cur.execute("""select upper(trim(maj_category)), matkl from V2RETAIL.SILVER.DIM_MERCH_HIERARCHY_CURRENT
                   where upper(trim(maj_category)) in (select value::string from table(flatten(input => parse_json(%(c)s))))""",
                {"c": json.dumps(cats)})
    matkl = {str(mk).lstrip("0"): mc for mc, mk in cur.fetchall()}
    return dict(matkl=matkl, maj_cats=cats, unmapped=sorted(set(cats) - set(matkl.values())), skipped=sorted(set(skipped)))


def load_fifo_config(cur=None) -> dict:
    """Expiry categories picked FIFO (MARA-MATKL -> MAJ CAT name). Source = master Excel on the share (resolved
    MAJ CAT -> MATKL via SILVER.DIM_MERCH_HIERARCHY_CURRENT); config\\fifo_categories.json is the fallback and holds
    the on/off switch. Read at every build."""
    try:
        c = json.load(open(FIFO_CFG, encoding="utf-8"))
    except (OSError, ValueError):
        c = {}
    base = dict(enabled=bool(c.get("enabled", True)), matkl={str(k): v for k, v in (c.get("matkl") or {}).items()},
                source="config\\fifo_categories.json")
    if cur is None or not c.get("use_master", True):
        return base
    path = _fifo_master_file()
    if not path:
        base["source"] += " (master folder not reachable)"
        return base
    try:
        key = (path, os.path.getmtime(path))
        if _fifo_cache.get("key") != key:
            _fifo_cache.update(key=key, val=_read_fifo_master(path, cur))
        m = _fifo_cache["val"]
    except Exception as e:                      # bad / locked file -> keep last good, else JSON
        if "val" in _fifo_cache:
            m = _fifo_cache["val"]
        else:
            base["source"] += f" (master read failed: {e})"
            return base
    if not m["matkl"]:
        return base
    return dict(enabled=base["enabled"], matkl=m["matkl"], maj_cats=m["maj_cats"], unmapped=m["unmapped"],
                skipped=m["skipped"], source=os.path.basename(path))


def load_master(rows, stock="closing"):
    """Pull everything the planner + validation need for the articles/DCs in the file."""
    dcs = sorted({r["lifnr"] for r in rows if r["lifnr"]})
    arts = sorted({r["matnr"] for r in rows if r["matnr"]})
    conn = connect()
    cur = conn.cursor()
    arts_json = json.dumps(arts)
    flat = "select value::string from table(flatten(input => parse_json(%(a)s)))"
    p = {"a": arts_json, "d": json.dumps(dcs)}
    dflat = "select value::string from table(flatten(input => parse_json(%(d)s)))"

    live_info = None
    if stock == "live":
        import live_stock               # lazy: live_stock imports data
        quants, live_asof, live_info = live_stock.live_quants(dcs, arts, cur)
    else:
        cur.execute(f"""
            with snap as (
                select werks, max(snap_date) d from V2RETAIL.BRONZE.LQUA_SNAPSHOT
                 where lgnum = 'V2R' and lgtyp in ('E01','E02','E03') and werks in ({dflat})
                 group by werks)
            select q.werks, ltrim(q.matnr,'0') m, q.lgtyp, q.lgpla, coalesce(l.lgber,''), q.verme::float,
                   coalesce(bs.sort,''), coalesce(q.wdatu::string,'')
              from V2RETAIL.BRONZE.LQUA_SNAPSHOT q
              join snap on snap.werks = q.werks and snap.d = q.snap_date
              join V2RETAIL.BRONZE.LAGP l
                on l.lgnum = q.lgnum and l.lgtyp = q.lgtyp and l.lgpla = q.lgpla
              left join (select lgnum, lgtyp, lgpla, min(sort) sort from V2RETAIL.BRONZE.ZWM_BIN_SORTING
                          group by 1, 2, 3) bs
                on bs.lgnum = q.lgnum and bs.lgtyp = q.lgtyp and bs.lgpla = q.lgpla
             where q.lgnum = 'V2R' and q.lgtyp in ('E01','E02','E03')
               and ltrim(q.matnr,'0') in ({flat})
               and coalesce(l.skzua,'') = '' and coalesce(l.lptyp,'') in ('F1','')
               and q.verme > 0
             order by q.werks, q.lgpla, m, q.lqnum""", p)
        quants = [Quant(w, m, t, b, g, float(v), s, norm_wdatu(wd)) for w, m, t, b, g, v, s, wd in cur.fetchall()]

    stores = sorted({r["werks"] for r in rows if r["werks"]})
    cur.execute("""select werks, coalesce(j_1bbranch,'') from V2RETAIL.BRONZE.T001W
                   where werks in (select value::string from table(flatten(input => parse_json(%(s)s))))""",
                {"s": json.dumps(stores)})
    t001w = {w: b for w, b in cur.fetchall()}

    cur.execute(f"""select ltrim(matnr,'0'), max(umrez::float) from V2RETAIL.BRONZE.ET_ZMM_MARM
                    where meinh = 'PAK' and ltrim(matnr,'0') in ({flat}) group by 1""", p)
    pack = {m: (int(u) if u else 1) for m, u in cur.fetchall()}

    cur.execute(f"""select ltrim(matnr,'0'), coalesce(mstae,''), coalesce(bismt,''), coalesce(raube,''), coalesce(matkl,'')
                    from V2RETAIL.BRONZE.MARA where ltrim(matnr,'0') in ({flat})""", p)
    mara = {m: dict(mstae=s, bismt=b, raube=rb, matkl=mk) for m, s, b, rb, mk in cur.fetchall()}
    fifo_cfg = load_fifo_config(cur)
    fifo_mc = fifo_cfg["matkl"] if fifo_cfg.get("enabled", True) else {}
    fifo_arts = {m: fifo_mc[a["matkl"]] for m, a in mara.items() if a["matkl"] in fifo_mc}

    cur.execute(f"""select ltrim(matnr,'0'), bwkey, verpr::float from V2RETAIL.BRONZE.MBEW
                    where vprsv = 'V' and bwkey in ({dflat}) and ltrim(matnr,'0') in ({flat})""", p)
    mbew = {(m, b): v for m, b, v in cur.fetchall()}

    # MAP (moving average price) per piece at the source plant, any price control, no valuation type
    cur.execute(f"""select ltrim(matnr,'0'), bwkey, verpr::float / nullif(peinh::float, 0)
                    from V2RETAIL.BRONZE.MBEW
                    where coalesce(bwtar,'') = '' and bwkey in ({dflat}) and ltrim(matnr,'0') in ({flat})""", p)
    map_price = {(m, b): v for m, b, v in cur.fetchall()}

    cur.execute("""select plant, hub from V2RETAIL.BRONZE.ZWMHUB01
                   qualify row_number() over (partition by plant order by extract_date desc nulls last) = 1""")
    hub = {pl: h for pl, h in cur.fetchall()}

    asof = live_asof if stock == "live" else _snap_dates(cur, dcs)
    conn.close()
    msa = json.load(open(os.path.join(HERE, "msa_section.json")))
    return dict(quants=quants, t001w=t001w, pack=pack, mara=mara, mbew=mbew, map_price=map_price, hub=hub, msa=msa,
                fifo_arts=fifo_arts, fifo_cfg=fifo_cfg,
                asof=asof, live_info=live_info)


def _snap_dates(cur, dcs=None):
    """Closing-stock date per DC from LQUA_SNAPSHOT, e.g. 'DH24 06-10-2026, DW01 06-10-2026'."""
    cur.execute("""select werks, max(snap_date) from V2RETAIL.BRONZE.LQUA_SNAPSHOT
                   where lgnum = 'V2R' and lgtyp in ('E01','E03') and snap_date >= current_date - 30
                   group by 1 order by 1""")
    got = [(w, d) for w, d in cur.fetchall() if not dcs or w in dcs]
    return ", ".join(f"{w} {d:%d-%m-%Y}" for w, d in got) or "no snapshot"


def stock_asof():
    conn = connect()
    try:
        return _snap_dates(conn.cursor())
    finally:
        conn.close()


def validate(rows, m, hub_routing):
    """PRD checks that can be done from Snowflake. Returns (issues, valid_rows)."""
    issues = []

    def add(r, level, msg):
        issues.append(dict(line=r["line"], srno=r["srno"], lifnr=r["lifnr"], store=r["werks"],
                           matnr=r["matnr"], level=level, message=msg))
    bad_lines = set()
    for r in rows:
        errs = []
        if r["lifnr"] in BLOCKED_DC:
            errs.append(f"This Tcode is not valid for {r['lifnr']}")
        if not r["matnr"]:
            errs.append("Article is blank")
        if not r["srno"]:
            errs.append("SRNO is blank")
        if not r["werks"]:
            errs.append("Receiving store is blank")
        if not r["lifnr"]:
            errs.append("Vendor (source DC) is blank")
        if not r["alloc_d"]:
            errs.append("Allocation Date is Blank")
        elif r["alloc_d"].startswith("BAD:"):
            errs.append(f"Allocation Date not readable: {r['alloc_d'][4:]}")
        if not r["alloc_n"]:
            errs.append("Allocation Number is Blank")
        if r["qty"] <= 0:
            errs.append("Quantity missing or not positive")
        if r["werks"]:
            if r["werks"] not in m["t001w"]:
                errs.append("Store not found in plant master (T001W)")
            elif m["t001w"][r["werks"]] == "":
                errs.append("Please maintain Business Place (T001W)")
        if r["matnr"]:
            a = m["mara"].get(r["matnr"])
            if a is None:
                errs.append("Article Not Exist")
            elif a["mstae"] == "03":
                errs.append("Article Blocked")
            elif not a.get("raube"):
                add(r, "Warning", "Storage condition (MARA-RAUBE) missing - SAP DO would not be "
                                  "warehouse-relevant, so no TO can be created")
            if r["lifnr"] and m["mbew"].get((r["matnr"], r["lifnr"])) == 0:
                errs.append("Article Moving Price Not Maintained")
        for e in errs:
            add(r, "Error", e)
        if errs:
            bad_lines.add(r["line"])
        if hub_routing and r["werks"] and r["werks"] not in m["hub"] and not errs:
            add(r, "Info", "No hub in ZWMHUB01 - STO goes directly to the store")
        if r["lifnr"] and r["matnr"] and not errs and (m["map_price"].get((r["matnr"], r["lifnr"])) or 0) <= 0:
            add(r, "Warning", f"MAP NOT AVAILABLE at source plant {r['lifnr']} - maintain MAP (MBEW)")
        if r["lifnr"] and r["lifnr"] not in m["msa"] and r["lifnr"] not in BLOCKED_DC and not errs:
            add(r, "Warning", f"No section map / pick stock type for {r['lifnr']} - nothing can be picked")
    valid = [r for r in rows if r["line"] not in bad_lines]
    return issues, valid
