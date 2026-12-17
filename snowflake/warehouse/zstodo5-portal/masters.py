"""Masters used by the ZSTODO5 picklist logic: catalogue, freshness, search viewers, article check."""
from __future__ import annotations

import datetime as dt
import json
import os
import time

import data

HERE = os.path.dirname(os.path.abspath(__file__))
MSA_JSON = os.path.join(HERE, "msa_section.json")
DB = "V2RETAIL.BRONZE."

# key -> catalogue entry. "table" = Snowflake BRONZE table the portal reads (None = local file).
MASTERS = [
    dict(key="lagp", sap="LAGP", name="Storage bin master", table="LAGP",
         used="Only pick bins are used: bin type F1 or blank, not blocked for removal (SKZUA).",
         rule="LPTYP = F1 or blank, SKZUA blank (G1 and other types not used)"),
    dict(key="msa", sap="ZWM_MSA_SECTION", name="Section map (level)", table=None,
         used="First 2 characters of the bin → section; one DO group per store per section.",
         rule="Copy of SAP PRD table in msa_section.json (refresh if SAP changes)"),
    dict(key="binseq", sap="ZWM_BIN_SORTING", name="Bin sequence (walk order)", table="ZWM_BIN_SORTING",
         used="Order of bins inside each DO group — same order the HHT pick screen shows.",
         rule="SORT ascending, then bin; bins without a sequence come first"),
    dict(key="pack", sap="MARM (PAK)", name="Pack size", table="ET_ZMM_MARM",
         used="Pass 1 picks only full packs (multiples of UMREZ for unit PAK).",
         rule="MEINH = PAK · no entry → pack size 1"),
    dict(key="hub", sap="ZWMHUB01", name="Store → hub", table="ZWMHUB01",
         used="STO PLANT column: hub of the store when hub routing is on.",
         rule="Latest EXTRACT_DATE per plant"),
    dict(key="dc", sap="ZWM_DC_MASTER", name="DC → pick storage type", table="ZWM_DC_MASTER",
         used="Source storage type of the TO (DH24 = E01, DW01 = E03).",
         rule="Fixed by DC"),
    dict(key="mara", sap="MARA", name="Article master", table="MARA",
         used="Validation: article must exist and not be blocked (MSTAE 03).",
         rule="Error if missing or MSTAE = 03"),
    dict(key="mbew", sap="MBEW", name="MAP (moving price)", table="MBEW",
         used="MAP STATUS column + validation warning at the source plant.",
         rule="AVAILABLE if VERPR > 0 at the VENDOR plant"),
    dict(key="t001w", sap="T001W", name="Plant / business place", table="T001W",
         used="Validation: receiving store must exist and have a business place.",
         rule="Error if store missing or J_1BBRANCH blank"),
]
NOT_USED = [
    dict(sap="MARC", note="Article extension / availability check — not checked by design (your decision)."),
    dict(sap="ZWM_STO_SEQ", note="Read by ZSTODO5 but never used in its logic — no effect on the picklist."),
    dict(sap="ZSTODO_PLANT", note="Stores barred from ZSTODO5 — table is empty in PRD."),
    dict(sap="LFA1 / KNA1", note="GSTIN for STO document type (ZUB1/ZSTO) — not relevant for picking."),
]
_CACHE = {"t": 0, "v": None}


def _ist(ts):
    return ts.astimezone(data.IST) if ts else None


