"""DC-GRID-REPORT (28-Dec-2026, Nikhil: "like we have developed for st-mj-grid level develop one more preset based on dc-mj-grid level"):
one row per SEG x GRID x GRID VALUE of the company - the DC tables by size, colour, range segment ... under each other in ONE report, in the
MR-DC-MJ layout (mis_mrdc_mj). The DC twin of ST-GRID-REPORT (mis_st_grid), with the same rules.

/mis/sf-explorer?t=reporting.dc_grid_report - no such table exists: its FROM is a UNION ALL of REPORTING.T_DC_MJ_<grid>, each with the layout's
helper columns, so a figure here is that table's own report's.
Every grid is a full split of the SAME sale and stock, so quantities, values, gondolas and store counts are blank on a row / total of several grids.
What differs from the DC layout by maj-cat, because a row here holds many maj-cats:
    CONTB%       the row's share of its SEG over ALL grids shown (they add up to 100%); a total = 100% for each SEG in it, APP and GM = 200%
    SUB-DIV-GP   area-weighted over the row's sub-divisions (blank there); MAJ-ACH% and GP H/V STAT are worked out against it
MRP and BODY-STYLE have no budget, auto sale or PR-PO plan by their key: the maj-cat's, split by the MTD sale qty. No store table has the body style
(T_ST_MJ_PATTERN is another attribute), so its short / excess is blank.
"""
import collections
import datetime
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import mis_explorer_engine as eng
from . import mis_fast_copy as fast
from . import mis_mrdc_mj as mrdc
from . import mis_mrst_scm_tstmj as mrst

NAME = "V2RETAIL.REPORTING.DC_GRID_REPORT"   # the page's key, not a table
GRIDS = collections.OrderedDict((g, mrdc.NAME + t) for g, t in (
    ("SIZE", "_SZ"), ("CLR", "_CLR"), ("RNG-SEG", "_RNG_SEG"), ("FIT", "_FIT"), ("BODY-STYLE", "_BODY_STYLE"), ("MRP", "_MRP"),
    ("FAB-MVGR1", "_FAB_MVGR_01"), ("FAB-MVGR2", "_FAB_MVGR_02"), ("WEAVE-1", "_WEAVE_01"), ("WEAVE-2", "_WEAVE_02"), ("VENDOR", "_MERGE_VND")))
