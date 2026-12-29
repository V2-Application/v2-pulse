"""29-Dec-2026: Loss & Prevention (AUDIT) report names and column headers in upper case."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.join(HERE, "..", "..", "..", "pulse", "modules")
WEB = os.path.join(HERE, "..", "..", "..", "web", "src", "pages", "reports", "Viewer.tsx")


def _spec(name):
    with open(os.path.join(MOD, name), encoding="utf-8") as fh:
        return json.load(fh)


def test_pack_titles_and_headers_upper():
    for name in ("audx_spec.json", "cctvx_spec.json"):
        for s in _spec(name)["sheets"]:
            for k in ("title", "link_title"):
                if s.get(k):
                    assert s[k] == s[k].upper(), (name, s["key"], s[k])
            for c in s["columns"]:
                assert c["name"] == c["name"].upper(), (name, s["key"], c["name"])
                for g in c.get("groups") or []:
                    assert g == g.upper(), (name, s["key"], g)


def test_table_reports_upper_for_audit_only():
    with open(WEB, encoding="utf-8") as fh:
        src = fh.read()
    assert 'const upper = r.owner_dept === "AUDIT";' in src
    assert 'upper ? c.name.replace(/_/g, " ").toUpperCase() : c.name' in src
    with open(os.path.join(MOD, "reports.py"), encoding="utf-8") as fh:
        py = fh.read()
    assert 'c.replace("_", " ").upper() for c in cols] if r.get("owner_dept") == "AUDIT" else cols' in py
