"""PLANOGRAM - NATIONAL MODEL as a MIS Excel grid (24-Dec-2026, V65022: "I want this report should be in excel format like we did
it in CURRENT MRST reports"): the master planogram2-nat-model (/masters/view/planogram2-nat-model, planogram2_reports.py) on the
explorer page CURRENT MRST DISPLAY GAP uses - heading bands over the columns, frozen MAJ CAT, Excel filter row, column outline
(1 2 / - group bar), column / row selection, admin layout save and Excel download. Page /mis/plng-nat-model.

DATA: PULSE.V_PLNG2_NAT_MODEL (the same live view the master reads - the DFS Planogram > National Model upload, sheet
03-NATIONAL-MODEL, rows of the latest batch; nothing built or scheduled). One grid row = one row of the sheet (EXCEL_ROW, one
MAJ CAT), in the sheet's order. Columns and headings = planogram2_reports.NM_ALL: a heading "ACC DENSITY / NORMAL / I-ROD" is
band ACC DENSITY over column NORMAL I-ROD; columns without a band of their own sit under PRODUCT / DISPLAY / FIXTURE / HARD TAG.
TOTAL / SUB TOTAL: counts, fixtures, BOM and DISP-STK-QTY are summed; densities, layers and IG figures are averaged (a sum of
densities means nothing).

LIBRARY: Planning (MERCH) > PLANNOGRAM & DPN: the card "PLANOGRAM — NATIONAL MODEL" opens this page (seed() below, from
sopchk.seed) in place of the master's card (planogram2_reports.XL_REPLACED keeps the master defined, not filed). Not on a local
run with PULSE_SKIP_DEPLOY_FOLDERS=1 - the live library changes when the deployed server, which has the page, starts."""
import collections
import os
import re
import time

from .mis_explorer_engine import Explorer, make_reader
from .planogram2_reports import NM_ALL, NM_TEXT, TREE, FOLDER

SCH = "V2RETAIL.PULSE"
VIEW_ = f"{SCH}.V_PLNG2_NAT_MODEL"
PAGE, API, KEY = "/mis/plng-nat-model", "/api/v1/mis/plng-nat-model", "plngnm"
MASTER = "planogram2-nat-model"
CODE = "planogram2-nat-model-xl"
TITLE = "PLANOGRAM — NATIONAL MODEL"
_read, _connect = make_reader("mis-plng-nat-model")

# the band of a column whose sheet heading has none ("SEG", "LAYER" ...)
OWN_BAND = {**{c: "PRODUCT" for c in ("SEG", "DIV", "SUB_DIV", "MAJ_CAT", "SSN", "MJ_STAT", "CURRENT_STATUS", "STATUS", "HL_OLD",
                                       "HL_NEW", "COMBI", "BOOKFOLD_OLD_NEW")},
            "LAYER": "DISPLAY", "FLOOR_7FT": "DISPLAY", "BGT_FIX": "FIXTURE", "DISP_STK_QTY": "FIXTURE",
            "HARD_TAG_APPLICABLE": "HARD TAG", "HARD_TAG": "HARD TAG"}
# averaged on the TOTAL / SUB TOTAL rows (a sum of densities, layers or IG figures means nothing); everything else numeric is summed
AVG_RE = re.compile(r"^(DEN_|LAYER_|PINS_|IG_|FINAL_|LAYER$)")
FROZEN = "_d_MAJ_CAT"
YELLOW = {"_d_MAJ_CAT", "m_BGT_FIX", "m_DISP_STK_QTY"}           # key columns, yellow headings as on the MRST reports
OUTLINE = ["_d_HL_OLD", "_d_BOOKFOLD_OLD_NEW", "_d_HANG_LAYER_2", "_d_REG_HANGER_ART_NO"]   # the 1 2 / - group bar's folds

HEAD = {"al": "c", "bg": "#DDEBF7", "fc": "#000000", "b": 1, "wr": 1}
HEAD_Y = dict(HEAD, bg="#FFFF00")
CELL = {"bg": "#FFFFFF", "fc": "#000000", "al": "c"}
LEFT = re.compile(r"(_NM|COMBI|MAJ_CAT|CURRENT_STATUS)$")


def _split(col, label):
    """Sheet heading -> (band, column name): 'ACC DENSITY / NORMAL / I-ROD' -> ('ACC DENSITY', 'NORMAL I-ROD')."""
    parts = [p.strip() for p in label.split(" / ")]
    if len(parts) > 1:
        return parts[0], " ".join(parts[1:])
    return OWN_BAND.get(col, "PRODUCT"), label


