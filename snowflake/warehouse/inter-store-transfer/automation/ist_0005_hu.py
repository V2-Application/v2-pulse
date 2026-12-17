"""Daily 0005 PRD HU Inter Store Transfer (task Inter-Store-Transfer-0005-HU-Daily, 14:35 IST): builds the plan with
the default settings (ist_0005_engine.DEFAULTS: size grid, Nov-2026 contribution, 70% pass, 150 km, 10 pc, 30-day sale,
regular IST deducted) and publishes it to PULSE.IST_0005_HU_PLAN / IST_0005_HU_ART_PLAN. The rules live in
ist_0005_engine.py (also used by the portal planner for custom grid selections).
Previous single-file version: ist_0005_hu_bak_singlefile.py. Usage: python ist_0005_hu.py"""
from ist_0005_engine import build, write_tables

res = build()
m = res["meta"]
print({k: m[k] for k in ("hus", "qty", "keep_qty", "send_qty", "rdc_qty", "grid_coverage", "sale_basis", "seconds")})
print(m["outcomes"])
write_tables(res)
print("written")
