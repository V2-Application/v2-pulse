"""ST-GRID-REPORT (28-Dec-2026, Nikhil: "create one separate presets format", ST-GRID-REPORT-2026-12-27.xlsx): one row per store x SEG x
GRID x GRID VALUE - the store tables by size, colour, range segment ... under each other in ONE report, in the Excel's columns and order.

/mis/sf-explorer?t=reporting.st_grid_report - it opens like a table added in CENTRAL-REPORTS, but no such table exists: its FROM is a UNION ALL
of REPORTING.T_ST_MJ_<grid>, each with the layout's helper columns (mis_mrst_scm_tstmj), so a figure here is that table's own report's.
Every grid is a full split of the SAME sale and stock: a total over several grids would count it once per grid. Quantities and values are
therefore blank on a row / total of more than one grid; pick one GRID to see them.
CONTB% = the row's share of its store x SEG x GRID: each grid adds up to 100% on its own (29-Dec-2026, Nikhil: over all eleven grids together
one grid was about 9%, so its rows showed 1 - 5% under a total of 200% when GRID was picked in the column filter).
TOTAL / SUB TOTAL of CONTB% = 100% for each SEG in it, APP and GM = 200% (28-Dec-2026, Nikhil), however many stores there are.
"""
import collections
import datetime
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import mis_dc_grid as dcgrid
from . import mis_explorer_engine as eng
from . import mis_fast_copy as fast
from . import mis_mrst_scm as scm
from . import mis_mrst_scm_tstmj as mrst

NAME = "V2RETAIL.REPORTING.ST_GRID_REPORT"   # the page's key, not a table
GRIDS = collections.OrderedDict([
    ("SIZE", mrst.SZ_NAME), ("CLR", mrst.CLR_NAME), ("RNG-SEG", mrst.SEG_NAME), ("FIT", mrst.FIT_NAME), ("PATTERN", mrst.PAT_NAME),
    ("MRP", mrst.MRP_NAME), ("FAB-MVGR1", mrst.FAB_NAME), ("FAB-MVGR2", mrst.FAB2_NAME), ("WEAVE-1", mrst.WEAVE_NAME),
    ("WEAVE-2", mrst.WEAVE2_NAME), ("VENDOR", mrst.VND_NAME)])
KEYS = ["ST_CD", "ST_NM", "ZONE", "REG", "STATE", "SEG", "DIV", "SUB_DIV", "MAJ_CAT"]
SEGS = ("APP", "GM")   # 28-Dec-2026, Nikhil: "in seg consider only app and gm", each its own 100% in CONTB%
GRAIN = ["ST_CD", "SEG", "GRID", "GRID_VALUE"]
LEVELS = collections.OrderedDict([
    ("ST_CD", ("ST CD", "ST_CD", "ST_NM")), ("SEG", ("SEG", "SEG", None)), ("GRID", ("GRID", "GRID", None)),
    ("GRID_VALUE", ("GRID VALUE", "GRID_VALUE", None)), ("ZONE", ("ZONE", "ZONE", None)), ("REG", ("REGIONAL", "REG", None)),
    ("STATE", ("STATE NM", "STATE", None)), ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("S-DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MJ", "MAJ_CAT", None))])
_NONE = {"v": "CAST(NULL AS FLOAT)", "q": "CAST(NULL AS FLOAT)"}