# ("d", column, name, band) text; ("m", id, column, name, band, sql) number - in the sheet's order
ITEMS = []
for _c, _l in NM_ALL:
    _b, _n = _split(_c, _l)
    if _c in NM_TEXT:
        ITEMS.append(("d", _c, _n, _b))
    else:
        ITEMS.append(("m", "m_" + _c, _c, _n, _b, ("ROUND(AVG(%s), 2)" if AVG_RE.match(_c) else "SUM(%s)") % _c))
DIMS = [(x[1], x[2]) for x in ITEMS if x[0] == "d"]
MEAS = [{"id": x[1], "col": x[2], "label": x[3], "kind": "measure", "fmt": "q", "qty": False, "sql": x[5], "band": x[4], "shown": True}
        for x in ITEMS if x[0] == "m"]
LEVELS = collections.OrderedDict([
    ("SEG", ("SEG", "SEG", None)), ("DIV", ("DIV", "DIV", None)), ("SUB_DIV", ("SUB-DIV", "SUB_DIV", None)),
    ("MAJ_CAT", ("MAJ CAT", "MAJ_CAT", None)), ("SSN", ("SSN", "SSN", None)), ("STATUS", ("STATUS", "STATUS", None)),
    ("HL", ("HL-NEW", "HL_NEW", None))])
_CACHE = {"at": 0.0, "val": None}


def _catalogue():
    groups = collections.OrderedDict()
    for m in MEAS:
        groups.setdefault(m["band"], []).append({"id": m["id"], "label": m["label"], "fmt": m["fmt"], "sql": m["sql"]})
    gl = [{"group": g, "cols": cs} for g, cs in groups.items()]
    cols = sorted({m["col"] for m in MEAS} | {c for c, _l in DIMS} | {"EXCEL_ROW"})
    return {"groups": gl, "byId": {c["id"]: c for g in gl for c in g["cols"]}, "cols": cols}


def _meta(refresh=False):
    if not refresh and _CACHE["val"] is not None and time.time() - _CACHE["at"] < 300:
        return _CACHE["val"]
    _n, rows = _read(f"SELECT COUNT(*), COUNT(DISTINCT MAJ_CAT), CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::DATE FROM {VIEW_}")
    n, nm, td = rows[0] if rows else (0, 0, None)
    td = str(td or "")[:10]
    ready = {"run_id": td, "as_of": td, "status": "OK", "started_at": None, "finished_at": None, "rows": int(n or 0),
             "requested_by": None, "build_id": f"{td}:{int(n or 0)}:{int(nm or 0)}"}
    note = ("PLANOGRAM - NATIONAL MODEL: DFS Planogram > National Model (sheet 03-NATIONAL-MODEL), the latest upload - one row per "
            "MAJ CAT with its display model, densities, fixture break-up and accessory BOM, live (changes with every upload in DFS). "
            "TOTAL / SUB TOTAL: counts, fixtures and BOM summed; densities, layers and IG averaged.")
    val = {"ready": ready if n else None, "latest": ready if n else None, "history": [ready] if n else [], "cat": _catalogue() if n else None,
           "notices": [note]}
    _CACHE.update(at=time.time(), val=val)
    return val


EXP = Explorer(
    key=KEY, prefix=API, name=TITLE, read=_read, connect=_connect, meta=_meta, source=lambda ready: f"(SELECT * FROM {VIEW_})",
    source_label="PULSE.V_PLNG2_NAT_MODEL (DFS Planogram National Model, live)",
    levels=LEVELS,
    presets={"store": ["SEG", "DIV", "SUB_DIV", "MAJ_CAT"], "product": ["STATUS", "HL", "MAJ_CAT"]},
    cfg_table=f"{SCH}.PLNG_NAT_MODEL_CFG",   # made by the engine on an admin's first save
    default_cols=[m["id"] for m in MEAS],
    # no COUNT(DISTINCT ..) tiles: the Detail grid sums each tile over its rows, so a distinct count came out as the row count
    tile_sql={"T_N": "COUNT(*)", "T_ACT": "SUM(IFF(MJ_STAT = 'ACT', 1, 0))", "T_FIX": "SUM(BGT_FIX)",
              "T_QTY": "SUM(DISP_STK_QTY)"},
    grain=["EXCEL_ROW"], first_dims=DIMS, unique_grain=True, detail_levels=[],
    level_order={k: "1" for k in LEVELS},
    search=["MAJ_CAT", "SUB_DIV", "DIV"], rank_sql="COUNT(*)",
    sort_re=r"^$", file_stem="PLANOGRAM_NATIONAL_MODEL")
