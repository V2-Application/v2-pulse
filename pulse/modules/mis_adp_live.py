"""AUTO DISPLAY LIVE PLAN (17-Dec-2026, user: "add report under display folder, name AUTO DISPLAY LIVE PLAN, snowflake view
V2RETAIL.AKS_GOLD.GLD_ADP_LIVE"): the columns of the Planning explorer pln-adp-live (mis_pln_explorers, VIEWS["adp-live"]).

The source is DFS's table of APPROVED Auto Display Plans (Planning > Auto Display Plan Live; sale-plan planning-service db/adpLive.js):
one copy per plan month, store x maj-cat, replaced when another save of the month is accepted. DFS ADDS COLUMNS to it as plans
need them and keeps the older plans' columns (empty), so nothing is listed here by hand: the columns are read from the table, only
those with a value are offered, in the order and under the heading bands of the newest plan's own layout (AKS_OPS.ADP_SAVE_LOG).
A reference band is stored by position (REF-1, REF-2 ...); its name ("FEB-26 LYSP") is REF_n_LABEL.

A row shows the table's own value. Totals follow DFS's "Group by" (autoDisplayPlan.js groupSpec), column by column:
  fixtures, quantities, values   added up; MAX FIX columns without the 9999 "no rule" placeholder
  floor / store values           once per floor / store (they repeat on every maj-cat row of it)
  GM V%, GP PSF, SM-ST GR/DGR %  worked out again from their parts
  Cont%                          share of the row above
  St Flr GP PSF, ACH%            from the whole floors in the group
  prices                         weighted by the planned stock; densities and other rates by FINAL FIX WITH INC (PUR) when the plan
                                 has it, else the plain average (as DFS does)
  FINAL GR/D-GR %                single rows only
The columns are read by position (x.$n): their names hold % signs, which the connector would take for parameters."""
import json
import re

SRC = "V2RETAIL.AKS_GOLD.GLD_ADP_LIVE"
LOG = "V2RETAIL.AKS_OPS.ADP_SAVE_LOG"
META = {"PLAN_MONTH", "MONTH_ID", "SAVE_ID", "SOURCE_TABLE", "SOURCE_PLAN_MONTH", "WITH_FLOOR", "APPROVED_BY", "APPROVED_AT", "LIVE_AT"}
FLOOR = {"INSTALLED_FIX", "FL_AREA", "FLR BLNC PUR", "ST-FLR BAL", "ST-FLR BAL P1", "STORE_FLOOR_BALANCE", "MIN FIX @ FLR",
         "FLR FIX-DIFF", "FLR BLNC P1", "FLR BLNC P2", "FLR BLNC P3", "ST FLR BAL"}
STORE = {"ST_AREA", "ST_TTL_FIX", "NEW_FIX_ST", "OLD_FIX_ST"}
NO_RULE = {"MAX_FIX", "REV_MAX_FIX_1", "REV_MAX_FIX_2", "MAX FIX REV"}          # 9999 = no min-max rule
RATE = {"ACP", "ASP", "DENSITY_7FT", "BOOK_FOLD_DENSITY", "FINAL DENSITY", "PER FIX STK-PSF", "ACC_DENSITY", "BGT STR P1", "BGT STR PUR", "APF"}
W_FIX, W_QTY = ("FINAL FIX WITH INC (PUR)",), ("FINAL DISP QTY", "BGT STK-Q")
SM_GR, SM_TY, SM_LY = "SM-ST GR/DGR %", "SM-ST TY SALE V", "SM-ST LY SALE V"
# the text columns a level / row column of the report is built on (mis_pln_explorers VIEWS["adp-live"]): always there, NULL if DFS drops one
TEXT = ("ST_CD", "ST_NM", "ST_OP_DATE", "FL", "STAT", "STATE", "SEG", "MODEL_STATUS", "DIV", "REV DIV", "SUB_DIV", "REV SUB-DIV", "MAJ_CAT",
        "SSN", "MAJ_CAT_ST", "BOOK_FOLD_CAT", "HIGH_ROI_CAT", "DIMAPUR_MODEL_ST", "APPROVED_BY")