def layout(day):
    """[(block, sub-heading, [(id, heading)])] - the Excel's columns G to EJ in its order. An id of mis_mrst_scm is that column."""
    m0, m1 = scm.MON[day.month - 1], scm.MON[day.month % 12]
    w3 = lambda p, a=("TD", "L7D", "L30D"): [(f"{p}_{a[0]}", "TD"), (f"{p}_{a[1]}", "L-7D"), (f"{p}_{a[2]}", "L-4WK")]   # noqa: E731
    return [
        ("1+6-STR", "", [("MS_STR_TD", "TD\nSTR"), ("MS_STR_L7D", "L-7D\nSTR"), ("MS_STR_L30D", "L-4WK\nSTR")]),
        ("GP-PSF", "", [("MS_PSF_TD", "TD\nGP\nPSF"), ("MS_PSF_L7D", "L-7D\nGP\nPSF"), ("MS_PSF_L30D", "L-4WK\nGP\nPSF")]),
        ("GP-PSF", "ST-MJ-GP-PSF", w3("MS_FPSF")),
        ("GP-PSF", "ST-MJ-ACH%", w3("MS_ACH")),
        ("", "", [("MS_HV_TD", "GP-H/V\nSTATUS\n(TD-7D)"), ("MS_HV_L7D", "GP-H/V\nSTATUS\n(L-7D-30D)")]),
        ("ST-STK-V", "", [("MS_MBV", "DISP\nMBV"), ("MS_AUTO_V", "AUTO-DISP\nSTK-V"), ("MS_TRF_V", "BGT\nTRF-IN\nSTK-V"), ("MS_CF_V", "BGT-CF\nSTK-V"),
                          ("MS_SV_0001", "0001\nACT\nSTK-V")]),
        ("ST-STK-V", "0002", [("MS_SV_V01", "V01"), ("MS_SV_V02", "V02")]),
        ("ST-STK-V", "", [("MS_SV_0006", "0006\nACT\nSTK-V"), ("MS_SV_0017", "0017\nACT\nSTK-V"), ("MS_MSA_V", "TTL-MSA\nV02-VAL"), ("GR_PG_V", "TTL-PRO\nGRT-VAL"),
                          ("MS_SV_HF", "HUB\nPRD\n(FRESH)"), ("MS_SV_HG", "HUB\nPRD\n(GRT)"), ("MS_LYSP_V", "LYSP\nSTK-V"), ("MS_FR_V", "FILL\nRATE%"),
                          ("MS_SH_V", "SHORT"), ("MS_EX_V", "EXCESS"), ("MS_TTL_V", "TTL\nSTORE\nVAL")]),
        ("ST-STK-Q", "", [("MS_MMBQ", "MODEL\nMBQ"), ("MS_FIX_MBQ", f"{m0} BGT\nMBQ"), ("MS_MBQ", "DISP\nMBQ\n(PUR)"), ("MS_AQ_L7D", "AUTO\nDISP-Q"),
                          ("GR_TRF_IN_Q", "BGT\nTRF-IN-Q"), ("GR_TRF_OUT_Q", "BGT\nTRF-OUT-Q"), ("GR_CF_Q", "BGT-CF\nSTK-Q"), ("MS_SQ_0001", "0001\nACT\nSTK-Q"),
                          ("MS_FR_Q", "FILL\nRATE%")]),
        ("ST-STK-Q", "BGT-SH/EX", [("MS_SH_Q", "SH"), ("MS_EX_Q", "EX")]),
        ("ST-STK-Q", "AUTO-SH/EX", [("MS_ASH_Q", "SH"), ("MS_AEX_Q", "EX")]),
        ("ST-STK-Q", "0002", [("MS_SQ_V01", "V01"), ("MS_SQ_V02", "V02")]),
        ("ST-STK-Q", "", [("MS_SQ_0006", "0006\nACT\nSTK-Q"), ("MS_SQ_0017", "0017\nACT\nSTK-Q"), ("MS_MSA_Q", "TTL-MSA\nV02-QTY"), ("GR_PG_Q", "TTL-PRO\nGRT-QTY"),
                          ("MS_SQ_HF", "HUB\nPRD\n(FRESH)"), ("MS_SQ_HG", "HUB\nPRD\n(GRT)"), ("GR_HUB_INT", "HUB\nINT"), ("MS_LYSP_Q", "LYSP\nSTK-Q")]),
        ("ST-STK-Q", "0001-AVG-STK-Q30-DAYS", [("MS_AVS_MTD", "MTD\nAVG-STK"), ("MS_AVS_L7D", "L_7D\nAVG"), ("MS_AVS_L30D", "L_30D\nAVG")]),
        ("ST-STK-Q", "AUTO-STK-Q", [("MS_AS_TD", "TD"), ("MS_AS_MTD", "MTD"), ("MS_AS_L7D", "L-7D"), ("MS_AS_L30D", "L-30D")]),
        ("ST-STK-Q", "", [("MS_TTL_Q", "TTL\nSTORE\nQTY")]),
        ("BGT-V", "", [("MS_PD_V", "PD\nSALE\nTGT"), ("MS_BGT_V", f"{m0}\nBGT"), ("MS_BGT_V_NM", f"{m1}\nBGT"), ("MS_BGT_TD", "TD")]),
        ("SALE-V-(REF-DATA)", "", [("MS_S_TD", "TD"), ("MS_S_MTD", "MTD"), ("MS_DFS_V", f"{m0}\nAUTO SALE"), ("MS_DFS_V_NM", f"{m1}\nAUTO SALE"),
                                   ("MS_S_A7", "AVG\nL-7D"), ("MS_S_A4", "AVG\nL-4WK"), ("MS_S_LAST_7DAYS", "L-7D"), ("MS_S_LAST_4WEEK", "L-4WK"),
                                   ("MS_S_QTR", "QTR\nTILL-DT"), ("MS_SA_LAST_6MONTH", "L-6MTH"), ("MS_SA_LYSP_SSN", "LYSP\nSSN"),
                                   ("MS_S_PD_ACH", "PD\nSALE\nACH%")]),
        ("BGT-Q", "", [("MS_PD_Q", "PD\nBGT"), ("MS_BGT_Q", f"{m0}\nBGT"), ("MS_BGT_Q_NM", f"{m1}\nBGT")]),
        ("SALE-Q-(REF-DATA)", "", [("MS_Q_TD", "TD"), ("MS_Q_MTD", "MTD"), ("MS_DFS_Q", f"{m0}\nAUTO SALE"), ("MS_DFS_Q_NM", f"{m1}\nAUTO SALE"),
                                   ("MS_Q_A7", "AVG\nL-7D"), ("MS_Q_A4", "AVG\nL-4WK"), ("MS_Q_LAST_7DAYS", "L-7D"), ("MS_Q_LAST_4WEEK", "L-4WK"),
                                   ("MS_Q_QTR", "QTR\nTILL-DT"), ("MS_QA_LAST_6MONTH", "SSN\nTILL-LM"), ("MS_QA_LYSP_SSN", "LYSP\nSSN"),
                                   ("MS_Q_LYSP_MONTH", "LYSP\nMTH"), ("MS_Q_PD_ACH", "PD\nSALE\nACH%")]),
        ("GM-V-(REF-DATA)", "", [("MS_G_TD", "TD"), ("MS_G_MTD", "MTD"), ("MS_G_A7", "AVG\nL-7D"), ("MS_G_A4", "AVG\nL-4WK"), ("MS_G_LAST_7DAYS", "L-7D"),
                                 ("MS_G_LAST_4WEEK", "L-4WK"), ("MS_G_QTR", "QTR\nTILL-DT"), ("MS_GA_LAST_6MONTH", "SSN\nTILL-LM"),
                                 ("MS_GA_LYSP_SSN", "LYSP\nSSN"), ("MS_GA_LYSP_MONTH", "LYSP\nMTH")]),
        ("GM-%", "", w3("MS_GP", ("TD", "LAST_7DAYS", "LAST_4WEEK"))),
        ("CONTB%", "", [("MS_CT_BGT", "SALE-\nBGT-V"), ("MS_CT_MTD", "SALE\nMTD-V"), ("MS_CT_YTD", "SALE\nYTD-V"), ("MS_CT_DISP", "DISP\nBGT-Q"),
                        ("MS_CT_STK", "0001\nSTK-Q")]),
        ("", "", [("MS_DEN", "AVG\nDENCT"), ("MS_APF", "AVG\nAREA/FIX"), ("MS_PPA", "PER\nPC\nAREA"), ("MS_TTL_PPA", "TTL-PER\nPC-AREA"),
                  ("GR_ST_RVS", "ST-MAJ-RVS\nAREA"), ("MS_BGT_AREA", "BGT\nSTK\nAREA"), ("GR_RVS", "TTL-RVS\nAREA")]),
        ("QTY GAP", "", [("MS_QG_MDL", "BGT VS MODEL QTY GAP"), ("MS_QG_MDL_F", "GAP"), ("MS_QG_AUTO", "BGT VS AUTO QTY GAP"), ("MS_QG_AUTO_F", "GAP"),
                         ("MS_QG_LYSP", "BGT VS LYSP QTY GAP"), ("MS_QG_LYSP_F", "GAP")]),
    ]


