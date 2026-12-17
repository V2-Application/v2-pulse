import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse  # noqa: E402
DASH, DS = "05fa15fe-8cd7-4ee0-a1b8-50304c088719", "inv_loc_fmt_rows"
d = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]["definition"]
page = next(p for p in d["pages"] if p["id"] == "p_store")
v = page["visuals"][0]
f = page["filters"] + [{"dim": "st_label", "op": "in", "values": ["HA10 - ITNGR"]}, {"dim": "date", "op": "in", "values": ["2026-12-02"]}]
x = pulse.s.post(pulse.B + "/api/v1/bi/query", json={"dataset": DS, "dims": v["dims"], "measures": v["measures"], "filters": f, "limit": 100})
j = x.json()["data"]
print([c if isinstance(c, str) else c.get("key") for c in j.get("columns", [])])
for r in j["rows"]:
    if r[0] in ("1100", "1102", "1105"):
        print(r)