NUMERIC = {"FLOAT", "NUMBER"}
TILE = "FINAL AUTO FIX (ROUND OFF)"
# the store / product / text columns in DFS's layout -> the report's row columns
DIMS = {"PLAN_DT": ("_d_MONTH_DATE", "_d_MONTH_YEAR")}
DIMS.update({c: ("_d_" + re.sub(r"[^A-Z0-9]+", "_", c),) for c in (
    "ST_CD", "ST_NM", "ST_OP_DATE", "FL", "STAT", "STATE", "SEG", "DIV", "REV DIV", "SUB_DIV", "REV SUB-DIV", "MAJ_CAT", "SSN",
    "MAJ_CAT_ST", "BOOK_FOLD_CAT", "HIGH_ROI_CAT", "DIMAPUR_MODEL_ST")})
HIER = [{"band": "PART_A ST-HIRY", "cols": ["PLAN_DT", "ST_CD", "ST_NM", "ST_OP_DATE", "FL", "STAT", "STATE"]},
        {"band": "PART_B PRODUCT HIRY", "cols": ["SEG", "DIV", "REV DIV", "SUB_DIV", "REV SUB-DIV", "MAJ_CAT", "SSN"]}]
# 17-Dec-2026 (user's picture of the DFS Excel: "group ungroup like this please do it for me"): the columns that stay when the groups
# are closed; every other one folds under the [+] of the next open column. The same four stay in each REF block.
OPEN = {"ST_NM", "FL", "REV SUB-DIV", "MAJ_CAT", "SSN", "INSTALLED_FIX", "NAT MODEL", "REV_MAX_FIX_1", "REV_MAX_FIX_2",
        "STORE_FINAL_ROFF_MODEL", "SM-ST LY SALE V", "SM-ST TY SALE V", "FINAL GR/D-GR %", "FINAL AUTO ALGO", "FINAL AUTO FIX (ROUND OFF)",
        "ST FLR BAL", "BGT STK-Q", "BGT STK-V"}
WIDTHS = {"_d_ST_NM": 64, "_d_FL": 34, "_d_REV_SUB_DIV": 52, "_d_MAJ_CAT": 112, "_d_SSN": 34}   # px, narrow as in the template
OPEN_REF = {"SALE V (AVG)", "FIX", "FLR GP PSF ACH%", "INITIAL ALGO (AUTOFIX)"}
# the names DFS's own Excel gives these columns (autoDisplayPlan.js SAVED_SUMMARY_COLS; NAT NEW MODEL / NAT MODEL are crossed there)
HEAD = {"PLAN_DT": "Plan month", "ST_CD": "Store", "ST_NM": "Store Name", "ST_OP_DATE": "Opening Date", "FL": "Floor", "STAT": "Stat",
        "STATE": "State", "SEG": "SEG", "DIV": "DIV", "SUB_DIV": "Sub Div", "MAJ_CAT": "Category", "SSN": "Season",
        "INSTALLED_FIX": "Installed Fix", "FL_AREA": "FL Area", "ST_AREA": "ST Area", "ST_TTL_FIX": "ST TTL Fix", "MIN_FIX": "Min Fix",
        "MAX_FIX": "Max Fix", "NAT_MODEL_VAL": "INPUT NAT MODEL", "REV_MIN_FIX_1": "REV MIN-FIX 1", "REV_MAX_FIX_1": "REV MAX-FIX 1",
        "REV_MIN_FIX_2": "REV MIN-FIX 2", "REV_MAX_FIX_2": "REV MAX-FIX 2", "NAT NEW MODEL": "NAT MODEL", "NAT MODEL": "FINAL NAT MODEL",
        "DENSITY_7FT": "Density 7ft", "ACC_DENSITY": "ACC Density", "MAJ_CAT_ST": "MAJ CAT ST", "DIMAPUR_MODEL_ST": "Dimapur Model ST",
        "HIGH_ROI_CAT": "High ROI Cat", "BOOK_FOLD_CAT": "Book Fold Cat", "STORE_DIV_MODEL": "ST-FLR FIX",
        "STORE_MIN_MAX_MODEL": "NAT MODEL INT FIX-1", "STORE_FINAL_ROFF_MODEL": "ST-NAT MODEL", "STORE_FLOOR_BALANCE": "ST FLR BLNC"}