def _extra(day, whole="store x SEG"):
    """{id: (fmt, SQL, tip)} of the Excel's columns the store layout does not have, and CONTB% (within `whole`, each grid on its own)."""
    cm = scm._months(day)[0]
    one = "MIN(ST_CD) = MAX(ST_CD) AND MIN(GRID) = MAX(GRID)"
    no = "No source for this figure in the store tables: empty"
    out = {"GR_HUB_INT": ("q", _NONE["q"], no),
           "GR_TRF_OUT_Q": ("q", _NONE["q"], no), "GR_CF_Q": ("q", _NONE["q"], no),
           "GR_TRF_IN_Q": ("q", f'SUM("L_{cm}__TRANSFER_QTY")', "Transfer-in qty of the month's budget"),
           "GR_RVS": ("q", 'SUM("W_TD__AVG_AREA")', "The area the TD GP PSF is worked out on"),
           "GR_ST_RVS": ("q", f'IFF({one}, GPSUM("W_TD__AVG_AREA"), NULL)', f"TTL-RVS AREA of all grid values of the {whole} x GRID")}
    for cid, h in (("MS_MSA_V", "MSA_V"), ("GR_PG_V", "PG_V"), ("MS_MSA_Q", "MSA_Q"), ("GR_PG_Q", "PG_Q")):
        out[cid] = mrst.dc_stock(h)[1:]   # 29-Dec-2026, Nikhil: the DC grid report's; PATTERN has no DC table: empty
    for k, col, _lb, what in mrst._contb(day):
        out[f"MS_CT_{k}"] = ("p", f'100 * SUM("{col}") / NULLIF(PSUM("{col}"), 0)',
                             f"Share of the row in the {what} of its {whole}, each grid on its own (of the maj-cats picked on the left, when some are)")
    return out