_engine_config = EXP.config


def _layout():
    order, groups = [], []
    for x in ITEMS:
        cid = "_d_" + x[1] if x[0] == "d" else x[1]
        band = x[3] if x[0] == "d" else x[4]
        order.append(cid)
        if groups and groups[-1]["name"] == band:
            groups[-1]["cols"].append(cid)
        else:
            groups.append({"name": band, "cols": [cid]})
    return {"order": order, "groups": groups, "frozen": {FROZEN: 1}, "outline": {k: 1 for k in OUTLINE if k in order}}


def _formats():
    out = {}
    for x in ITEMS:
        cid = "_d_" + x[1] if x[0] == "d" else x[1]
        f = {"head": dict(HEAD_Y if cid in YELLOW else HEAD), "cell": dict(CELL)}
        if x[0] == "d" and LEFT.search(x[1]):
            f["cell"]["al"] = "l"
        if x[0] == "m":
            f["num"] = {"dec": 2 if AVG_RE.match(x[2]) else 0, "sep": "in"}
        out[cid] = f
    return out


def _config(refresh=False):
    """Until an admin saves a layout, the sheet's bands, order and folds above are the layout (nothing is written)."""
    v = _engine_config(refresh)
    dflt = _layout()
    if not v.get("updated_by"):
        v = dict(v, layout=dict(dflt, **(v.get("layout") or {})))
    if not (v.get("layout") or {}).get("outline"):
        v = dict(v, layout=dict(v.get("layout") or {}, outline=dict(dflt["outline"])))
    fm = _formats()
    for k, f in (v.get("formats") or {}).items():
        fm[k] = dict(fm.get(k) or {}, **(f or {}))
    return dict(v, formats=fm)


EXP.config = _config
router = EXP.router


def seed(cur):
    """The card in Planning > PLANNOGRAM & DPN, where the master's card was (same place and name), the master's card taken out."""
    if (os.environ.get("PULSE_SKIP_DEPLOY_FOLDERS") or "").strip() == "1":   # a local run on the live database: nothing filed
        return
    # the folder that holds the master's card now (PLANNOGRAM & DPN was moved under FUNCTION), else this card's own, else by name
    cur.execute("select f.id from nav.folder f join nav.item i on i.folder_id = f.id left join mst.master m on m.id = i.master_id"
                " left join rpt.report r on r.id = i.report_id where f.tree = %s and not f.is_archived and (m.code = %s or r.code = %s)"
                " order by (m.code is null), f.sort_order limit 1", (TREE, MASTER, CODE))
    f = cur.fetchone()
    if not f:
        cur.execute("select id from nav.folder where tree = %s and section = 'reports' and name = %s and not is_archived"
                    " order by (parent_id is null) desc, sort_order limit 1", (TREE, FOLDER))
        f = cur.fetchone()
    if not f:
        return
    desc = ("DFS Planogram > National Model (sheet 03-NATIONAL-MODEL) as an Excel grid, like CURRENT MRST: every MAJ CAT with its display "
            "model, densities, fixture break-up and accessory BOM under the sheet's headings - filters, frozen MAJ CAT, column groups, "
            "Excel download. Live (changes with every National Model upload in DFS).")
    cur.execute("insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)"
                " values (%s, %s, %s, 'department', 'MERCH', 'Data Platform', 'link', %s, %s, 'report_detail')"
                " on conflict (code) do update set name = excluded.name, description = excluded.description, url = excluded.url"
                " returning id", (CODE, TITLE, desc, PAGE, ["planogram", "dfs", "planning", "Excel"]))
    rid = cur.fetchone()["id"]
    cur.execute("select i.sort_order from nav.item i join mst.master m on m.id = i.master_id where i.folder_id = %s and m.code = %s",
                (f["id"], MASTER))
    old = cur.fetchone()
    cur.execute("select 1 from nav.item where folder_id = %s and report_id = %s", (f["id"], rid))
    if not cur.fetchone():
        cur.execute("insert into nav.item (folder_id, kind, report_id, sort_order) values (%s, 'report', %s, %s)",
                    (f["id"], rid, old["sort_order"] if old else 10))
    cur.execute("delete from nav.item i using mst.master m where m.id = i.master_id and i.folder_id = %s and m.code = %s", (f["id"], MASTER))
