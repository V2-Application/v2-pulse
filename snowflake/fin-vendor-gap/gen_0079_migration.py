# Writes db/migrations/0079_fin_creditor_gap_fit_screen.sql (run from the repo root).
# CREDITOR GAP REPORT tables ran below the window, so the page scrolled (user, 30-Dec-2026: "the table is more in the
# view means the scroll is down keep the whole table in one view"). Every table that can be taller than the window
# (vendor + detail tables on each tab, the gap x status table on SUMMARY) gets fitScreen: its box ends at the bottom of
# the window and the table scrolls inside it (header, Total row and first column frozen), as GRC DONE BUT PI PENDING.
# The small status tables (2 to 6 rows) and the 10-row SUMMARY table already fit and stay as they are.
# The definition is 0076's (gen_0076_migration.py) with fitScreen added; 0077 only renamed the report.
import json, os, subprocess, sys, tempfile

RID = "29d37443-0bb7-4e4b-8448-bd4681f4f271"
here = os.path.dirname(os.path.abspath(__file__))
tmp = os.path.join(tempfile.gettempdir(), "fin_vendor_gap_def.json")
m76 = os.path.join("db", "migrations", "0076_fin_vendor_gap.sql")
raw = open(m76, "rb").read()   # gen_0076 rewrites it (LF); put the checkout's bytes back afterwards
subprocess.run([sys.executable, os.path.join(here, "gen_0076_migration.py")], check=True,
               env=dict(os.environ, DEF_JSON=tmp), stdout=subprocess.DEVNULL)
same = open(m76, encoding="utf-8").read() == raw.decode("utf-8").replace("\r\n", "\n")
open(m76, "wb").write(raw)
assert same, "gen_0076_migration.py no longer writes the applied 0076"
D = json.load(open(tmp, encoding="utf-8"))
definition = D["report"]["definition"]

FIT = []
for p in definition["pages"]:
    for v in p["visuals"]:
        if v["type"] == "table" and (v["id"].endswith(("v", "d")) or v["id"] == "vg01"):
            v["fitScreen"] = True
            FIT.append(v["id"])
assert len(FIT) == 20, FIT   # SUMMARY vg01 + 10 detail + 9 vendor tables (09 has no vendor table)

J = json.dumps(definition, ensure_ascii=False)
assert "$json$" not in J
sql = f"""-- 30-Dec-2026 (Finance, Dhyanu): CREDITOR GAP REPORT, each long table fits the window (user: "the table is more in
-- the view means the scroll is down keep the whole table in one view").
-- fitScreen on the {len(FIT)} tables that can be taller than the window: the vendor and detail table of every tab and the
-- gap x status table on SUMMARY. The box ends at the bottom of the window and the table scrolls inside it, with its
-- header, Total row and first column frozen (as GRC DONE BUT PI PENDING, 0060). The small status tables are unchanged.
-- Only the definition of report {RID} changes (made by gen_0079_migration.py from 0076's). Safe to re-run.

update bi.report
   set definition = $json${J}$json$, updated_at = now()
 where id = '{RID}';
"""
out = os.path.join("db", "migrations", "0079_fin_creditor_gap_fit_screen.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    D["report"]["definition"] = definition
    json.dump(D, open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out, "fitScreen:", ", ".join(FIT))