def catalogue(day, have, whole="store x SEG"):
    """(groups, {helper or column the SQL reads}) - have = every column any of the grids' tables has or can be given."""
    std, ex, groups, use = {c[2]: c for c in scm.columns(set(have), {"as_of": str(day)})}, _extra(day, whole), collections.OrderedDict(), set()
    for block, _sub, cols in layout(day):
        for cid, label in cols:
            fmt, sql, tip = ex[cid] if cid in ex else std[cid][4:7]
            if fmt in ("v", "q") and "NULL AS" not in sql and "MIN(GRID)" not in sql:
                sql = f"IFF(MIN(GRID) = MAX(GRID), {sql}, NULL)"
            sql = re.sub(r'"([^"]+)"', lambda m: m.group(1) if m.group(1) in KEYS or m.group(1).startswith("MSH_") else _alias(m.group(1)), sql)
            use |= set(re.findall(r"\b(?:GC_|MSH_)\w+", sql))
            c = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
            if cid.startswith("MS_CT_"):   # a SEG without any of it (no budget) does not count
                x = re.search(r"\bPSUM\((\w+)\)", sql).group(1)
                c["total_sql"] = "NULLIF(" + " + ".join(f"MAX(IFF(SEG = '{s}' AND {x} <> 0, 100, 0))" for s in SEGS) + ", 0)"
            groups.setdefault("ST-GRID " + (block or "STATUS / AREA"), []).append(c)
    return [{"group": g, "cols": cs} for g, cs in groups.items()], use


def _alias(col):
    return "GC_" + re.sub(r"\W", "_", col)


def _table(name, raw, safe):
    """(FROM of a grid's table under plain column names, those names)."""
    ren = [(c, safe(c)) for c in raw if not re.match(r"^[A-Z_][A-Z0-9_]*$", c)]
    have = {safe(c) for c in raw}
    src = f"(SELECT * RENAME ({', '.join(f'{chr(34)}{a}{chr(34)} AS {b}' for a, b in ren)}) FROM {name})" if ren else name
    add = [(c, lb) for c, lb in [("ST_NM", "ST_NM")] + mrst.STORE if c not in have]
    return (mrst.with_store(src, add) if add else src), have | {c for c, _l in add}


