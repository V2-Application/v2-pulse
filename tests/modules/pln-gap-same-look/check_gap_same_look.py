"""BGT vs LYSP / BGT vs ACTUAL SALE GAP open in AUTO vs BGT SALE GAP's saved layout until they have their own (23-Dec-2026).
No Snowflake, no Postgres: the saved configs are stubbed.  Run:  venv\\Scripts\\python.exe tests/modules/pln-gap-same-look/check_gap_same_look.py"""
import copy
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from pulse.modules import mis_pln_explorers as M  # noqa: E402

AUTO, LYSP, ACT = "pln-sale-auto-gap", "pln-sale-mth-gap", "pln-sale-act-gap"
LAYOUT = {
    "frozen": {"_d_SSN": 1, "_d_STATUS": 1}, "groups": [], "hidden": {},
    "order": ["_d_STATUS", "_d_SSN", "_d_STORE_NAME", "_d_DIV", "_d_SUB_DIV", "_d_MAJ_CAT", "_d_MONTH",
              "G__AUTO_Q", "G__BGT_Q", "G__AUTO_V", "G__BGT_V", "G__DIFF_V", "G__GAP_Q", "G__GAP_V_F", "G__GAP_Q_F"],
    "outline": {"_d_BOOKFOLD_STATUS": 1, "_d_SEG": 1, "_d_STATE": 1, "_d_ST_CD": 1, "_d_YEAR": 1},
    "widths": {"G__AUTO_Q": 61, "G__AUTO_V": 59, "G__BGT_Q": 67, "G__BGT_V": 63, "G__DIFF_V": 46, "G__GAP_Q": 46,
               "G__GAP_V_F": 54, "G__GAP_Q_F": 54, "_d_STATUS": 38, "_d_SSN": 31, "_d_STATE": 61},
}
SAVED = {}


def stub(code):
    ex = M.EXPLORERS[code]

    def read(sql, params=None):
        if code not in SAVED:
            raise RuntimeError("Object does not exist or not authorized")
        return [], [(json.dumps({"cols": ex.default_cols, "labels": {}, "layout": SAVED[code]}), "V00000", None)]
    ex.read = read


def cfg(code, **saved):
    SAVED.clear()
    SAVED.update(copy.deepcopy(saved.get("lays", {AUTO: LAYOUT})))
    for c in (AUTO, LYSP, ACT):
        M.EXPLORERS[c]._cfg_cache.update(at=0, val=None)
    return M.EXPLORERS[code].config(True)


for c in (AUTO, LYSP, ACT):
    stub(c)

dims = [k for k in LAYOUT["order"] if k.startswith("_d_")]
for code in (LYSP, ACT):
    ex, c = M.EXPLORERS[code], cfg(code)
    lay = c["layout"]
    # AUTO's row columns first, then the report's own figures in its own order
    assert lay.get("order") == dims + ex.default_cols, (code, lay.get("order"))
    assert lay["frozen"] == LAYOUT["frozen"], code
    assert set(LAYOUT["outline"]) <= set(lay["outline"]), code
    assert all(lay["widths"][k] == w for k, w in LAYOUT["widths"].items() if k.startswith("_d_")), code
    assert all(k in lay["widths"] for k in ex.default_cols), (code, set(ex.default_cols) - set(lay["widths"]))
    assert not any("AUTO" in k for part in ("order", "widths", "outline") for k in lay[part]), code
    # columns, names and "who saved it" stay the report's own
    assert c["cols"] == ex.default_cols and c["labels"] == {} and c["updated_by"] is None, code
    # a layout saved for the report itself wins
    own = {"order": ["_d_MONTH"], "frozen": {}, "widths": {"_d_MONTH": 90}, "groups": [], "outline": {}, "hidden": {}}
    assert cfg(code, lays={AUTO: LAYOUT, code: own})["layout"] == own, code
    # AUTO without a saved layout: the standard layout, as before
    assert cfg(code, lays={})["layout"] == {}, code
assert cfg(LYSP)["layout"]["outline"]["_d_ST_OPEN_DATE"] == 1   # LYSP's extra column folds with the other detail columns
assert cfg(AUTO)["layout"] == LAYOUT
print("OK: BGT vs LYSP and BGT vs ACTUAL open in AUTO vs BGT's saved layout")
