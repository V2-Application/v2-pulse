"""In-process check of the CEO Cockpit API (no server): every endpoint the page calls, on live Snowflake data."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import harness  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

c = TestClient(harness.app)
r = c.get("/api/v1/ceo/cockpit")
assert r.status_code == 200, r.text
d = r.json()["data"]
print("as_of", d["as_of"], "built", d["built_at"], "cells", len(d["cells"]), "pos", d["position_dates"])
print("runs not OK:", [x for x in d["runs"] if x["STATUS"] != "OK"])
rows = {}
for x in d["cells"]:
    rows.setdefault(x["row"], set()).add((x["cell"], x["period"]))
for k in sorted(rows):
    print(" ", k, sorted(rows[k]))

checks = [("STORE", "MTD", "SALE_ST:LT70"), ("STORE", "TD", "SALE_PSF:B5"), ("SUBDIV", "YTD", "GPPSF_SD:LT8"), ("DIV", "MTD", None),
          ("STSTK", "TD", None), ("STFR", "TD", "INV_FR:LT80"), ("RDC", "TD", None), ("HUB", "TD", "INV_HUB:GT15"),
          ("ITUP", "TD", None), ("ITDN", "TD", None), ("OTBDIV", "TD", None), ("ALCDIV", "TD", None), ("PODIV", "TD", None),
          ("GRCDIV", "TD", None), ("FUNDOD", "TD", None), ("EXP", "TD", "EXP_RENT:LM"), ("EXP", "TD", "EXP_POW:CUR")]
for ent, per, flag in checks:
    q = {"ent": ent, "period": per}
    if flag:
        q["flag"] = flag
    r = c.get("/api/v1/ceo/cockpit/drill", params=q)
    assert r.status_code == 200, (ent, r.text)
    rr = r.json()["data"]["rows"]
    print(f"drill {ent:7} {per:4} {flag or '':14} -> {len(rr):4} rows; first: {json.dumps(rr[0])[:160] if rr else '-'}")

# cell count must equal drill rows for flagged cells
cell = next(x for x in d["cells"] if x["row"] == "SALE_ST" and x["cell"] == "LT70" and x["period"] == "MTD" and x["grp"] == "ALL")
n = len(c.get("/api/v1/ceo/cockpit/drill", params={"ent": "STORE", "period": "MTD", "flag": "SALE_ST:LT70"}).json()["data"]["rows"])
assert cell["n"] == n, (cell, n)
print("tie: SALE_ST LT70 MTD cell", cell["n"], "= drill", n)

assert c.get("/api/v1/ceo/cockpit/drill", params={"ent": "X; drop", "period": "TD"}).status_code == 422
assert c.get("/api/v1/ceo/cockpit/drill", params={"ent": "STORE", "period": "TD", "flag": "a' or 1=1"}).status_code == 422
r = c.put("/api/v1/ceo/funds", json={"kind": "week", "period_start": "2026-11-05", "amount_cr": -12.5, "note": "test"})
assert r.status_code == 200, r.text
print("funds put", r.json())
f = c.get("/api/v1/ceo/cockpit").json()["data"]["funds"]
print("funds now", f)
assert f["week"]["amount_cr"] == -12.5 and f["week"]["period_start"] == "2026-11-02"
r = c.get("/api/v1/ceo/cockpit", params={"as_of": "2026-10-28"})
print("older day:", r.status_code, len(r.json()["data"]["cells"]) if r.status_code == 200 else r.text)
print("ALL CHECKS PASSED")

# store-status split
cells = c.get("/api/v1/ceo/cockpit").json()["data"]["cells"]
grps = {x["grp"] for x in cells if x["row"] == "SALE_ST"}
assert grps >= {"ALL", "OLD", "NEW"}, grps
assert {x["grp"] for x in cells if x["row"] == "INV_RDC"} == {"ALL"}
for g in ("OLD", "NEW", "UPC"):
    rr = c.get("/api/v1/ceo/cockpit/drill", params={"ent": "STORE", "period": "MTD", "grp": g}).json()["data"]["rows"]
    assert all(r["st_grp"] == g for r in rr), g
    cell = next((x for x in cells if x["row"] == "SALE_ST" and x["cell"] == "ALL" and x["period"] == "MTD" and x["grp"] == g), None)
    print(f"grp {g}: drill stores {len(rr)}, cell n {cell and cell['n']}")
    assert cell is None or cell["n"] == len(rr)
sd = c.get("/api/v1/ceo/cockpit/drill", params={"ent": "SUBDIV", "period": "MTD", "grp": "NEW"}).json()["data"]["rows"]
assert sd and all(r["st_grp"] == "NEW" for r in sd)
assert c.get("/api/v1/ceo/cockpit/drill", params={"ent": "STORE", "period": "MTD", "grp": "X"}).status_code == 422
print("STATUS CHECKS PASSED")

# store pending row
rr = c.get("/api/v1/ceo/cockpit/drill", params={"ent": "STPND", "period": "TD", "flag": "INV_STPD:V01GT2"}).json()["data"]["rows"]
cell = next(x for x in c.get("/api/v1/ceo/cockpit").json()["data"]["cells"] if x["row"] == "INV_STPD" and x["cell"] == "V01GT2" and x["grp"] == "ALL")
print("V01>2d stores: cell", cell["n"], "drill", len(rr), "| PRD m9 present:", "m9" in (rr[0] if rr else {}))
assert cell["n"] == len(rr)
print("PENDING CHECKS PASSED")
