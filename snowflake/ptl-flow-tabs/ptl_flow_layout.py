"""PTL picking dashboard f38db886, 31-Dec-2026 (V64150): layout changes that go with V_WM_PTL_WAVE_STATUS_FLOW.sql.
PTL GRT tab: the total split into two cards (all steps but the 4 reverse putaway ones / only those 4). PTL BIN TO BIN tab: title and table heights only,
its rows are limited in the view. Only changes the definition it is given; nothing here writes to a database."""
import copy

DASH, DATASET = "f38db886-971a-48ad-8b92-a70f37aee8ad", "wm_ptl_wave_status"
MEASURES = [{"key": "flow_qty_main", "label": "Qty to process", "agg": "sum", "col": "FLOW_QTY_MAIN", "format": "num", "time_agg": "sum"},
            {"key": "flow_qty_rev", "label": "Reverse Putaway Scanned Crate", "agg": "sum", "col": "FLOW_QTY_REV", "format": "num",
             "time_agg": "sum"}]


def measures(old: list) -> list:
    return [m for m in old if m["key"] not in {x["key"] for x in MEASURES}] + MEASURES


def layout(defn: dict) -> dict:
    out = copy.deepcopy(defn)
    pages = {p["id"]: p for p in out["pages"]}
    vis = pages["p6"]["visuals"] = [v for v in pages["p6"]["visuals"] if v["id"] != "frevg"]
    v = {x["id"]: x for x in vis}
    v["fk0g"].update(title="Qty to process", measures=["flow_qty_main"], x=0, w=4)
    v["fk1g"].update(x=8, w=2)
    vis.insert(vis.index(v["fk0g"]) + 1, {"id": "frevg", "type": "kpi", "title": "Reverse Putaway Scanned Crate", "dims": [],
                                          "measures": ["flow_qty_rev"], "x": 4, "y": 0, "w": 4, "h": 3})
    b = {x["id"]: x for x in pages["p7"]["visuals"]}
    for k, h in (("fseqb", 4), ("fageb", 5), ("fdcb", 6)):   # 3 steps instead of 8: no empty space under the rows
        b[k]["h"] = h
    b["fseqb"]["title"] = "PTL-BIN TO BIN process sequence - storage type wise qty to process (V05 > V06 > V07)"
    return out
