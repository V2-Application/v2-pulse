"""Mirror Pulse masters tree dept:SOURCING (folders + masters) under reports tree custom:mdm > MASTERS (ALL DEPT).
Masters can't sit in report folders, so each master becomes a link to /masters/view/<code>.
Existing links (same URL) anywhere under MASTERS (ALL DEPT) are moved, not duplicated. Re-runnable."""
import json, os, re, sys
import pulse
s, B = pulse.s, pulse.B
TREE, ROOT = "custom:mdm", "259d46f6-5da5-4a09-a0c6-c1e35494c91e"
DRY = "--dry" in sys.argv

mt = s.get(B + "/api/v1/masters/tree", params={"tree": "dept:SOURCING"}).json()["data"]
def rtree():
    return s.get(B + "/api/v1/reports/tree", params={"tree": TREE}).json()["data"]
rt = rtree()
json.dump(rt, open("mdm_tree_before_copy.json", "w"), indent=1)

# report folders under ROOT, keyed (parent_id, NAME)
rfold = {(f.get("parent_id"), f["name"].strip().upper()): f["id"] for f in rt["folders"]}
def under_root(fid):
    by = {f["id"]: f for f in rt["folders"]}
    while fid:
        if fid == ROOT: return True
        fid = by.get(fid, {}).get("parent_id")
    return False

mf = {f["id"]: f for f in mt["folders"]}
fmap = {}
def target(mfid):
    if mfid in fmap: return fmap[mfid]
    f = mf[mfid]
    parent = target(f["parent_id"]) if f.get("parent_id") else ROOT
    key = (parent, f["name"].strip().upper())
    if key not in rfold:
        body = {"tree": TREE, "parent_id": parent, "name": f["name"], "description": f.get("description") or "",
                "sort_order": f.get("sort_order") or 0, "audience_roles": []}
        if DRY:
            rfold[key] = "NEW:" + f["name"]
        else:
            r = s.post(B + "/api/v1/reports/folders", json=body); r.raise_for_status()
            rfold[key] = r.json()["data"]["id"]
        print("folder +", f["name"])
    fmap[mfid] = rfold[key]
    return fmap[mfid]

for f in sorted(mt["folders"], key=lambda f: f.get("sort_order") or 0):
    target(f["id"])

def norm(u): return (u or "").split("?")[0].rstrip("/")
existing = {}
for i in rt["items"]:
    if i["kind"] == "link" and under_root(i.get("folder_id")) and i.get("url"):
        existing.setdefault(norm(i["url"]), i)

moved = created = same = 0
used = set()
for i in mt["items"]:
    if i["kind"] == "master":
        url = f"{B}/masters/view/{i['master']['code']}"
    else:
        url = i.get("url")
    title = i.get("title") or (i.get("master") or {}).get("name")
    tf = fmap[i["folder_id"]]
    ex = existing.get(norm(url))
    if ex:
        used.add(ex["id"])
        if ex["folder_id"] == tf: same += 1; continue
        if not DRY:
            r = s.put(B + f"/api/v1/reports/items/{ex['id']}", json={"folder_id": tf, "sort_order": i.get("sort_order"), "title": title}); r.raise_for_status()
        moved += 1
    else:
        if not DRY:
            r = s.post(B + f"/api/v1/reports/folders/{tf}/items", json={"kind": "link", "url": url, "title": title}); r.raise_for_status()
        created += 1
        print("link +", title)
left = [(i.get("title"), i["url"]) for i in existing.values() if i["id"] not in used]
print(f"moved {moved}, created {created}, already ok {same}")
print("links under MASTERS (ALL DEPT) not in masters tree (left where they are):", left)