def catalogue(force=False):
    """Catalogue + row counts + last refresh, cached 10 minutes."""
    if not force and _CACHE["v"] and time.time() - _CACHE["t"] < 600:
        return _CACHE["v"]
    conn = data.connect()
    cur = conn.cursor()
    tables = [m["table"] for m in MASTERS if m["table"]]
    cur.execute("""select table_name, row_count, last_altered from V2RETAIL.INFORMATION_SCHEMA.TABLES
                   where table_schema = 'BRONZE' and table_name in (select value::string from
                   table(flatten(input => parse_json(%(t)s))))""", {"t": json.dumps(tables)})
    info = {t: (n, _ist(la)) for t, n, la in cur.fetchall()}
    conn.close()
    now = dt.datetime.now(data.IST)
    out = []
    for m in MASTERS:
        e = dict(m)
        if m["key"] == "msa":
            js = json.load(open(MSA_JSON, encoding="utf-8"))
            e["rows"] = sum(len(v) for k, v in js.items() if not k.startswith("_"))
            ts = dt.datetime.fromtimestamp(os.path.getmtime(MSA_JSON), data.IST)
            e["source"] = "msa_section.json (copied from SAP PRD)"
        else:
            n, ts = info.get(m["table"], (None, None))
            e["rows"] = n
            e["source"] = f"Snowflake BRONZE.{m['table']}"
        e["refreshed"] = ts.strftime("%d-%m-%Y %H:%M") if ts else "unknown"
        age = (now - ts).total_seconds() / 86400 if ts else 999
        e["age_days"] = round(age, 1)
        e["fresh"] = "ok" if age <= 2 else "warn" if age <= 10 else "old"
        if m["key"] == "msa":
            e["fresh"] = "static"
        out.append(e)
    v = dict(masters=out, not_used=NOT_USED, checked=now.strftime("%d-%m-%Y %H:%M"))
    _CACHE.update(t=time.time(), v=v)
    return v


def _q(cur, sql, p):
    cur.execute(sql, p)
    cols = [d[0].lower() for d in cur.description]
    return cols, [list(r) for r in cur.fetchall()]


def view(key, q="", dc="DH24", limit=300):
    """Search one master. q = article / bin / plant (prefix match); returns columns + rows."""
    q = (q or "").strip().upper()
    art = data.norm_matnr(q) if q else ""
    like = q + "%"
    dc = (dc or "DH24").upper()
    lgtyp = {"DH24": "E01", "DW01": "E03"}.get(dc, "E01")
    if key == "msa":
        js = json.load(open(MSA_JSON, encoding="utf-8"))
        rows = [[w, z, s] for w, mp in js.items() if not w.startswith("_") for z, s in sorted(mp.items())
                if (not q or z.startswith(q) or s == q or w == q)]
        return dict(columns=["dc", "bin prefix", "section"], rows=rows[:limit], total=len(rows))
    conn = data.connect()
    cur = conn.cursor()
    p = {"q": q, "like": like, "art": art, "dc": dc, "t": lgtyp, "n": limit}
    try:
        if key == "lagp":
            cols, rows = _q(cur, f"""select lgtyp, lgpla bin, lgber, coalesce(lptyp,'') bin_type,
                    coalesce(skzua,'') blocked_removal, coalesce(skzue,'') blocked_putaway,
                    iff(coalesce(lptyp,'') in ('F1','') and coalesce(skzua,'') = '', 'YES', 'NO') used_for_picking
                    from {DB}LAGP where lgnum = 'V2R' and lgtyp = %(t)s and (%(q)s = '' or lgpla like %(like)s)
                    order by lgpla limit %(n)s""", p)
        elif key == "binseq":
            cols, rows = _q(cur, f"""select lgtyp, lgber, lgpla bin, sort bin_sequence from {DB}ZWM_BIN_SORTING
                    where lgnum = 'V2R' and lgtyp = %(t)s and (%(q)s = '' or lgpla like %(like)s or sort = %(q)s)
                    order by sort, lgpla limit %(n)s""", p)
        elif key == "pack":
            cols, rows = _q(cur, f"""select ltrim(matnr,'0') article, meinh unit, umrez::int pcs_per_pack, ean11
                    from {DB}ET_ZMM_MARM where meinh = 'PAK' and (%(q)s = '' or ltrim(matnr,'0') like %(like)s)
                    order by 1 limit %(n)s""", p)
        elif key == "hub":
            cols, rows = _q(cur, f"""select plant store, store_name, hub, hub_name, rdc from {DB}ZWMHUB01
                    where (%(q)s = '' or plant like %(like)s or hub like %(like)s or rdc = %(q)s
                           or upper(store_name) like '%%' || %(q)s || '%%')
                    qualify row_number() over (partition by plant order by extract_date desc nulls last) = 1
                    order by plant limit %(n)s""", p)
        elif key == "dc":
            cols, rows = _q(cur, f"""select werks dc, lgnum, lgtyp pick_storage_type, nltyp, lgort
                    from {DB}ZWM_DC_MASTER order by 1""", p)
        elif key == "mara":
            cols, rows = _q(cur, f"""select ltrim(matnr,'0') article, mtart, matkl, coalesce(mstae,'') status,
                    iff(mstae = '03', 'BLOCKED', 'OK') picklist_check, bismt ref_article
                    from {DB}MARA where (%(q)s <> '' and ltrim(matnr,'0') like %(like)s) order by 1 limit %(n)s""", p)
        elif key == "mbew":
            cols, rows = _q(cur, f"""select ltrim(matnr,'0') article, bwkey plant, vprsv price_control,
                    iff(verpr::float > 0, 'AVAILABLE', 'NOT AVAILABLE') map_status
                    from {DB}MBEW where bwkey in ('DH24','DW01') and (%(q)s <> '' and ltrim(matnr,'0') like %(like)s)
                    order by 1, 2 limit %(n)s""", p)
        elif key == "t001w":
            cols, rows = _q(cur, f"""select werks plant, name1 name, coalesce(j_1bbranch,'') business_place,
                    iff(coalesce(j_1bbranch,'') = '', 'MISSING', 'OK') picklist_check
                    from {DB}T001W where (%(q)s = '' or werks like %(like)s or upper(name1) like '%%' || %(q)s || '%%')
                    order by 1 limit %(n)s""", p)
        else:
            return dict(error="unknown master")
    finally:
        conn.close()
    for r in rows:
        for i, v in enumerate(r):
            if isinstance(v, (dt.date, dt.datetime)):
                r[i] = v.strftime("%d-%m-%Y")
            elif isinstance(v, float) and v.is_integer():
                r[i] = int(v)
    need_q = key in ("mara", "mbew") and not q
    return dict(columns=cols, rows=rows, total=len(rows), limited=len(rows) >= limit,
                hint="Type an article number to search" if need_q else "")


