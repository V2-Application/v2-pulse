"""Retail Operations reports: the app's org hierarchy is Territory > Zone > (Region switched off) > Cluster (2026-12-02, user):
REGION and RM NAME columns go, a TERRITORY column comes before ZONE, REGION WISE sheets become TERRITORY WISE.

The report builds put the territory code in the column that held REGION (same table layout, so the dated _H copies keep working);
this rewrites a V2Pulse sheet spec to match. Idempotent: run it on a spec any number of times.

  * REGION / REG column  -> named TERRITORY, moved to just before ZONE when it was after ZONE (clicks remapped)
  * RM / RM NAME / RM_NM -> "omit": true (kept in the data: positions and TOTAL labels stay; not shown, not exported)
  * REGION WISE / REG WISE sheet -> TERRITORY WISE; its ZONE / ZONAL HEAD columns hidden (a territory has several zones)

  python territory_layout.py eyn_spec.json prodx_spec.json ...   (rewrites the files)  or  apply(spec) from a generator.
"""
import json
import re
import sys

REG = {"REGION", "REG"}
RMN = {"RM", "RM NAME", "RM_NM", "REG MANAGER", "REGION MANAGER"}
ZMN = {"ZONAL HEAD", "ZM", "ZM_NM", "ZM NAME", "ZH"}


def _n(x):
    return " ".join(str(x).split()).upper()


def _remap_click(click, src_map=None, dst_map=None):
    """A sheet's click spec: source column indexes (values, "{n}" templates, "cols" keys) through src_map, target ones (map / set keys)
    through dst_map (the target sheet's map; None = unchanged)."""
    s = (lambda i: src_map.get(int(i), int(i))) if src_map else (lambda i: int(i))

    def sv(v):
        if isinstance(v, list):
            return [sv(x) for x in v]
        if isinstance(v, int):
            return s(v)
        if isinstance(v, str):
            return re.sub(r"\{(\d+)\}", lambda m: "{%d}" % s(m.group(1)), v)
        return v

    def one(c, dmap):
        d = (lambda k: str(dmap.get(int(k), int(k)))) if dmap else (lambda k: k)
        out = dict(c)
        if "map" in c:
            out["map"] = {d(k): sv(v) for k, v in c["map"].items()}
        if "set" in c:
            out["set"] = {d(k): v for k, v in c["set"].items()}
        if "when" in c:
            out["when"] = {str(s(k)): v for k, v in c["when"].items()}
        return out

    res = dict(click)
    if "row" in click:
        res["row"] = one(click["row"], dst_map(click["row"]["sheet"]) if dst_map else None)
    if "cols" in click:
        res["cols"] = {str(s(k)): one(v, dst_map(v["sheet"]) if dst_map else None) for k, v in click["cols"].items()}
    return res


def apply(spec):
    moves = {}   # sheet key -> {old index: new index}
    for s in spec["sheets"]:
        cols = s["columns"]
        names = [_n(c["name"]) for c in cols]
        for i, n in enumerate(names):
            if n in RMN:
                cols[i]["omit"] = True
        ri = next((i for i, n in enumerate(names) if n in REG), None)
        if ri is not None:
            cols[ri]["name"] = "TERRITORY"
            zi = next((i for i, n in enumerate(names) if n == "ZONE"), None)
            if zi is not None and zi < ri:
                c = cols.pop(ri)
                cols.insert(zi, c)
                moves[s["key"]] = {**{i: i + 1 for i in range(zi, ri)}, ri: zi}
        sh = _n(s.get("sheet", ""))
        if sh in ("REGION WISE", "REG WISE", "REGION"):
            s["sheet"] = "TERRITORY WISE"
            s["title"] = re.sub(r"(?i)\bregion\b|\breg\b", "Territory", s.get("title", ""))
            for c in cols:
                if _n(c["name"]) in {"ZONE"} | ZMN:
                    c["omit"] = True
    if moves:
        for s in spec["sheets"]:
            if s.get("click"):
                s["click"] = _remap_click(s["click"], moves.get(s["key"]), lambda k: moves.get(k))
    # the TERRITORY WISE tab before the ZONE WISE tab of its group (2026-12-02 user: Territory > Zone > Cluster)
    sheets = spec["sheets"]
    for t in [s for s in sheets if s.get("sheet") == "TERRITORY WISE"]:
        ti = sheets.index(t)
        zi = next((i for i, s in enumerate(sheets) if (s.get("group") or "") == (t.get("group") or "")
                   and re.search(r"\bZONE\b", _n(s.get("sheet", ""))) and not re.search(r"\bZONE\b", _n(t.get("sheet", "")))), None)
        if zi is not None and zi < ti:
            sheets.insert(zi, sheets.pop(ti))
    return spec


if __name__ == "__main__":
    for f in sys.argv[1:]:
        with open(f, encoding="utf-8") as fh:
            sp = json.load(fh)
        apply(sp)
        with open(f, "w", encoding="utf-8") as fh:
            json.dump(sp, fh, indent=1, ensure_ascii=False)
        print(f, "ok")