_BIG = "1000000000000"                                   # 10^12: above any floor / store value

OWN = ("ZONE", "REG", "CLUSTER", "RDC_CD", "RDC_NM", "ST_TYP", "ST_STAT", "OLD_NEW", "MONTH_YEAR", "MONTH_DATE", "APPROVED_AT", "FLR_K", "STR_K")


def cid(c):
    """A plain SQL name for a DFS column: 'REF-1 GM V%' -> REF_1_GM_V_PCT."""
    return re.sub(r"[^A-Z0-9]+", "_", c.upper().replace("%", " PCT ").replace("&", " AND ").replace("@", " AT ")).strip("_")


def names(cols, types):
    """{DFS column: its plain name}, for the columns the report uses: the TEXT ones and every number. Two that would share a name
    (BOOK_FOLD_DENSITY / BOOK-FOLD DENSITY) get one each: the second is numbered."""
    out, used = {}, set(OWN) | {cid(c) for c in TEXT}
    for c in cols:
        if c in TEXT:
            out[c] = cid(c)
        elif c == "MONTH_ID" or (types[c] in NUMERIC and c not in META):
            n, i = cid(c), 2
            while n in used:
                n, i = f"{cid(c)}_{i}", i + 1
            used.add(n)
            out[c] = n
    return out


def _fmt(c):
    u = c.upper()
    if "%" in u:
        return "p"
    if re.search(r"(STK Q|STK-Q|DISP-Q|QTY)", u):
        return "q"
    return "d"                                           # fixtures, rates and rupees: as DFS shows them


def measure(c, have):
    """(group SQL, format) of one number column; have: {upper-case name: plain name} of the columns that hold a value."""
    u, x = c.upper(), have[c.upper()]
    pct = "%" in u
    k = " * 100" if pct else ""

    def own(calc):                                       # one table row: its own stored value; more: the calculation
        return f"IFF(COUNT(*) = 1, MAX({x}), {calc}){k}"

    def part(name):
        return have.get(name.upper())

    def mean(w):
        w = next((part(n) for n in w if part(n)), None)
        plain = f"AVG({x})"
        return own(f"COALESCE(SUM({x} * {w}) / NULLIF(SUM(IFF({x} IS NULL, 0, {w})), 0), {plain})" if w else plain), _fmt(c)

    if u in FLOOR or u in STORE:                         # once per floor / store
        key = "FLR_K" if u in FLOOR else "STR_K"
        return once(x, key), _fmt(c)
    if u in NO_RULE:
        return f"SUM(IFF({x} >= 9999, 0, {x}))", _fmt(c)
    if u == SM_GR and part(SM_TY) and part(SM_LY):
        return own(f"(SUM({part(SM_TY)}) - SUM({part(SM_LY)})) / NULLIF(SUM({part(SM_LY)}), 0)"), "p"
    if u == "FINAL GR/D-GR %":
        return f"IFF(COUNT(*) = 1, MAX({x}), NULL) * 100", "p"
    m = re.match(r"(REF-\d+) (.*)$", u)
    if m:
        ref, tail = m.groups()
        gm, sale, area = part(f"{ref} GM V (avg)"), part(f"{ref} Sale V (avg)"), part(f"{ref} Rev Area")
        rk = cid(ref)
        flr = f"{once(f'{rk}_FGM', 'FLR_K')} / NULLIF({once(f'{rk}_FAR', 'FLR_K')}, 0)"
        base = {"FIX CONT%": "Fix", "SALE CONT%": "Sale V (avg)", "AUTOFIX CONT%": "Algo(FIN) (AutoFix)"}.get(tail)
        if base and part(f"{ref} {base}"):
            b = part(f"{ref} {base}")
            return own(f"SUM({b}) / NULLIF(PSUM({b}), 0)"), "p"
        if tail == "GM V%" and gm and sale:
            return own(f"SUM({gm}) / NULLIF(SUM({sale}), 0)"), "p"
        if tail == "REF GM V%" and sale:
            return mean((f"{ref} Sale V (avg)",))
        if gm and area and tail == "GP PSF":
            return own(f"SUM({gm}) / NULLIF(SUM({area}), 0)"), "d"
        if gm and area and tail == "ST FLR GP PSF":
            return own(flr), "d"
        if gm and area and tail == "FLR GP PSF ACH%":
            mn = part("MIN FLR-PSF ACH%")
            floor = f"GREATEST(3, COALESCE(({flr}) * {f'AVG({mn})' if mn else '1'}, 3))"
            return own(f"SUM({gm}) / NULLIF(SUM({area}), 0) / {floor}"), "p"
    if u in ("ACP", "ASP"):
        return mean(W_QTY)
    if pct or u in RATE or "PSF" in u or "DENSITY" in u:
        return mean(W_FIX)
    return f"SUM({x})", _fmt(c)