def article(q, dc="DH24"):
    """One article across the masters for one DC (no stock)."""
    art = data.norm_matnr(q)
    dc = (dc or "DH24").upper()
    conn = data.connect()
    cur = conn.cursor()
    p = {"a": art, "dc": dc}
    try:
        _, mara = _q(cur, f"select coalesce(mstae,''), mtart, matkl from {DB}MARA where ltrim(matnr,'0') = %(a)s", p)
        _, pack = _q(cur, f"select max(umrez::int) from {DB}ET_ZMM_MARM where meinh = 'PAK' and ltrim(matnr,'0') = %(a)s", p)
        _, mbew = _q(cur, f"select max(verpr::float) from {DB}MBEW where bwkey = %(dc)s and ltrim(matnr,'0') = %(a)s", p)
    finally:
        conn.close()
    m = mara[0] if mara else None
    has_map = bool(mbew and mbew[0][0] and mbew[0][0] > 0)
    checks = [
        dict(master="MARA", label="Article exists / not blocked", ok=bool(m) and m[0] != "03",
             value="Not found" if not m else ("BLOCKED (03)" if m[0] == "03" else f"OK · type {m[1]} · MC {m[2]}")),
        dict(master="MBEW", label=f"MAP at {dc}", ok=has_map, value="AVAILABLE" if has_map else "NOT AVAILABLE"),
        dict(master="MARM PAK", label="Pack size", ok=True,
             value=f"{pack[0][0]} pcs per pack" if pack and pack[0][0] else "none → 1"),
    ]
    return dict(article=art, dc=dc, checks=checks)