def branch(grid, use, tables, st):
    """One grid of the UNION ALL with the columns `use` (GC_ = a column of the layout, MSH_ = one of its helpers)."""
    name = GRIDS[grid]
    (src, have), day = tables[grid], st["day"]
    mine, sel, need = mrst.own(name, day, have), [], set()
    # by alias: a column with a hyphen in one table (V_PV__STORE-HUB-SIT-QTY) is asked for under that name, read under the plain one
    helper, plain = {_alias(c): v[0] for c, v in mine.items()}, {_alias(c): c for c in have}
    for a in sorted(use):
        if a.startswith("MSH_"):
            need.add(a)
            e = a
        else:
            e = helper.get(a) or plain.get(a, "NULL")   # NULL: this grid's table has no such figure
            need |= {e} if a in helper else set()
        sel.append(f"({e})::FLOAT AS {a}")
    src = mrst.with_helpers(src, need, st["snap"], mrst.exprs(name, mine), day, name)
    val = f"NVL(NULLIF(TRIM(TO_VARCHAR({mrst.FINE[name][0]})), ''), '(blank)')"
    return f"SELECT {', '.join(KEYS)}, '{grid}' AS GRID, {val} AS GRID_VALUE{''.join(', ' + s for s in sel)} FROM {src} WHERE SEG IN {SEGS}"


