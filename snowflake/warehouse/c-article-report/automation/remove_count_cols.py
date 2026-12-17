"""C-ARTICLE REPORT (user 23-11-2026): remove C-articles, Active and Generic articles from ALL tabs
(measures lines / active / gens, MRST tabs' C-ART = mr_arts): table columns + KPI tiles. KPI row re-flowed,
sorts on a removed measure switched to stock (or first remaining measure). Re-runnable. Needs env PE / PP."""
import json, os, sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import pulse
HERE = os.path.dirname(os.path.abspath(__file__))
DID = json.load(open(os.path.join(HERE, "pulse_c_article_dash.json")))["id"]
DROP = {"lines", "active", "gens", "mr_arts"}

rep = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
json.dump(rep, open(os.path.join(HERE, f"backup_dash_{DID[:8]}_counts.json"), "w"), indent=1)
changed = []
for p in rep["definition"]["pages"]:
    vs = p["visuals"]
    for v in list(vs):
        if not set(v["measures"]) & DROP:
            continue
        keep = [m for m in v["measures"] if m not in DROP]
        if not keep:   # visual showed only removed counts (KPI tiles) -> drop it
            vs.remove(v)
            print(p["id"], "visual removed", v["id"], v.get("title"))
            continue
        v["measures"] = keep
        if v.get("sort") and v["sort"]["by"] in DROP:
            v["sort"] = {"by": next((m for m in ("stock_qty", "mr_ttl_q", "mr_ttl_v") if m in keep), keep[0]), "dir": "desc"}
        changed.append((p, v))
        print(p["id"], v["id"], v.get("title"), "->", keep)
    # re-flow the top KPI row (tiles left of the Last refreshed tile)
    lr = next((v for v in vs if v["id"].startswith("lastref")), None)
    kp = sorted([v for v in vs if v["type"] == "kpi" and v["y"] == 0], key=lambda v: v["x"])
    if kp:
        span = (lr["x"] if lr and lr["y"] == 0 else 12)
        base, extra = divmod(span, len(kp))
        x = 0
        for i, v in enumerate(kp):
            v["x"], v["w"] = x, base + (1 if i < extra else 0)
            x += v["w"]
body = {k: rep[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description", "definition") if k in rep}
print(pulse.call("PUT", f"/api/v1/bi/reports/{DID}", body))
chk = pulse.call("GET", f"/api/v1/bi/reports/{DID}")["data"]
print("left", [(p["id"], v["id"]) for p in chk["definition"]["pages"] for v in p["visuals"] if set(v["measures"]) & DROP])
for p in chk["definition"]["pages"]:
    print(p["id"], p["name"], [(v.get("title"), v["x"], v["w"]) for v in p["visuals"] if v["type"] == "kpi" and v["y"] == 0])
bad = 0
for p, v in changed:
    q = {"dataset": "co_c_article", "dims": v["dims"], "measures": v["measures"], "filters": p.get("filters", []), "limit": 1}
    if v.get("sort"):
        q["sort"] = v["sort"]
    r = pulse.s.post(pulse.B + "/api/v1/bi/query", json=q, timeout=120)
    bad += r.status_code != 200
    print(p["id"], v["id"], r.status_code, "" if r.ok else r.text[:200])
print("BAD", bad)
