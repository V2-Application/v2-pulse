"""Register CO PARAMETER REPORT on V2Pulse (Reports > tree=central): 2 masters (report, line definitions), a folder
and the link reports. Same pattern as the WAREHOUSE reports. Run with env PE (emp code) / PP (V2 Parivar password,
never stored). `--tree` prints the central tree only."""
import json
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\RDC INVENTORY VERTICAL\automation")
import pulse  # noqa: E402

TREE = "central"
FOLDER = "CO PARAMETER REPORT"   # name exactly as the user asked
NOTE = ("CO-MAJOR-PARAMETER-SUMMARY rebuilt from Snowflake: per report line (CO, APP, GM, division, season, H-V band, "
        "TY/LY, range segment, aging slab ...) STR, GP / sale PSF, budget achievement, sale, 0001 / 0006 / company stock, "
        "contribution and GM, at every product hierarchy level (company, segment, division, sub division, major "
        "category; ALL = rolled up). Values rupees lakh, quantities thousands. Latest closed day, refreshed every "
        "morning once the day-wise sale and stock load is in.")
TAGS = ["central", "co", "parameter", "sale", "stock", "psf"]
MASTERS = [
    ("co-parameter-report", "CO PARAMETER REPORT", "V2RETAIL.PULSE.V_CO_PARAMETER_REPORT", "ROW_ORDER", "asc",
     "One row per report line x hierarchy node. Filter HIER_LEVEL (1-COMPANY ... 5-MAJOR CATEGORY) and SEG / DIV / "
     "SUB_DIV / MAJ_CAT to read the parameter summary for any part of the product hierarchy."),
    ("co-parameter-def", "CO PARAMETER REPORT - Line definitions", "V2RETAIL.PULSE.V_CO_PARAMETER_DEF", "SN", "asc",
     "What each report line means: FIELD / CRITERIA ('|' = AND), whether it is in the report, and its monthly INT budget."),
]


def masters():
    existing = {m["code"] for m in pulse.call("GET", "/api/v1/admin/masters")["data"]}
    for code, name, src, sort, _dir, desc in MASTERS:
        body = {"code": code, "name": name, "description": desc + " " + NOTE, "source_object": src,
                "layer": "central", "owner_dept": None, "steward_name": "Anupam Singh",
                "sensitivity": "internal", "status": "live", "tags": TAGS,
                "refresh_note": NOTE, "scope_column": None, "audience_roles": [], "cache_seconds": 900,
                "default_sort": None}
        if code not in existing:
            print(pulse.call("POST", "/api/v1/admin/masters", body))
        print(pulse.call("POST", f"/api/v1/admin/masters/{code}/profile"))
        full = pulse.call("GET", f"/api/v1/masters/{code}")
        body["columns"] = full["data"]["columns"]
        body["default_sort"] = sort
        print(pulse.call("PUT", f"/api/v1/admin/masters/{code}", body))


def folder():
    tree = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")["data"]
    fid = next((f["id"] for f in tree["folders"] if f["name"] == FOLDER), None)
    if not fid:
        r = pulse.call("POST", "/api/v1/reports/folders",
                       {"tree": TREE, "parent_id": None, "name": FOLDER, "sort_order": 900, "audience_roles": [],
                        "description": "CO major parameter summary (STR, PSF, sale, stock, GM by report line) "
                                       "for any product hierarchy level, from Snowflake."})
        fid = (r.get("data") or r)["id"]
    links = [(c.upper().replace("-", "_"), n, f"{pulse.B}/masters/view/{c}?sort={s}&dir={d}")
             for c, n, _, s, d, _ in MASTERS]
    have = {(i.get("report") or {}).get("code") for i in tree.get("items", []) if i.get("folder_id") == fid}
    for code, name, url in links:
        body = {"code": code, "name": name, "description": NOTE, "layer": "central", "owner_dept": None,
                "kind": "link", "url": url, "status": "live", "audience_roles": [], "tags": TAGS}
        print(pulse.call("POST", "/api/v1/admin/reports", body))
        if code not in have:
            print(pulse.call("POST", f"/api/v1/reports/folders/{fid}/items", {"kind": "report", "report_code": code}))
    return fid


def test():
    for c, *_ in MASTERS:
        r = pulse.s.get(pulse.B + f"/api/v1/masters/{c}/rows?limit=3")
        print("master", c, r.status_code, r.text[:300])


if __name__ == "__main__":
    if "--tree" in sys.argv:
        t = pulse.call("GET", f"/api/v1/reports/tree?tree={TREE}")
        print(json.dumps(t, indent=1, default=str)[:4000])
        sys.exit()
    masters()
    print("folder", folder())
    test()
    print("open:", f"{pulse.B}/reports?tree={TREE}")
