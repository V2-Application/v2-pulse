"""Added Snowflake tables (pulse/modules/mis_sf_table.py): totals and column types - no database.
Run: python -m pytest tests/modules/mis-sf-table"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))

from pulse.modules import mis_sf_table as sft   # noqa: E402
from pulse.modules.mis_explorer_engine import split_aggregates   # noqa: E402

NAME = "V2RETAIL.REPORTING.T_X"
TS = "TS_TD__AVG_GP_PSF"
PCT = "TR_TD__AVG_GP_PSF_PCT"
RAW = tuple((c, "TEXT", None) for c in ("ST_CD", "MAJ_CAT")) + (("SNAPSHOT_DATE", "DATE", None),) + tuple(
    (c, "NUMBER", 4) for c in sorted((sft._SQFT_NEED | sft._TS_NEED | {TS, PCT, "SALE_PCT", "TR_TD__AVG_GP_PSF", "S_TD__GM_V"}) - {"ST_CD", "MAJ_CAT", "SNAPSHOT_DATE"}))


def _build(monkeypatch, area=True):
    def read(sql, params=None):
        if sft.ST_MJ_AREA in sql and not area:
            raise RuntimeError("not authorized")
        return [], []
    monkeypatch.setattr(sft, "_read", read)
    ex = sft._build(NAME, RAW)
    try:
        cat = ex._meta_raw()["cat"]
        return ex, cat["byId"], ex.src_for({"ready": {}, "cat": cat}, [TS])
    finally:
        if ex in sft.eng.REGISTRY:
            sft.eng.REGISTRY.remove(ex)


def test_ts_totals_are_weighted_by_area(monkeypatch):
    _ex, by, src = _build(monkeypatch)
    assert "Y_AREA_TD" in by[TS]["sql"] and split_aggregates(by[TS]["sql"])
    assert sft.ST_MJ_AREA in src and "AS Y_AREA_TD" in src


def test_without_the_area_table_the_report_still_opens(monkeypatch):
    _ex, by, src = _build(monkeypatch, area=False)
    assert by[TS]["sql"] == f"SUM({TS}) / NULLIF(COUNT({TS}), 0)"
    assert sft.ST_MJ_AREA not in src and "Y_AREA" not in src


def test_pct_total_is_the_ratio_of_the_two_totals(monkeypatch):
    _ex, by, _src = _build(monkeypatch)
    q = by[PCT]["sql"]
    assert by["TR_TD__AVG_GP_PSF"]["sql"] in q and by[TS]["sql"] in q and split_aggregates(q)
    _ex, by, _src = _build(monkeypatch, area=False)
    assert by[PCT]["sql"] == f"SUM({PCT}) / NULLIF(COUNT({PCT}), 0)"


def test_only_the_psf_pct_columns_are_already_percent(monkeypatch):
    _ex, by, _src = _build(monkeypatch)
    assert by[PCT]["fmt"] == "p" and by["SALE_PCT"]["fmt"] == "num" and by[TS]["fmt"] == "num"


def test_the_area_is_joined_only_for_psf_totals(monkeypatch):
    ex, _by, _src = _build(monkeypatch)
    m = {"ready": {}, "cat": ex._meta_raw()["cat"]}
    assert sft.ST_MJ_AREA not in ex.src_for(m, ["S_TD__SALE_V"]) and sft.ST_MJ_AREA not in ex.src_for(m, [])
    assert sft.ST_MJ_AREA in ex.src_for(m, ["S_TD__SALE_V", PCT])
    _d, _k, inner, _w, _o, _p = ex._rows_sql(sft.eng.RowsReq(cols=[TS, PCT, "S_TD__SALE_V"]), m)
    assert "Y_" not in inner and f'{TS} AS "{TS}"' in inner and f'{PCT} AS "{PCT}"' in inner


def test_rowify_keeps_what_follows_a_one_row_formula():
    r = sft.eng.Explorer._rowify
    assert r('IFF(COUNT(*) = 1, MAX(A), SUM(B) / NULLIF(SUM(C), 0)) AS "X"') == 'A AS "X"'
    assert "B" in r('IFF(COUNT(*) = 1, MAX(A), NULL) + SUM(B) AS "X"')


def test_picture_link_needs_no_other_table(monkeypatch):
    monkeypatch.setattr(sft, "_read", lambda sql, params=None: ([], []))
    ex = sft._build(NAME, (("GEN_ART_NUMBER", "NUMBER", 0), ("NEW_COLOR_CODE", "TEXT", None), ("S_V", "NUMBER", 2)))
    sft.eng.REGISTRY.remove(ex)
    cat = ex._meta_raw()["cat"]
    src = ex.src_for({"ready": {}, "cat": cat}, [])
    assert "PIC_URL" in src and "JOIN" not in src and "PIC_STATUS" not in cat["cols"]


KEYS = (("ST_CD", "TEXT", None), ("SEG", "TEXT", None), ("DIV", "TEXT", None), ("SUB_DIV", "TEXT", None), ("MAJ_CAT", "TEXT", None),
        ("GEN_ART_NUMBER", "NUMBER", 0), ("NEW_COLOR_CODE", "TEXT", None), ("S_V", "NUMBER", 2))


def _build_co(monkeypatch, ok=True, raw=KEYS):
    asked = []
    monkeypatch.setattr(sft, "_read", lambda sql, params=None: asked.append(sql) or ([], []))
    monkeypatch.setattr(sft.ref_tr, "hv_ok", lambda gc, read: ok)
    ex = sft._build(NAME, raw)
    sft.eng.REGISTRY.remove(ex)
    return ex, {"ready": {}, "cat": ex._meta_raw()["cat"]}, asked


def test_company_hv_status_is_joined_only_where_it_is_used(monkeypatch):
    ex, m, asked = _build_co(monkeypatch)
    snap = sft.ref_tr.DC_MJ_GEN_CLR_TR.table
    dims, _k, inner, ow, order, params = ex._rows_sql(sft.eng.RowsReq(cols=["S_V"]), m)
    assert (sft.CO_HV, sft.CO_HV_LABEL) in dims and sft.CO_HV in ex.levels
    ex.read(f"SELECT * FROM ({inner}){ow} ORDER BY {order} LIMIT 200 OFFSET 0", params)
    assert snap in asked[-1]
    ex.read(f"SELECT COUNT(*) AS _N FROM ({inner}){ow}", params)               # listed only: not needed for the count
    assert snap not in asked[-1] and sft.CO_HV not in asked[-1]
    ex.read(f"SELECT SUM(S_V) FROM {ex.src_for(m, ['S_V'])}")                  # TOTAL
    assert snap not in asked[-1] and '"T_X"' in asked[-1]
    _d, _k, inner, ow, _o, params = ex._rows_sql(sft.eng.RowsReq(cols=["S_V"], filters={sft.CO_HV: ["H"]}), m)
    ex.read(f"SELECT COUNT(*) AS _N FROM ({inner}){ow}", params)               # filtered on it
    assert snap in asked[-1] and params == ["H"]


def test_company_hv_status_needs_its_keys_and_snapshots(monkeypatch):
    for kw in ({"ok": False}, {"raw": tuple(c for c in KEYS if c[0] != "SUB_DIV")}):
        ex, m, _asked = _build_co(monkeypatch, **kw)
        assert sft.CO_HV not in m["cat"]["cols"] and sft.CO_HV not in ex.levels and "joined" not in ex.fast_spec


def test_the_fast_copy_has_the_store_fields(monkeypatch):
    # 26-Dec-2026: the copy of T_ST_MJ failed - its store fields come from PULSE.STMJ_EXP, which was not downloaded
    from pulse.modules import mis_fast_copy as fc
    from pulse.modules import mis_mrst_scm_tstmj as mrst
    monkeypatch.setattr(sft, "_read", lambda sql, params=None: ([], []))
    raw = tuple((c, "TEXT" if c in ("ST_CD", "MAJ_CAT") else "NUMBER", 4) for c in sorted(mrst.NEED)) + (("V_PV__ST LAST", "TEXT", None),)
    ex = sft._build(mrst.NAME, raw)
    sft.eng.REGISTRY.remove(ex)
    s = ex.fast_spec
    assert "V2RETAIL" not in s["full"].replace(s["base"], "fc_main")          # built here from the download alone
    assert "STMJ_EXP" in s["main"] and "ZONE" in s["main"]                    # Snowflake adds the fields to the download
    assert fc._others(s) == ["V2RETAIL.PULSE.STMJ_EXP", "V2RETAIL.PULSE.STMJ_SCM_X", mrst.DC_NAME]   # made again when they change
    assert ex.copy_wide and "sides" not in s                                  # their columns are worked out in the copy (28-Dec-2026)
    fine = mrst.SZ_NAME
    ex2 = sft._build(fine, tuple((c, "TEXT" if c in ("ST_CD", "MAJ_CAT", "NEW_SIZE_DESC") else "NUMBER", 4) for c in sorted(mrst.FINE_NEED | {"NEW_SIZE_DESC"})))
    sft.eng.REGISTRY.remove(ex2)
    assert mrst.NAME in fc._others(ex2.fast_spec)
    monkeypatch.setattr(fc, "_current", lambda n: {"info": info, "conn": conn})
    monkeypatch.setattr(fc, "_live_sig", lambda *a: "v"); monkeypatch.setattr(fc, "enabled", lambda n: True)
    asked = []
    info = {"sig": "v", "build_id": "b", "stamps": [], "trimmed": [], "tz": "UTC", "area": s["full"] != s["src"]}
    cur = type("Cur", (), {"execute": lambda self, q, p=None: asked.append(q), "description": [("ZONE",)], "fetchall": lambda self: [("N",)], "close": lambda self: None})
    conn = type("Conn", (), {"cursor": lambda self: cur()})()
    ex.meta_fn = lambda r: {"ready": {"build_id": "b"}}
    src = mrst.with_store(s["src"], mrst.spec(mrst.NAME, {c for c, _t, _n in raw}))
    assert src in ex.source({}, None)
    assert fc._answer(ex, mrst.NAME, None, f"SELECT ZONE, SUM(S_MTD__SALE_V) FROM {src} GROUP BY 1", [])[1] == [("N",)]
    assert asked[-1] == "SELECT ZONE, SUM(S_MTD__SALE_V) FROM fast_t GROUP BY 1"

# ── ARS session dropdown (30-Dec-2026) ──
def _runs(monkeypatch, raw, rows):
    def read(sql, params=None):
        return [], rows if "GROUP BY 1 ORDER BY 1 DESC" in sql else []
    monkeypatch.setattr(sft, "_read", read)
    ex = sft._build(NAME, raw)
    try:
        ex.meta_fn(False)
        return ex
    finally:
        sft.eng.REGISTRY.remove(ex)


def test_session_dropdown_opens_on_the_newest_run(monkeypatch):
    raw = (("SESSION_ID", "TEXT", None), ("ST_CD", "TEXT", None), ("QTY", "NUMBER", 0))
    ex = _runs(monkeypatch, raw, [("20261228_181502_467", None, 5), ("20261229_193139_474", None, 7), ("not a run", None, 1)])
    assert [o["label"] for o in ex.pick["options"]] == ["28-Dec-2026 \u00b7 20261229_193139_474 (latest)", "27-Dec-2026 \u00b7 20261228_181502_467"]
    assert ex._where([], {}) == (["SESSION_ID = %s"], ["20261229_193139_474"])
    both = {sft.SESS_KEY: ["20261228_181502_467", "20261229_193139_474"]}
    assert ex._where([], both) == (["SESSION_ID IN (%s, %s)"], ["20261229_193139_474", "20261228_181502_467"])
    assert ex.presets["store"] == ["ST_CD"] and "SESSION_ID" in ex.levels


def test_session_dropdown_only_for_ars_runs(monkeypatch):
    raw = (("SESSION_ID", "TEXT", None), ("ST_CD", "TEXT", None), ("QTY", "NUMBER", 0))
    assert _runs(monkeypatch, raw, [("abc", None, 1)]).pick is None
    assert _runs(monkeypatch, raw[1:], []).pick is None
