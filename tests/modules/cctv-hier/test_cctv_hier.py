"""CCTV MONITORING REPORT: territory / zone / cluster code and name as the first columns of every place-wise sheet (23-Dec-2026)."""
import json
import os

import pytest

SPEC = os.path.join(os.path.dirname(__file__), "..", "..", "..", "pulse", "modules", "cctvx_spec.json")
NEW = ["TERRITORY", "TERRITORY NAME", "ZONE", "ZONE NAME", "CLUSTER", "CLUSTER NAME"]


@pytest.fixture(scope="module")
def spec():
    return json.load(open(SPEC, encoding="utf-8"))


def shown(s):
    return [c["name"] for c in s["columns"] if not c.get("omit")]


def test_store_sheets_start_with_the_six_hierarchy_columns(spec):
    for s in spec["sheets"]:
        if (s.get("hier_join") or {}).get("by") == "store":
            assert shown(s)[1:7] == NEW, s["key"]
            assert shown(s).count("ZONE") == 1 and shown(s).count("CLUSTER") == 1, s["key"]


def test_zone_and_cluster_sheets(spec):
    sh = {s["key"]: s for s in spec["sheets"]}
    assert shown(sh["REGION"])[:4] == NEW[:4] and "CLUSTER" not in shown(sh["REGION"])
    assert shown(sh["CLUSTER"])[:6] == NEW
    assert sh["REGION"]["title"] == "CCTV - Zone Wise"


def test_company_wide_sheets_unchanged(spec):
    for s in spec["sheets"]:
        if s["key"] in ("SUMMARY", "LOC", "EMP", "PARAM"):
            assert not s.get("hier_join") and "TERRITORY" not in shown(s)


def test_hier_join_sql(spec, monkeypatch):
    sopchk = pytest.importorskip("pulse.modules.sopchk")
    sh = {s["key"]: s for s in spec["sheets"]}
    sql = sopchk._hier_join("DB.CCTVX_STORE", sh["STORE"], spec)
    assert "left join (select ST K, ZONE H1" in sql and "h.K = upper(trim(to_varchar(x.C004)))" in sql
    sql = sopchk._hier_join("DB.CCTVX_REGION", sh["REGION"], spec)
    assert "group by REGION" in sql and "x.C001, h.H1) H1" in sql   # H1 first: the TTL row keeps its label there


def test_territory_and_zone_wise_replace_region_wise(spec):
    """24-Dec-2026: the app has no regions - TERRITORY-WISE (rolled up from the zone rows) and ZONE-WISE, no REGION-WISE tab."""
    sh = {s["key"]: s for s in spec["sheets"]}
    tabs = [s["sheet"] for s in spec["sheets"]]
    assert "REGION-WISE-DISC-RPT" not in tabs
    assert tabs.index("TERRITORY-WISE-DISC-RPT") + 1 == tabs.index("ZONE-WISE-DISC-RPT")
    t = sh["TERRITORY"]
    assert t["terr_roll"] and t["table"] == "CCTVX_REGION" and shown(t)[:2] == ["TERRITORY", "TERRITORY NAME"]
    assert "ZONE" not in shown(t) and "COMP%" in shown(t)


def test_terr_roll_sql(spec):
    sopchk = pytest.importorskip("pulse.modules.sopchk")
    sql = sopchk._terr_roll("DB.CCTVX_REGION", None, spec)
    assert "group by 1)" in sql and "g.C007 / nullif(g.C006, 0) C009" in sql and "CCTVX_META" in sql
    sql = sopchk._terr_roll("DB.CCTVX_REGION_H", "2026-12-23", spec)
    assert "group by 1, x.AS_OF" in sql and "g.AS_OF" in sql
