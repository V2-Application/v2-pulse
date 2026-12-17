"""Register PULSE.V_MST_VEND_CAPACITY as V2Pulse master 'vendor-capacity' in SOURCING > Vendors.
Login via env PE / PP (never stored). Safe to re-run."""
import os
import sys

os.environ.setdefault("MSYS_NO_PATHCONV", "1")
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402

CODE = "vendor-capacity"
FOLDER = "020d0a96-8e06-4dd0-9200-3fe6c356ea5a"   # SOURCING > Vendors
LABELS = {
    "VENDOR_CODE": "Vendor code", "VENDOR_NAME": "Vendor name", "CITY": "City", "VENDOR_TYPE": "Vendor type",
    "VENDOR_RATING": "Vendor rating", "PAYMENT_TERM_DAYS": "Payment term (days)", "NO_OF_EMPLOYEES": "No. of employees",
    "FACTORY_AREA": "Factory area", "NO_OF_FLOORS": "No. of floors", "TOTAL_IN_HOUSE": "Total in-house",
    "TOTAL_JOB_WORK": "Total job work", "MONTHLY_PRODUCTION_CAPACITY": "Monthly production capacity", "MOQ": "MOQ",
    "YEARLY_TURNOVER_QTY": "Yearly turnover qty", "YEARLY_TURNOVER_VALUE": "Yearly turnover value",
    "TURNOVER_WITH_V2_QTY": "Turnover with V2 qty", "TURNOVER_WITH_V2_VALUE": "Turnover with V2 value",
    "FABRIC_IN_HOUSE": "Fabric in-house", "STITCHING_MODE": "Stitching mode", "WAREHOUSE_SPACE_FOR_V2": "Warehouse space for V2",
    "COST_SHEET": "Cost sheet", "COST_SHEET_MARGIN": "Cost sheet margin", "ASSOCIATED_BRANDS": "Associated brands",
    "QC_PERSON": "QC person", "TOTAL_FINAL_V2_QTY": "Total final V2 qty", "TOTAL_FINAL_V2_VALUE": "Total final V2 value",
    "CREATED_ON": "Capacity entry date", "CREATED_AT": "Capacity entry time", "CREATED_BY": "Capacity entered by",
    "VENDOR_CREATED_ON": "Vendor created on (SAP)", "LAST_REFRESHED": "Last refreshed",
}
BODY = {
    "code": CODE, "name": "Vendor capacity master",
    "description": "Vendor capacity profile from SAP ZVEND_CAPACITY: vendor type, employees, factory area, in-house / job-work, "
                   "monthly production capacity, MOQ, turnover, stitching mode, associated brands. One row per vendor.",
    "layer": "central", "owner_dept": "SOURCING", "sensitivity": "internal", "status": "live",
    "tags": ["vendor", "capacity", "supplier", "srm"], "refresh_note": "Daily full reload from SAP ZVEND_CAPACITY (central rfc-api sync, ~05:15 IST).",
    "source_object": "V2RETAIL.PULSE.V_MST_VEND_CAPACITY", "audience_roles": [], "cache_seconds": 900,
    "scoped": False, "scope_column": None, "default_sort": None, "can_export": True,
}

masters = pulse.call("GET", "/api/v1/admin/masters")["data"]
if not any(m["code"] == CODE for m in masters):
    print(pulse.call("POST", "/api/v1/admin/masters", BODY))
print(pulse.call("POST", f"/api/v1/admin/masters/{CODE}/profile"))

m = pulse.call("GET", f"/api/v1/masters/{CODE}")["data"]
cols = m["columns"]
for c in cols:
    c["label"] = LABELS.get(c["name"], c["label"])
    c["key"] = c["name"] == "VENDOR_CODE"
full = {**BODY, "columns": cols, "default_sort": "VENDOR_NAME"}
print(pulse.call("PUT", f"/api/v1/admin/masters/{CODE}", full))

tree = pulse.call("GET", "/api/v1/masters/tree?tree=dept:SOURCING")["data"]
if not any(i.get("master", {}).get("code") == CODE for i in tree["items"]):
    print(pulse.call("POST", f"/api/v1/masters/folders/{FOLDER}/items", {"kind": "master", "master_code": CODE, "sort_order": 30}))
print(pulse.call("GET", f"/api/v1/masters/{CODE}/rows?limit=2"))
