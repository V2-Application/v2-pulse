"""18-11-2026: put the LTAP-fallback numbers live on GRC vs Putaway dashboard 2d5dcb88.
Serves dataset wm_grc_vs_putaway live from Snowflake (bypasses the stale Pulse mart copy), then checks
PO 5100139440 + pending totals through /bi/query. Env PE/PP. Re-runnable."""
import sys, json
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
S, B = pulse.s, pulse.B
DS = "wm_grc_vs_putaway"

mart = S.get(B + "/api/v1/admin/bi/mart").json()
mart = mart.get("data", mart)
items = mart.get("datasets", mart) if isinstance(mart, dict) else mart
entry = next((d for d in items if isinstance(d, dict) and d.get("code") == DS), None) if isinstance(items, list) else None
print("mart entry before:", json.dumps(entry, default=str))
r = S.put(B + f"/api/v1/admin/bi/mart/datasets/{DS}", json={"serve": False})
print("serve live:", r.status_code, r.text[:200])


def q(dims, measures, filters):
    r = S.post(B + "/api/v1/bi/query", json={"dataset": DS, "dims": dims, "measures": measures,
                                             "filters": filters, "limit": 20}, timeout=240)
    print(r.status_code, json.dumps(r.json()["data"]["rows"], default=str) if r.ok else r.text[:300])


print("PO 5100139440 (expect PUTAWAY DONE, pend 0):")
q(["crate_status"], ["scan_qty", "pend_qty"], [{"dim": "po", "op": "in", "values": ["5100139440"]}])
print("Pending by RDC incl. store GRT (vendor-only Snowflake: FRK 15,263 / KOL 9,619 crates, 24.15 Cr):")
q(["rdc"], ["crates_pend", "pend_qty", "pend_val"], [{"dim": "crate_status", "op": "in", "values": ["PENDING"]}])