def once(x, key):
    """SUM of x with every floor / store (key) counted once, however many of its rows are in the group."""
    n = f"ROUND({x}, 6)::NUMBER(38,6)"
    return f"(SUM(DISTINCT {key} * {_BIG} + {n}) - SUM(DISTINCT IFF({x} IS NULL, NULL, {key} * {_BIG})))::FLOAT"


def source(cols, types, refs, name):
    """The query the explorer reads: every DFS column under its plain name, the store hierarchy, the month as a date, and the keys
    and whole-floor sums the totals need."""
    pos = {c: i + 1 for i, c in enumerate(cols)}
    out = []
    for c, n in name.items():
        x = f"x.${pos[c]}"
        if types[c] == "BOOLEAN":
            x = f"IFF({x}, 'YES', 'NO')"
        elif types[c] == "DATE":
            x = f"TO_VARCHAR({x}, 'YYYY-MM-DD')"
        out.append(f"{x} AS {n}")
    out.append(f"x.${pos['APPROVED_AT']} AS APPROVED_AT")
    out += [f"NULL::VARCHAR AS {cid(c)}" for c in TEXT if c not in pos]
    st, fl = f"x.${pos['ST_CD']}", f"x.${pos['FL']}"
    mon = f"x.${pos['MONTH_ID']}"
    flw = f"OVER (PARTITION BY {mon}, {st}, {fl})"
    for r in refs:
        for tag, tail in (("FGM", "GM V (avg)"), ("FAR", "Rev Area")):
            c = next((c for c in cols if c.upper() == f"{r} {tail}".upper()), None)
            out.append((f"SUM(x.${pos[c]}) {flw}" if c else "NULL::FLOAT") + f" AS {cid(r)}_{tag}")
    return (f"(SELECT COALESCE(sm.ZONE, IFF(ds.DS_STATUS = 'UPC', 'UPCOMING STORES', 'NOT IN STORE MASTER')) AS ZONE,"
            f" COALESCE(sm.REG, IFF(ds.DS_STATUS = 'UPC', 'UPCOMING STORES', 'NOT IN STORE MASTER')) AS REG, ds.CLUSTER, sm.RDC_CD,"
            f" sm.RDC_NM, sm.ST_TYP, sm.ST_STAT, sm.OLD_NEW, x.${pos['PLAN_MONTH']} AS MONTH_YEAR,"
            f" TO_DATE({mon}::VARCHAR || '01', 'YYYYMMDD') AS MONTH_DATE,"
            f" DENSE_RANK() OVER (ORDER BY {mon}, {st}, {fl}) AS FLR_K, DENSE_RANK() OVER (ORDER BY {mon}, {st}) AS STR_K,"
            f" {', '.join(out)} FROM {SRC} x"
            f" LEFT JOIN (SELECT TRIM(ST_CD) AS K, ZONE, REG, RDC_CD, RDC_NM, ST_TYP, ST_STAT, OLD_NEW FROM V2RETAIL.SILVER.VW_MIS_STORE_MASTER"
            f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1) sm ON sm.K = TRIM({st})"
            f" LEFT JOIN (SELECT TRIM(ST_CD) AS K, CLUSTER, STATUS AS DS_STATUS FROM V2RETAIL.AKS_SILVER.SLV_DIM_STORE"
            f" QUALIFY ROW_NUMBER() OVER (PARTITION BY TRIM(ST_CD) ORDER BY 1) = 1) ds ON ds.K = TRIM({st}))")


