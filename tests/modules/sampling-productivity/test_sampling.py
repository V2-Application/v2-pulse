"""SAMPLING PRODUCTIVITY reports (pulse/modules/mis_sampling.py, mis_sampling_explorers.py): one liner totals / EFF % / empty
month, Excel, the detail explorer's SQL and the page registrations - no database, no Snowflake.
Run: python -m pytest tests/modules/sampling-productivity   (or: python tests/modules/sampling-productivity/test_sampling.py)"""
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pulse.modules import mis_sampling as s   # noqa: E402
from pulse.modules import mis_sampling_explorers as e   # noqa: E402

COLS = ["ENTRY_MONTH", "PROCESS", "MP_NAME", "DAYS", "BGT_MONTHLY_TGT", "ACT_DONE_QTY", "STYLES_DONE", "LOADED"]


def _with_rows(rows):
    def read(sql, params=None):
        assert s.SRC in sql
        return COLS, rows
    old = s._read
    s._read = read
    s._CACHE.update(at=0.0, val=None)
    return old


def _restore(old):
    s._read = old
    s._CACHE.update(at=0.0, val=None)


def test_one_liner_totals_and_eff():
    m = s._month_now()
    old = _with_rows([(m, "CUTTING", "RAM", 10, 100, 90, 12, "2026-12-24 10:30"),
                      (m, "STITCHING", "SHYAM", 8, 0, 5, 3, "2026-12-24 10:30"),
                      ("2026-01", "CUTTING", "OLD", 1, 50, 50, 1, "2026-01-31 16:30")])
    try:
        rep = s.build()
        assert rep["month"] == m and rep["loaded"] == "2026-12-24 10:30"
        tot, a, b = rep["grid"]
        assert (tot["lvl"], tot["bgt"], tot["act"], tot["eff"], tot["days"], tot["styles"]) == ("total", 100, 95, 95.0, 18, 15)
        assert (a["process"], a["mp"], a["eff"]) == ("CUTTING", "RAM", 90.0)
        assert b["eff"] is None   # BGT 0 -> blank, never a division error
        assert rep["options"]["process"] == ["CUTTING", "STITCHING"]
        assert "2026-01" in [o["v"] for o in rep["options"]["month"]]
        one = s.build(process="STITCHING")
        assert [g["mp"] for g in one["grid"]] == ["", "SHYAM"] and one["grid"][0]["act"] == 5
        old_m = s.build(month="2026-01")
        assert old_m["grid"][0]["eff"] == 100.0 and len(old_m["grid"]) == 2
    finally:
        _restore(old)


def test_one_liner_empty_table_renders():
    old = _with_rows([])
    try:
        rep = s.build()
        assert rep["grid"] == [dict(lvl="total", process="TOTAL", mp="", bgt=0, act=0, eff=None, days=0, styles=0)]
        assert rep["loaded"] == "" and rep["options"]["process"] == []
        assert [o["v"] for o in rep["options"]["month"]] == [s._month_now()]
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(s._xlsx(rep))).active
        assert [c.value for c in ws[3]][:5] == ["PROCESS", "MP NAME", "BGT MONTHLY TGT", "ACT DONE QTY", "EFF %"]
        assert ws.cell(4, 1).value == "TOTAL"
    finally:
        _restore(old)


def test_detail_explorer_sql_and_columns():
    assert list(e.EXPLORERS) == ["samp-month", "samp-last", "samp-all"]
    src = e._src(e.RPTS[0][2])
    assert e.SRC in src and "TRY_PARSE_JSON(v.STYLES_JSON)" in src and "AS STYLE_25" in src and "AS STYLE_26" not in src
    assert "s.ENTRY_MONTH = TO_VARCHAR(td.D, 'YYYY-MM')" in src
    labels = [x[2] if x[0] == "d" else x[3] for x in e.ITEMS]
    assert labels[:7] == ["DATE", "PROCESS", "MP NAME", "BGT DONE", "ACT DONE QTY", "EFF %", "REMARKS OF EFF"]
    assert labels[7:32] == [f"STYLE {i}" for i in range(1, 26)]
    eff = [x for x in e.ITEMS if x[0] == "m" and x[1] == "m_eff"][0]
    assert eff[5] == "ROUND(SUM(ACT_QTY) * 100 / NULLIF(SUM(BGT_QTY), 0), 2)"   # TOTAL = ratio of the totals
    # an empty table: meta() still answers (rows 0, as of today), so the page shows the empty-tab message, not a 409
    ex = e.EXPLORERS["samp-month"]
    old = e._read
    e._read = lambda sql, params=None: (["L", "N"], [(None, 0)])
    try:
        m = ex.meta_fn(True)
        assert m["ready"]["rows"] == 0 and m["ready"]["as_of"] == e._today().isoformat()
    finally:
        e._read = old


def test_pages_are_registered():
    core = (ROOT / "pulse/mis_ui/core.js").read_text(encoding="utf-8")
    for pid in ("sampling-oneliner", "sampling-report"):
        assert f'id: "{pid}", path: "/mis/{pid}"' in core and f'"{pid}"' in core.split("MIS.LINK_ONLY = [", 1)[1].split("]", 1)[0]
    assert '"sampling-report": "stmj-explorer"' in core
    assert (ROOT / "pulse/mis_ui/pages/sampling-oneliner.js").is_file()
    assert 'register("sampling-report", P)' in (ROOT / "pulse/mis_ui/pages/stmj-explorer.js").read_text(encoding="utf-8")
    app = (ROOT / "pulse/app.py").read_text(encoding="utf-8")
    assert '"sampling-oneliner": "sampling-productivity-one-liner"' in app and '"sampling-report": "sampling-productivity-detail"' in app
    assert {r[0] for r in s.REPORTS} == {"sampling-productivity-one-liner", "sampling-productivity-detail"}
    web = (ROOT / "pulse/web.py").read_text(encoding="utf-8")
    assert '"/mis/sampling-oneliner"' in web and '"/mis/sampling-report"' in web


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
