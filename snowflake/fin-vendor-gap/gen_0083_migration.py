# Writes db/migrations/0083_fin_creditor_gap_adv_payable.sql (run from the repo root).
# CREDITOR GAP REPORT advance tabs 04 / 05 / 06: the vendor's PAYABLE and NET CREDITORS from the creditors report (user,
# 30-Dec-2026: "have the paybale and the net creditor in the advance tab"), on the vendor tables. Data:
# GOLD.FIN_VENDOR_GAP.VND_PAYABLE / VND_NET_CREDITORS, on the first row of each vendor in the tab only, so sums count
# each vendor once. Tab 06 detail drops PAYABLE (it was the vendor payable on every row, so its total was overstated).
# The definition = 0082's with these edits.
import json, os, re

RID = "29d37443-0bb7-4e4b-8448-bd4681f4f271"
m82 = open(os.path.join("db", "migrations", "0082_fin_creditor_gap_adv_ageing.sql"), encoding="utf-8").read()
definition = json.loads(re.findall(r"\$json\$(.*?)\$json\$", m82, re.S)[1])

NEW_MEAS = [{"key": "vnd_payable", "label": "PAYABLE (VENDOR)", "col": "VND_PAYABLE", "agg": "sum", "format": "inr"},
            {"key": "vnd_net", "label": "NET CREDITORS (VENDOR)", "col": "VND_NET_CREDITORS", "agg": "sum", "format": "inr"}]
keys = [m["key"] for m in NEW_MEAS]

done = []
for p in definition["pages"]:
    if p["name"][:2] not in ("04", "05", "06"):
        continue
    for v in p["visuals"]:
        if v["id"] == "vg06d":
            v["measures"] = [m for m in v["measures"] if m != "payable"]
            done.append(v["id"] + "-payable")
        if v["id"].endswith("v"):
            ms = [m for m in v["measures"] if m not in keys]
            i = ms.index("advance") + 1
            v["measures"] = ms[:i] + keys + ms[i:]
            done.append(v["id"])
assert done == ["vg04v", "vg05v", "vg06v", "vg06d-payable"], done

J = json.dumps(definition, ensure_ascii=False)
JM = json.dumps(NEW_MEAS, ensure_ascii=False)
assert "$json$" not in J + JM
sql = f"""-- 30-Dec-2026 (Finance, Dhyanu): CREDITOR GAP REPORT advance tabs 04 / 05 / 06, the vendor's PAYABLE and NET CREDITORS
-- from the creditors report on the vendor tables (user: "have the paybale and the net creditor in the advance tab").
-- NET CREDITORS = ADVANCE - PAYABLE, as in the creditors report (negative = we owe the vendor). Data:
-- GOLD.FIN_VENDOR_GAP.VND_PAYABLE / VND_NET_CREDITORS, on one row per vendor per tab, so totals count each vendor once.
-- Tab 06 detail loses PAYABLE (the vendor payable on every row; its total was overstated).
-- 1. Dataset fin_vendor_gap: 2 measures added (kept where they exist). 2. Report {RID}: definition replaced
-- (gen_0083_migration.py: 0082's + these edits). Safe to re-run.

update bi.dataset d
   set measures = d.measures || coalesce((
         select jsonb_agg(n.e order by n.ord) from jsonb_array_elements($json${JM}$json$::jsonb) with ordinality n(e, ord)
          where not exists (select 1 from jsonb_array_elements(d.measures) x where x->>'key' = n.e->>'key')), '[]'::jsonb),
       updated_at = now()
 where d.code = 'fin_vendor_gap' and jsonb_typeof(d.measures) = 'array';

update bi.report
   set definition = $json${J}$json$, updated_at = now()
 where id = '{RID}';
"""
out = os.path.join("db", "migrations", "0083_fin_creditor_gap_adv_payable.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump({"new_measures": NEW_MEAS, "report": {"definition": definition}},
              open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out, ", ".join(done))