def build(read, connect, safe, prefix, cfg_table, full=NAME, grain=GRAIN):
    """The report's explorer; read / connect / safe are mis_sf_table's. `grain` with MAJ_CAT = ST-MJ-GRID-REPORT (mis_st_mj_grid): the same rows,
    not added up over the maj-cats, and shares within the store x maj-cat."""
    mj, name = "MAJ_CAT" in grain, full.split(".")[-1].replace("_", "-")
    whole, part = "store x maj-cat" if mj else "store x SEG", grain[:-1]
    lock, cache, need = threading.Lock(), {"at": 0.0, "val": None}, {}
    st = {"day": None, "snap": set(), "all": set(), "tables": {}}

    def meta(refresh=False):
        with lock:
            if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
                return cache["val"]
            names = {n.split(".")[-1]: g for g, n in GRIDS.items()}
            _n, info = read("SELECT TABLE_NAME, ROW_COUNT, TO_VARCHAR(LAST_ALTERED) FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'REPORTING'"
                            f" AND TABLE_NAME IN ({', '.join(['%s'] * len(names))})", list(names))
            info = {names[r[0]]: r for r in info}
            with ThreadPoolExecutor(max_workers=3) as tp:   # side by side: 2 s instead of 19
                fd = tp.submit(read, " UNION ALL ".join(f"SELECT '{g}', MAX(SNAPSHOT_DATE) FROM {GRIDS[g]}" for g in GRIDS if g in info), [])
                fc = tp.submit(read, "SELECT TABLE_NAME, COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = 'REPORTING'"
                                     f" AND TABLE_NAME IN ({', '.join(['%s'] * len(names))}) ORDER BY ORDINAL_POSITION", list(names))
                fs = tp.submit(mrst._facts, read, mrst.SZ_NAME)
                days, cols, snap = fd.result()[1], collections.defaultdict(list), fs.result()["snap"]
                for t, c in fc.result()[1]:
                    cols[names[t]].append(c)
            days = {g: datetime.date.fromisoformat(str(d)[:10]) - datetime.timedelta(days=1) for g, d in days if d}
            day = max(days.values())
            tables = {g: _table(GRIDS[g], cols[g], safe) for g in GRIDS if g in days}
            have = set()
            for g, (_src, h) in tables.items():
                have |= h | set(mrst.own(GRIDS[g], day, h))
            st.update(day=day, snap=snap, all=have, tables=tables)
            groups, _use = catalogue(day, have, whole)
            need.clear()
            need.update({c["id"]: set(re.findall(r"\b(?:GC_|MSH_)\w+", c["sql"])) for g in groups for c in g["cols"]})
            last = max(str(r[2]) for r in info.values())
            ready = {"run_id": None, "as_of": str(day), "status": "OK", "started_at": None, "finished_at": last,
                     "rows": sum(int(r[1] or 0) for r in info.values()), "error": None, "build_id": last + "|" + ",".join(tables)}
            notes = ["GRID = the way the same sale and stock is split (" + ", ".join(tables) + "). Every grid holds all of it, so quantities and values are"
                     " blank on a total of several grids: pick one GRID to see its total."]
            notes.append("Only SEG " + " and ".join(SEGS) + ". CONTB% = share of the " + whole + ", each grid on its own: its rows add up to 100%, and a total shows 100% for each SEG (APP and GM = 200%).")
            old = [f"{g} {d:%d-%b}" for g, d in days.items() if d != day]
            if old:
                notes.append(f"Not of {day:%d-%b-%Y} yet: " + ", ".join(old) + ".")
            if len(tables) < len(GRIDS):
                notes.append("Could not be read: " + ", ".join(g for g in GRIDS if g not in tables) + ".")
            notes.append("Figures kept by maj-cat only are split over the grid's values, as in the ST-MJ reports. MRP, WEAVE and PATTERN have no budget of their own"
                         " (split by MTD sale qty); PATTERN has no STR, GP PSF and area.")
            cat = {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": KEYS + ["GRID", "GRID_VALUE"]}
            val = {"ready": ready, "latest": ready, "history": [ready], "cat": cat, "notices": notes}
            cache.update(at=time.time(), val=val)
            return val

    def stacked(use, grids=None):
        return "(" + " UNION ALL ".join(branch(g, use, st["tables"], st) for g in st["tables"] if not grids or g in grids) + ")"

    made = collections.OrderedDict()   # {a FROM: the columns it was made with}

    def source(_ready, keys=None):
        use = set().union(*(need.get(k, set()) for k in keys or []))
        text = stacked(use)
        made[text] = use
        while len(made) > 50:
            made.popitem(last=False)
        return text

    def lean(sql, params=None):
        """As DC-GRID-REPORT: the grids a filter leaves out are taken out of the query, Snowflake takes seconds to compile each."""
        grids = (dcgrid.picked(sql, params) or set()) & set(st["tables"])
        if grids:
            for text, use in list(made.items()):
                if sql.count(text) == 1:
                    return read(sql.replace(text, stacked(use, grids)), params)
        return read(sql, params)

    def wide(_src):
        """For the fast copy (mis_fast_copy): the eleven tables under each other with every column a report can show."""
        meta(True)   # of the tables as they are now
        use = set().union(*need.values())
        return stacked(use), use, set()

    day0 = datetime.date(2026, 12, 27)   # the ids are the same every month
    ids = [cid for _b, _s, cols in layout(day0) for cid, _l in cols]
    ex = eng.Explorer(
        key="st-mj-grid" if mj else "st-grid", prefix=prefix, name=name, read=read, connect=connect, meta=meta, source=source,
        source_label="REPORTING.T_ST_MJ_<grid>, stacked", levels=LEVELS, presets={"store": grain, "product": grain}, cfg_table=cfg_table,
        default_cols=ids, tile_sql={}, grain=grain, first_dims=[("ST_CD", "ST CD"), ("ST_NM", "ST NM")], search=list(LEVELS),
        detail_levels=grain, rank_sql="COUNT(*)", sort_re=r"^MS_S_MTD$", file_stem=name.replace("-", "_"))
    ex.psum_rows, ex.psum_gby = part, True
    ex.total_keys = ("GRID",)   # TOTAL is of the grid(s) picked, not of all eleven
    ex.par_count = True
    # 28-Dec-2026 (Nikhil: "taking lot of time, can we use duckdb?" - 57 s): the copy answers when it is switched on in /mis/fast-copy
    ex.source, ex.copy_wide = fast.noted(ex, source, lambda _r, _k=None: full, need), wide
    more = list(dict.fromkeys([*GRIDS.values(), *(t for n in GRIDS.values() for t, _c in mrst.sides(n))]))
    ex.fast_spec = {"src": full, "full": full, "base": full, "cols": {*KEYS, "GRID", "GRID_VALUE"}, "area": None, "more": more,
                    "order": ["ST_CD", "SEG", "GRID"], "page": (grain, part)}
    if mj:
        ex.fast_spec["count_apart"] = True   # 1.8 crore rows
    ex.read, ex.data_from = fast.reader(ex, full, lean if mj else read), fast.answered_by
    return ex