def bands(layout, cols, labels):
    """[(heading, [live column])] of a plan's saved layout, its reference columns renamed to REF-n (adpLive.js mapColumns)."""
    real, out = {c.upper(): c for c in cols}, []
    for b in layout or []:
        name = str(b.get("band") or "").strip()
        r = re.match(r"(REF-\d+)\s+(.*)$", name, re.I)
        got = []
        for c in map(str, b.get("cols") or []):
            if r:
                lab = r.group(2).strip()
                c = f"{r.group(1)} {c[len(lab):].strip() if c.startswith(lab) else c}"
            if c.upper() in real:
                got.append(real[c.upper()])
        if r and labels.get(r.group(1).upper()):
            name = f"{r.group(1)} {labels[r.group(1).upper()]}"
        if got:
            out.append((name, got))
    seen = {c for _n, g in out for c in g}
    rest = {}
    for c in cols:                                       # columns no layout names (an older plan's, or no layout at all)
        if c not in seen:
            m = re.match(r"REF-\d+", c)
            n = f"{m[0]} {labels.get(m[0]) or ''}".strip() if m else "OTHER COLUMNS"
            rest.setdefault(n, []).append(c)
    return out + list(rest.items())


def is_open(c):
    """Does the column stay on screen when the groups are closed (Excel level 1)?"""
    m = re.match(r"REF-\d+ (.*)$", c.upper())
    return m[1] in OPEN_REF if m else c in OPEN


