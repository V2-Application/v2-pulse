"""Compact "Last refreshed" on every V2Pulse WAREHOUSE dashboard (user 2026-10-16: "add last refresh in all report, but
dont take too much space").

Pulse needs at least one measure per visual. The tile was a KPI, but the Pulse KPI card does Number(value), so the text
showed blank (user 16-10: "last refreshed date and time still not showing"); it is now a one-cell TABLE visual, whose
measure cells print non-numeric values as text: each dataset gets a measure `refreshed_at` = MAX(LAST_REFRESHED) (the 'DD-MM-YYYY HH24:MI' IST text every
warehouse PULSE view carries). The tile (w=2, KPI height) sits at the right end of each page's KPI row and the KPIs
share the other 10 columns. An older full-width lastref_<page> table row is replaced and the visuals below move up.
Re-runnable. Run with env PE / PP. `--dry` prints only.

2026-10-19 (user: "last refreshed date not visible in dashboard, make it small for view", all SCM dashboards): a Pulse
table card always draws title bar + toolbar + per-column filter row before its first data row, so at h=2 (124px) the
date row was pushed out of view. The tile row is now TILE_H=3 (the KPIs beside it too, so the grid has no holes).
Dashboards in every report tree are scanned; outside dept:WAREHOUSE only those already carrying a lastref tile are
touched.
"""
import json
import re
import sys

import pulse

DRY = "--dry" in sys.argv
TILE_W = 2
TILE_H = 3                                  # smallest height where the date row shows under the filter row
HOME_TREE = "dept:WAREHOUSE"
MEAS = {"key": "refreshed_at", "label": "Last refreshed", "agg": "max", "col": "LAST_REFRESHED", "format": "num",
        "time_agg": "last"}


def tree_keys():
    keys = [HOME_TREE]
    try:
        data = pulse.s.get(pulse.B + "/api/v1/reports/trees").json()["data"]
        for t in (data if isinstance(data, list) else data.get("trees") or data.get("items") or []):
            k = t if isinstance(t, str) else (t.get("tree") or t.get("key") or t.get("code") or t.get("id"))
            if k and k not in keys:
                keys.append(k)
    except Exception as e:
        print("tree list failed, WAREHOUSE only:", e)
    return keys


def dashboards():
    """{dashboard id: (title, tree)} over every report tree."""
    ids = {}
    for key in tree_keys():
        r = pulse.s.get(pulse.B + f"/api/v1/reports/tree?tree={key}")
        if r.status_code != 200:
            continue
        for did, title in tree_dashboards(r.json()["data"]).items():
            ids.setdefault(did, (title, key))
    return ids


def tree_dashboards(tree):
    ids = {}
    for it in tree["items"]:
        code = (it.get("report") or {}).get("code")
        if not code:
            continue
        rep = pulse.s.get(pulse.B + f"/api/v1/reports/{code}").json().get("data") or {}
        m = re.search(r"/reports/dynamic/([0-9a-f-]{36})", rep.get("url") or "")
        if m:
            ids.setdefault(m.group(1), it["title"])
    return ids


def ensure_measure(code, admin):
    ds = next(d for d in admin if d["code"] == code)
    if any(m["key"] == MEAS["key"] for m in ds["measures"]):
        return "has measure"
    if not any(d.get("col") == "LAST_REFRESHED" for d in ds["dimensions"]):
        return "NO LAST_REFRESHED column"
    ds["measures"].append(dict(MEAS))
    if DRY:
        return "would add measure"
    body = {k: v for k, v in ds.items() if k not in ("reports", "updated_at")}
    r = pulse.s.put(pulse.B + f"/api/v1/admin/bi/datasets/{code}", json=body)
    return f"measure added {r.status_code} {r.text[:150]}"


def compact_page(p):
    """Small Last refreshed KPI at the right end of the page's top (KPI) row. Returns True if changed."""
    vs = p["visuals"]
    lr = next((v for v in vs if v["id"].startswith("lastref")), None)
    if lr is not None and lr["type"] == "table" and lr["w"] <= TILE_W and lr.get("totals") is False:
        return grow_row(p, lr)
    others = [v for v in vs if v is not lr]
    if lr is not None:
        if lr["w"] > TILE_W:               # old full-width row: remove it and close the gap
            for v in others:
                if v["y"] > lr["y"]:
                    v["y"] -= lr["h"]
    else:
        lr = {"id": f"lastref_{p['id']}"}
        vs.append(lr)
    for k in ("sort", "limit"):
        lr.pop(k, None)
    lr.update(type="table", title="Last refreshed", dims=[], measures=[MEAS["key"]], totals=False)
    top = min(v["y"] for v in others)
    row = sorted([v for v in others if v["y"] == top], key=lambda v: v["x"])
    span = 12 - TILE_W
    if row and all(v["type"] == "kpi" for v in row):
        base, extra = divmod(span, len(row))   # KPIs share the rest of the row
        x = 0
        for i, k in enumerate(row):
            k["x"], k["w"] = x, base + (1 if i < extra else 0)
            x += k["w"]
        lr.update(x=span, y=top, w=TILE_W, h=max(k["h"] for k in row))
    else:                                  # no KPI row on top: own short row, top right
        for v in others:
            v["y"] += 2
        lr.update(x=span, y=top, w=TILE_W, h=2)
    grow_row(p, lr)
    return True


def grow_row(p, lr):
    """Make the tile's row TILE_H tall (tiles beside it too) and push the rows below down. True if changed."""
    row = [v for v in p["visuals"] if v["y"] == lr["y"] and v["h"] == lr["h"]]
    d = TILE_H - lr["h"]
    if d <= 0:
        return False
    for v in p["visuals"]:
        if v["y"] > lr["y"]:
            v["y"] += d
    for v in row:
        v["h"] = TILE_H
    return True


def main():
    admin = pulse.s.get(pulse.B + "/api/v1/admin/bi/datasets").json()["data"]
    for did, (title, tree) in dashboards().items():
        r = pulse.s.get(pulse.B + f"/api/v1/bi/reports/{did}").json()["data"]
        has_tile = any(v["id"].startswith("lastref") for p in r["definition"]["pages"] for v in p["visuals"])
        if tree != HOME_TREE and not has_tile:
            print(f"{did[:8]} {title[:38]:38} [{tree}] no lastref tile, skipped")
            continue
        json.dump(r, open(f"backup_dash_{did}_lastref_h3.json", "w"), indent=1, default=str)
        msg = ensure_measure(r["dataset"], admin)
        changed = [p["name"] for p in r["definition"]["pages"] if compact_page(p)]
        print(f"{did[:8]} {title[:38]:38} {r['dataset']:22} {msg[:60]} | pages changed {len(changed)}")
        if not changed or DRY:
            continue
        body = {k: r[k] for k in ("name", "category", "visibility", "status", "dataset", "audience_roles", "description")}
        body["definition"] = r["definition"]
        x = pulse.s.put(pulse.B + f"/api/v1/bi/reports/{did}", json=body)
        print("   PUT", x.status_code, x.text[:200])


if __name__ == "__main__":
    main()
