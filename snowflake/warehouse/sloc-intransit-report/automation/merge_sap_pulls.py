"""Merge sap_read_table JSON results (MCP tool-results files) into one CSV, deduped on VENUM (VEPO: VENUM+VEPOS, others: first column).
Usage: python merge_sap_pulls.py <out.csv> <json> [<json> ...]"""
import sys, json, csv

out, rows, cols = {}, 0, None
for p in sys.argv[2:]:
    d = json.load(open(p, encoding="utf-8"))
    if "rows" not in d:
        sys.exit(f"{p}: no rows: {str(d)[:300]}")
    cols = cols or d["columns"]
    key = ("VENUM", "VEPOS") if "VEPOS" in cols else ("VENUM",) if "VENUM" in cols else (cols[0],)
    for r in d["rows"]:
        out[tuple(r[k] for k in key)] = r
    rows += len(d["rows"])
    print(p.rsplit("-", 1)[-1], len(d["rows"]))
with open(sys.argv[1], "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(out.values())
print(f"{rows} rows read, {len(out)} unique -> {sys.argv[1]}")
