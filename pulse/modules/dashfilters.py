"""Retail Operations dashboards: the same set of filters (slicers) on every page of every dashboard - date, month, zone, region, cluster, store -
for each one the dataset can filter on (a dataset with no such column simply does not get that filter, e.g. the fixture and annual-plan dashboards have
no daily date). Any other slicer a page already has is kept after these.

apply(REPORTS, DATASETS)   rewrites the slicers of the listed Retail Operations dashboards in the in-memory catalogue
seed(cur, REPORTS, rid)    stores those definitions: the dashboards are seeded with 'on conflict do nothing', so without this the filters
                           of dashboards that already exist would never change. Only the listed dashboards are touched."""
import json

REPORT_CODES = {
    "karma-sop-dashboard", "karma-sm-dashboard", "karma-asm-dashboard", "karma-fm-dashboard", "karma-lobm-dashboard",
    "fixgap-dashboard", "fixbgt-dashboard", "gapstatus-dashboard",
    "navsheet-catalog-dashboard", "navsheet-plan-dashboard", "navsheet-project-dashboard",
    "annplan-dashboard", "rentplan-dashboard", "mancost-dashboard", "powerfuel-dashboard", "travelplan-dashboard", "auditstk-dashboard", "auditprd-dashboard",
}

# filter -> the dataset dimensions that can serve it, best first
WANTED = [
    ("date", ["date", "snapshot", "plan_date", "assigned_date", "release_date"]),
    ("month", ["month_label", "month_name", "mth", "month"]),
    ("zone", ["zone"]),
    ("region", ["region", "reg"]),
    ("cluster", ["cluster", "cls"]),
    ("store", ["store_name", "loc_nm", "store"]),
]


def _slicers(existing, dims):
    picked = []
    for _name, options in WANTED:
        for key in options:
            if key in dims:
                picked.append(key)
                break
    rest = [s for s in existing if s.get("dim") not in picked]
    return [{"dim": k} for k in picked] + rest


def apply(reports, datasets):
    dims = {d["code"]: {x["key"] for x in d["dimensions"]} for d in datasets}
    for r in reports:
        if r.get("report_code") not in REPORT_CODES:
            continue
        have = dims.get(r.get("dataset"), set())
        for page in r["definition"]["pages"]:
            page["slicers"] = _slicers(page.get("slicers", []), have)


def seed(cur, reports, rid):
    for r in reports:
        if r.get("report_code") in REPORT_CODES:
            cur.execute("update bi.report set definition = %s, updated_at = now() where id = %s", (json.dumps(r["definition"]), rid(r)))