def build(read):
    """{cols, n, asof, months, cat, from, groups}: the report as the table is now (mis_pln_explorers keeps it five minutes)."""
    schema, table = SRC.split(".")[1:]
    _n, rows = read("SELECT COLUMN_NAME, DATA_TYPE FROM V2RETAIL.INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s"
                    " ORDER BY ORDINAL_POSITION", [schema, table])
    types = dict(rows)
    cols = [r[0] for r in rows]
    if not cols:
        raise RuntimeError(f"{SRC} cannot be read")
    ix = {c: i + 1 for i, c in enumerate(cols)}
    refs = [f"REF-{i}" for i in range(1, 10) if any(c.startswith(f"REF-{i} ") for c in cols)]
    labs = [(r, f"REF_{r[4:]}_LABEL") for r in refs]
    sel = [f"COUNT(x.${ix[c]})" for c in cols]
    sel += ["COUNT(*)", f"MAX(x.${ix['APPROVED_AT']})", f"MAX_BY(x.${ix['SAVE_ID']}, x.${ix['APPROVED_AT']})",
            f"ARRAY_TO_STRING(ARRAY_AGG(DISTINCT x.${ix['MONTH_ID']}), ',')"]
    # the months can compare with different periods: the heading then names each ("FEB-26 LYSP / MAR-26 LYSP")
    sel += [f"LISTAGG(DISTINCT x.${ix[l]}, ' / ') WITHIN GROUP (ORDER BY x.${ix[l]})" if l in ix else "NULL" for _r, l in labs]
    _n, rows = read(f"SELECT {', '.join(sel)} FROM {SRC} x")
    r = rows[0]
    n, asof, save, months = r[len(cols):len(cols) + 4]
    cnt = dict(zip(cols, r))
    labels = {k: v for (k, _l), v in zip(labs, r[len(cols) + 4:]) if v}
    nums = [c for c, v in zip(cols, r) if types[c] in NUMERIC and c not in META and (v or not n)]
    layout = None
    if save is not None:
        try:
            _n, lr = read(f"SELECT LAYOUT_JSON FROM {LOG} WHERE ID = %s", [int(save)])
            layout = json.loads(lr[0][0]) if lr and lr[0][0] else None
        except Exception as e:  # noqa: BLE001 - only the order and headings come from it
            print(f"AUTO DISPLAY LIVE PLAN: layout of save {save} not read ({str(e)[:160]})", flush=True)
    name = names(cols, types)
    have = {c.upper(): name[c] for c in nums}
    groups, heads, outline = [], [], {}
    for band, cs in bands(layout or HIER, [c for c in DIMS if c not in cols or cnt[c] or not n] + nums, labels):
        items, ids = [], []
        for c in cs:
            ids += DIMS.get(c) or ["G__" + name[c]]
            if not is_open(c):
                outline.update({k: 1 for k in ids[-len(DIMS.get(c) or [0]):]})
            if c in DIMS:
                continue
            sql, fmt = measure(c, have)
            items.append({"id": "G__" + name[c], "label": HEAD.get(c, c), "src": c, "fmt": fmt, "sql": sql})
        if items:
            groups.append({"group": band, "cols": items})
        heads.append({"name": band, "cols": ids})
    alias = list(OWN[:-2]) + ["MONTH_ID"] + [cid(c) for c in TEXT] + [name[c] for c in nums]
    return {"cols": alias, "n": int(n or 0), "asof": asof, "months": sorted(int(m) for m in str(months or "").split(",") if m),
            "cat": {"groups": groups, "byId": {i["id"]: i for g in groups for i in g["cols"]}, "cols": alias},
            "from": source(cols, types, refs, name), "heads": heads, "outline": outline}


def layout_config(ex, vmeta):
    """Until a MIS admin saves a column set, the report opens as DFS's Excel shows the plan: every column with a value, in DFS's order,
    under DFS's names and heading bands, the detail columns folded under [+] (OPEN). Freezing is left to the viewer (user, 17-Dec-2026)."""
    base = ex.config
    dim_names = {"_d_MONTH_DATE": "Plan Date", "_d_MONTH_YEAR": "Plan Month"}
    dim_names.update({DIMS[c][0]: HEAD.get(c, c) for c in DIMS if c != "PLAN_DT"})

    def config(refresh=False):
        own = base(refresh)
        own = dict(own, labels=dict(dim_names, **(own.get("labels") or {})))
        saved = own.get("updated_at") is not None or own.get("updated_by") is not None
        was = own.get("layout") or {}
        # a saved layout with neither an order nor groups holds only column widths (saved on 17-Dec-2026 before the groups
        # existed): the widths are kept, the rest is DFS's. Any save from the page since then carries the order.
        try:
            m = vmeta()
        except Exception:  # noqa: BLE001 - the page reports the source's error itself
            return own
        if saved and (was.get("order") or was.get("outline")):
            return with_new(own, was, m)
        order = [c for h in m["heads"] for c in h["cols"]]
        lay = dict(was, order=order, widths=dict(WIDTHS, **(was.get("widths") or {})), outline=dict(m["outline"]),
                   groups=[dict(h, cols=list(h["cols"])) for h in m["heads"]])
        return dict(own, cols=own["cols"] if saved else [c for c in order if not c.startswith("_d_")], layout=lay)
    ex.config = config


