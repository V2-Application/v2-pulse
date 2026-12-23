"""26-11: 1.3 TTL-HUB now one line per hub (1.01 PATNA-HUB ...). Fix the rtab title text. Login via env PE/PP."""
import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
DASH = "05fa15fe-8cd7-4ee0-a1b8-50304c088719"
rep = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{DASH}").json()["data"]
body = {x: rep[x] for x in ("name", "description", "category", "visibility", "status", "dataset", "audience_roles")}
d = rep["definition"]
for p in d["pages"]:
    for v in p["visuals"]:
        if v["id"] == "rtab":
            v["title"] = v["title"].replace("each split 1 DB03 / 2 OTHERS HUB", "one line per hub by name (x.01 PATNA-HUB first, then A-Z; hubs not active in the MIS store master = OTHERS)")
            print(v["title"][:400])
body["definition"] = d
pulse.call("PUT", f"/api/v1/bi/reports/{DASH}", body)