KEYS = ["SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN"]
SEGS = ("APP", "GM")   # as ST-GRID-REPORT; each its own 100% in CONTB%
GRAIN = ["SEG", "GRID", "GRID_VALUE"]
LEVELS = collections.OrderedDict([
    ("SEG", ("SEG", "SEG", None)), ("GRID", ("GRID", "GRID", None)), ("GRID_VALUE", ("GRID VALUE", "GRID_VALUE", None)),
    ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB DIV", "SUB_DIV", None)), ("MAJ_CAT", ("MJ", "MAJ_CAT", None)), ("SSN", ("SSN", "SSN", None))])
_COL = re.compile(r"\b[A-Z]+_\w+\b")
_ADDS_UP = re.compile(r"^MD_(?:\w+_GND|[BA](?:SH|EX)_N)$")   # gondolas and numbers of stores: shown with decimals, but they add up too


def catalogue(day, have, mtd_days=None):
    """(groups, the columns their SQL reads) - have = every column any of the grids' tables has or can be given."""
    area, groups, use = mrdc._rows(have)[1], collections.OrderedDict(), set()
    for _x, block, cid, label, fmt, sql, tip in mrdc._columns(have, day, mtd_days, True):
        if cid.startswith("_d_"):
            continue
        for w, a in area.items():   # GP PSF of the sub-division: of several, weighted by the row's area in each
            h = "MDH_SP_" + w
            sql = sql.replace(f"IFF(MIN(NVL(SUB_DIV, '')) = MAX(NVL(SUB_DIV, '')), MAX({h}), NULL)",
                              f"SUM({h} * {a}) / NULLIF(SUM(IFF({h} IS NULL, NULL, {a})), 0)")
        c = {"id": cid, "label": label, "fmt": fmt, "sql": sql, "tip": tip}
        if cid.startswith("MD_SPSF_"):
            c["tip"] = "GP PSF of the whole sub-division; over several it is weighted by the row's area in each"
        elif cid == "MD_HV":
            c.update(sql=sql.replace("CASE WHEN COUNT(*) > 1 THEN NULL WHEN", "CASE WHEN"), tip=tip.replace(" (blank on a total)", ""))
        elif cid.startswith("MD_CT_"):
            h = "MDH_C_" + cid[6:]
            c.update(sql=f"100 * SUM({h}) / NULLIF(PSUM({h}), 0)",   # a SEG without any of it does not count in a total
                     total_sql="NULLIF(" + " + ".join(f"MAX(IFF(SEG = '{s}' AND {h} <> 0, 100, 0))" for s in SEGS) + ", 0)",
                     tip=re.sub(r"^Share of the row in its maj-cat's (.*?) \(.*$", r"Share of the row in its SEG's \1, all grids shown together (of the maj-cats and grids picked on the left, when some are)", tip))
        if (fmt in ("v", "q") or _ADDS_UP.match(cid)) and "NULL AS" not in c["sql"]:
            c["sql"] = f"IFF(MIN(GRID) = MAX(GRID), {c['sql']}, NULL)"
        use |= {n for n in _COL.findall(c["sql"]) if n.startswith("MDH_") or n in have} - set(KEYS)
        groups.setdefault("DC-GRID " + (block.split(" / ")[0] or "GENERAL"), []).append(c)
    return [{"group": g, "cols": cs} for g, cs in groups.items()], use


def _table(name, raw, safe):
    """(FROM of a grid's table under plain column names, those names)."""
    ren = [(c, safe(c)) for c in raw if not re.match(r"^[A-Z_][A-Z0-9_]*$", c)]
    src = f"(SELECT * RENAME ({', '.join(f'{chr(34)}{a}{chr(34)} AS {b}' for a, b in ren)}) FROM {name})" if ren else name
    return src, {safe(c) for c in raw}


def branch(grid, use, st):
    """One grid of the UNION ALL with the columns `use`, under the names they have in T_DC_MJ (MDH_ = a helper of the layout)."""
    name, day = GRIDS[grid], st["day"]
    src, have = st["tables"][grid]
    al, sel, need = mrdc._alias(name, day), [], set()
    for n in sorted(use):
        e = al.get(n, n)   # the finer table's own column of it, or the helper with the maj-cat's figure split
        need |= {e} if e.startswith("MDH_") else set()
        sel.append(f"({e if e.startswith('MDH_') or e in have else 'NULL'})::{'VARCHAR' if n == 'MDH_MJ_STA' else 'FLOAT'} AS {n}")
    src = mrdc.with_helpers(src, need, have, day, name)
    val = f"NVL(NULLIF(TRIM(TO_VARCHAR({mrdc.FINE[name][0]})), ''), '(blank)')"
    return f"SELECT {', '.join(KEYS)}, '{grid}' AS GRID, {val} AS GRID_VALUE{''.join(', ' + s for s in sel)} FROM {src} WHERE SEG IN {SEGS}"


def picked(sql, params):
    """The grids a query is filtered to, or None. The engine writes a filter as one AND term: TO_VARCHAR(GRID) IN (%s, ...)."""
    hits = list(re.finditer(r"TO_VARCHAR\(GRID\) IN \((%s(?:, ?%s)*)\)", sql))
    if len(hits) != 1 or re.search(r"\bOR\b|\bNOT\b", sql[max(0, hits[0].start() - 40):hits[0].end() + 4]):
        return None
    at = sql[:hits[0].start()].count("%s")
    return set((params or [])[at:at + hits[0][1].count("%s")]) or None


def _reads(sql):
    return {n for n in _COL.findall(sql)}


def build(read, connect, safe, prefix, cfg_table):
    """The report's explorer; read / connect / safe are mis_sf_table's."""
    lock, cache, need = threading.Lock(), {"at": 0.0, "val": None}, {}
    st = {"day": None, "tables": {}}

    def meta(refresh=False):
        with lock:
            if not refresh and cache["val"] is not None and time.time() - cache["at"] < 300:
                return cache["val"]
            names = {n.split(".")[-1]: g for g, n in GRIDS.items()}
            of = f"TABLE_SCHEMA = 'REPORTING' AND TABLE_NAME IN ({', '.join(['%s'] * len(names))})"
            _n, rows = read(f"SELECT TABLE_NAME, ROW_COUNT, TO_VARCHAR(LAST_ALTERED) FROM V2RETAIL.INFORMATION_SCHEMA.TABLES WHERE {of}", list(names))
            info = {names[r[0]]: r for r in rows}
            with ThreadPoolExecutor(max_workers=3) as tp:
                fd = tp.submit(read, " UNION ALL ".join(f"SELECT '{g}', MAX(SNAPSHOT_DATE) FROM {GRIDS[g]}" for g in GRIDS if g in info), [])
                fc = tp.submit(read, f"SELECT TABLE_NAME, COLUMN_NAME FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE {of} ORDER BY ORDINAL_POSITION", list(names))
                fs = tp.submit(mrst._facts, read, mrdc.NAME)
                days, cols, facts = fd.result()[1], collections.defaultdict(list), fs.result()
                for t, c in fc.result()[1]:
                    cols[names[t]].append(c)
            days = {g: datetime.date.fromisoformat(str(d)[:10]) - datetime.timedelta(days=1) for g, d in days if d}
            day = max(days.values())
            tables = {g: _table(GRIDS[g], cols[g], safe) for g in GRIDS if g in days}
            have = set()
            for g, (_src, h) in tables.items():
                have |= h | set(mrdc._alias(GRIDS[g], day))
            groups, use = catalogue(day, have, facts["mtd_days"])
            st.update(day=day, tables=tables)
            need.clear()
            need.update({c["id"]: _reads(c["sql"]) & use for g in groups for c in g["cols"]})
            last = max(str(r[2]) for r in info.values())
            ready = {"run_id": None, "as_of": str(day), "status": "OK", "started_at": None, "finished_at": last,
                     "rows": sum(int(r[1] or 0) for r in info.values()), "error": None, "build_id": last + "|" + ",".join(tables)}
            notes = ["GRID = the way the same sale and stock is split (" + ", ".join(tables) + "). Every grid holds all of it, so quantities and values are"
                     " blank on a total of several grids: pick one GRID to see its total.",
                     "Only SEG " + " and ".join(SEGS) + ". CONTB% = share of the SEG over all grids shown: they add up to 100% together, and a total shows 100% for"
                     " each SEG (APP and GM = 200%). Pick one GRID for the share within it."]
            old = [f"{g} {d:%d-%b}" for g, d in days.items() if d != day]
            if old:
                notes.append(f"Not of {day:%d-%b-%Y} yet: " + ", ".join(old) + ".")
            if len(tables) < len(GRIDS):
                notes.append("Could not be read: " + ", ".join(g for g in GRIDS if g not in tables) + ".")
            notes.append("Figures kept by maj-cat only are split over the grid's values, as in the DC-MJ reports. MRP, BODY-STYLE and WEAVE have no budget of their own"
                         " (split by MTD sale qty); BODY-STYLE has no short / excess by store.")
            late = mrdc.notice(facts["day"], facts["mtd_days"])
            cat = {"groups": groups, "byId": {c["id"]: c for g in groups for c in g["cols"]}, "cols": KEYS + ["GRID", "GRID_VALUE"]}
            val = {"ready": ready, "latest": ready, "history": [ready], "cat": cat, "notices": notes + ([late] if late else [])}
            cache.update(at=time.time(), val=val)
            return val

    def stacked(use, grids=None):
        return "(" + " UNION ALL ".join(branch(g, use, st) for g in st["tables"] if not grids or g in grids) + ")"

    made = collections.OrderedDict()   # {a FROM: the columns it was made with}

    def source(_ready, keys=None):
        use = set().union(*(need.get(k, set()) for k in keys or []))
        text = stacked(use)
        made[text] = use
        while len(made) > 50:
            made.popitem(last=False)
        return text

    def lean(sql, params=None):
        """Snowflake takes 6 - 8 s to compile EACH grid: those a filter leaves out are taken out of the query."""
        grids = (picked(sql, params) or set()) & set(st["tables"])
        if grids:
            for text, use in list(made.items()):
                if sql.count(text) == 1:
                    return read(sql.replace(text, stacked(use, grids)), params)
        return read(sql, params)

    def wide(_src):
        """For the fast copy: every column a report can show, and which of them are the PR/PO and purchase plan's."""
        meta(True)   # of the tables as they are now
        use, plan = set().union(*need.values()), set()
        for g, (_s, have) in st["tables"].items():
            plan |= {h for h, (_e, j) in mrdc._exprs(have, st["day"], GRIDS[g]).items() if j == "pp"}
        return stacked(use), use, plan & use

    ids = [c[2] for c in mrdc._columns(set(), datetime.date(2026, 12, 27), None, True) if not c[2].startswith("_d_")]   # the same every month
    ex = eng.Explorer(
        key="dc-grid", prefix=prefix, name="DC-GRID-REPORT", read=read, connect=connect, meta=meta, source=source,
        source_label="REPORTING.T_DC_MJ_<grid>, stacked", levels=LEVELS, presets={"store": GRAIN, "product": GRAIN}, cfg_table=cfg_table,
        default_cols=ids, tile_sql={}, grain=GRAIN, first_dims=[("SEG", "SEG")], search=list(LEVELS),
        detail_levels=GRAIN, rank_sql="COUNT(*)", sort_re=r"^MD_S_MTD_V$", file_stem="DC_GRID_REPORT")
    ex.psum_rows, ex.psum_gby = ["SEG"], True
    ex.total_keys = ("GRID",)   # TOTAL is of the grid(s) picked, not of all eleven
    ex.par_count = True
    ex.source, ex.copy_wide = fast.noted(ex, source, lambda _r, _k=None: NAME, need), wide
    more = list(dict.fromkeys([*GRIDS.values(), *(t for n in GRIDS.values() for t in mrdc.copy_tables(n))]))
    ex.fast_spec = {"src": NAME, "full": NAME, "base": NAME, "cols": {*KEYS, "GRID", "GRID_VALUE"}, "area": None, "more": more,
                    "plan": mrdc.PLAN_TABLES, "order": GRAIN, "page": (GRAIN, ["SEG"])}
    ex.read, ex.data_from = fast.reader(ex, NAME, lean), fast.answered_by
    return ex