def with_new(own, was, m):
    """A saved layout + the number columns DFS added since (17-Dec-2026, user: "yes please" to showing new columns such as REF-3 by
    themselves): a column is new when the saved order does not know it - the page keeps every column it ever had in the order, also
    one an admin took off the report, so that one stays off. New columns stand after their neighbour in DFS's order, under their DFS
    heading (made when the heading is new), folded under [+] as the template folds (OPEN / OPEN_REF)."""
    seq = [c for h in m["heads"] for c in h["cols"]]
    known = set(was.get("order") or []) | set(own.get("cols") or [])
    new = [c for c in seq if not c.startswith("_d_") and c not in known]
    if not new:
        return regroup(own, m)

    def place(lst):
        out = list(lst)
        for c in new:
            if c in out:
                continue
            i = seq.index(c)
            prev = next((seq[j] for j in range(i - 1, -1, -1) if seq[j] in out), None)
            out.insert(out.index(prev) + 1 if prev else len(out), c)
        return out
    groups = [dict(g, cols=list(g.get("cols") or [])) for g in was.get("groups") or []]
    for h in m["heads"]:
        add = [c for c in h["cols"] if c in new]
        if not add:
            continue
        g = next((x for x in groups if x.get("name") == h["name"]), None)
        if g is None:                                    # a new heading: after the heading its first column follows
            prev = [x for x in seq[:seq.index(add[0])] if x in known]
            at = max((i for i, x in enumerate(groups) if prev and prev[-1] in x["cols"]), default=len(groups) - 1) + 1
            groups.insert(at, {"name": h["name"], "cols": add})
        else:
            g["cols"] = place(g["cols"] + [c for c in add if c not in g["cols"]])
            g["cols"] = [c for c in seq if c in g["cols"]] + [c for c in g["cols"] if c not in seq]
    outline = dict(was.get("outline") or {})
    outline.update({c: 1 for c in new if m["outline"].get(c)})
    lay = dict(was, order=place(was.get("order") or []), groups=groups, outline=outline)
    return regroup(dict(own, cols=place(own.get("cols") or []), layout=lay), m)


def regroup(own, m):
    """DFS RESHUFFLES A HEADING (21-Dec-2026, Nikhil: "I have changed the gap columns in DFS, change V2Pulse accordingly"): DFS
    dropped GAP VS STORE BGT FIX (4 of its 8 columns went) and made GAPS (6 columns: 2 new + the 4 QTY gaps from the old one).
    A saved layout kept the old heading. Now a DFS heading the saved layout does not have takes its columns over from a saved
    heading that is no longer DFS's AND holds columns DFS no longer has - the mark of DFS changing it, not of an admin's own
    heading (an admin's renamed heading keeps its columns: DFS still has all of them). Its columns stand together in DFS's
    order where the first of them stood; a heading left with only dropped columns goes."""
    lay = own.get("layout") or {}
    groups = [dict(g, cols=list(g.get("cols") or [])) for g in lay.get("groups") or []]
    seq = [c for h in m["heads"] for c in h["cols"]]
    live, dfs_names = set(seq), {h["name"] for h in m["heads"]}
    order, cols, moved = list(lay.get("order") or []), list(own.get("cols") or []), False
    for h in m["heads"]:
        take = [c for c in h["cols"] if not c.startswith("_d_")]
        src = [g for g in groups if g.get("name") not in dfs_names and set(g["cols"]) & set(take) and set(g["cols"]) - live]
        if not src:
            continue
        moved = True
        before = seq[:seq.index(take[0])]                # DFS's columns before this heading: it stands after the last of them
        for g in groups:
            g["cols"] = [c for c in g["cols"] if c not in take]
        groups = [g for g in groups if g.get("name") != h["name"]]
        at = max((i for i, g in enumerate(groups) if set(g["cols"]) & set(before)), default=-1) + 1
        groups.insert(at, {"name": h["name"], "cols": take})

        def together(lst):
            if not any(c in lst for c in take):
                return lst
            rest = [c for c in lst if c not in take]
            j = max((k for k, c in enumerate(rest) if c in before), default=-1) + 1
            return rest[:j] + [c for c in take if c in lst] + rest[j:]
        order = together(order)
        cols = together(cols)
    if not moved:
        return own
    groups = [g for g in groups if set(g["cols"]) & (live | {c for c in g["cols"] if c.startswith("_d_")})]
    return dict(own, cols=cols, layout=dict(lay, order=order, groups=groups))
