# Writes db/migrations/0081_fin_creditor_gap_grc_pi_one_tab.sql (run from the repo root).
# CREDITOR GAP REPORT: the two GRC vs PI tabs (02 qty pending, 03 value mismatch) become one tab 02 GRC VS PI, with
# PI NO, GRC / PI qty and GRC / PI value on every row (user, 30-Dec-2026: "the grc vs pi it has 2 tabs qnty and value
# have them in one and have pi no too with the value and qnty").
# The data keeps its two gap types (02 GRC VS PI PENDING, 03 GRC VS PI VALUE MISMATCH): the tab filters on both, so
# the live report keeps working while this is in dev only. The definition = 0079's + 0080's PI NO columns + this merge.
import copy, json, os, re

RID = "29d37443-0bb7-4e4b-8448-bd4681f4f271"
m79 = open(os.path.join("db", "migrations", "0079_fin_creditor_gap_fit_screen.sql"), encoding="utf-8").read()
definition = json.loads(re.search(r"\$json\$(.*)\$json\$", m79, re.S).group(1))


def add_dim(defn, ids, nd, af):   # same edit as 0080's pg_temp.fin_add_dim
    for p in defn["pages"]:
        for v in p.get("visuals") or []:
            if v.get("id") in ids and isinstance(v.get("dims"), list) and nd not in v["dims"]:
                v["dims"].insert(v["dims"].index(af) + 1 if af in v["dims"] else len(v["dims"]), nd)


add_dim(definition, ["vg02d", "vg05d"], "pi_no", "grc_date")          # 0080
add_dim(definition, ["vg04d", "vg06d", "vg10d"], "pi_no", "po_no")
add_dim(definition, ["vg07d", "vg08d"], "pi_no", "doc_no")

pages = definition["pages"]
names = [p["name"] for p in pages]
i2, i3 = names.index("02 GRC VS PI"), names.index("03 GRC VS PI VALUE")
TABLE = {"type": "table", "x": 0, "w": 12, "totalsTop": True, "fullTotals": True}
merged = {
    "name": "02 GRC VS PI",
    "slicers": copy.deepcopy(pages[i2]["slicers"]),
    "filters": [{"dim": "gap_type", "op": "in", "values": ["02 GRC VS PI PENDING", "03 GRC VS PI VALUE MISMATCH"]}],
    "visuals": [
        dict(TABLE, id="vg02s", y=0, h=6, limit=50,
             title="02 GRC VS PI: GRCs (MIGO) not yet fully invoiced (NO PI / PART PI) and invoiced GRCs whose PI qty or "
                   "value differs from the GRC (more than Rs 10 and 1%)",
             dims=["gap_status"], measures=["rows", "vendors", "grc_q", "pi_q", "pend_q", "grc_v", "pi_v", "gap_v"],
             sort={"by": "gap_v", "dir": "desc"}, absSort="gap_v"),
        dict(TABLE, id="vg02v", y=6, h=10, limit=1000, pageRows=1000, fitScreen=True,
             title="Vendors (biggest first, 1,000 max; totals are for all)",
             dims=["vendor_code", "vendor_name", "division"],
             measures=["rows", "grc_q", "pi_q", "pend_q", "grc_v", "pi_v", "gap_v", "age"],
             sort={"by": "gap_v", "dir": "desc"}, absSort="gap_v"),
        dict(TABLE, id="vg02d", y=16, h=14, limit=1000, pageRows=1000, fitScreen=True,
             title="Detail with PI NO, qty and value (biggest gap first, 1,000 rows max; totals are for all): pick a "
                   "vendor or click a status",
             dims=["gap_status", "grc_no", "grc_date", "pi_no", "pi_date", "po_no", "po_type", "vendor_code",
                   "vendor_name", "division", "sub_division", "maj_cat", "vendor_inv_no", "age_group", "remarks"],
             measures=["grc_q", "pi_q", "pend_q", "grc_v", "pi_v", "gap_v", "age"],
             sort={"by": "gap_v", "dir": "desc"}, absSort="gap_v"),
    ]}
pages[i2] = merged
del pages[i3]
assert [p["name"] for p in pages][:3] == ["SUMMARY", "01 PO VS GRC", "02 GRC VS PI"] and len(pages) == 10

J = json.dumps(definition, ensure_ascii=False)
assert "$json$" not in J
sql = f"""-- 30-Dec-2026 (Finance, Dhyanu): CREDITOR GAP REPORT, one GRC VS PI tab (user: "the grc vs pi it has 2 tabs qnty and
-- value have them in one and have pi no too with the value and qnty").
-- Tabs 02 (GRC vs PI pending: NO PI / PART PI by qty) and 03 (GRC vs PI value mismatch) are now one tab 02 GRC VS PI:
-- a STATUS table, a vendor table and a detail table with PI NO, PI DATE, GRC / PI / pending qty, GRC / PI value and the
-- gap value on every row. The data keeps its two gap types; the tab filters on both. PART PI rows get their PI value
-- from the PO history (SP_REFRESH_FIN_VENDOR_GAP). Other tabs unchanged (with 0079's fitScreen and 0080's PI NO).
-- Replaces the definition of report {RID} (made by gen_0081_migration.py). Safe to re-run.

update bi.report
   set definition = $json${J}$json$, updated_at = now()
 where id = '{RID}';
"""
out = os.path.join("db", "migrations", "0081_fin_creditor_gap_grc_pi_one_tab.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump({"report": {"definition": definition}}, open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out, "pages:", ", ".join(p["name"] for p in pages))
