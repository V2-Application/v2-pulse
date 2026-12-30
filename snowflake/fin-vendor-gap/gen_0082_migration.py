# Writes db/migrations/0082_fin_creditor_gap_adv_ageing.sql (run from the repo root).
# CREDITOR GAP REPORT tab 04 ADVANCE: the advance ageing buckets as columns (user, 30-Dec-2026: "in advance have the
# ageing columsn there too"), the same 7 buckets as the CREDITORS REPORT ADVANCE AGEING page (days since posting):
# 0-30, 31-60, 61-120, 121-180, 181-365, 366-730, > 730. Data: GOLD.FIN_VENDOR_GAP.ADV_AGE_* (from the creditors
# ADV_AGE_* columns, filled for tabs 04 / 05 / 06 by SP_REFRESH_FIN_VENDOR_GAP).
# The definition = 0081's with the buckets added to the three tab 04 tables.
import json, os, re

RID = "29d37443-0bb7-4e4b-8448-bd4681f4f271"
m81 = open(os.path.join("db", "migrations", "0081_fin_creditor_gap_grc_pi_one_tab.sql"), encoding="utf-8").read()
definition = json.loads(re.search(r"\$json\$(.*)\$json\$", m81, re.S).group(1))

BUCKETS = [("0_30", "0-30"), ("31_60", "31-60"), ("61_120", "61-120"), ("121_180", "121-180"), ("181_365", "181-365"),
           ("366_730", "366-730"), ("over_730", "> 730")]
NEW_MEAS = [{"key": "adv_age_" + k, "label": "Adv " + l, "col": "ADV_AGE_" + k.upper(), "agg": "sum", "format": "inr"}
            for k, l in BUCKETS]
keys = [m["key"] for m in NEW_MEAS]

done = []
for p in definition["pages"]:
    if p["name"] != "04 ADVANCE":
        continue
    for v in p["visuals"]:
        ms = [m for m in v["measures"] if m not in keys]
        i = ms.index("age") if "age" in ms else len(ms)   # buckets before AGE DAYS, after the amounts
        v["measures"] = ms[:i] + keys + ms[i:]
        done.append(v["id"])
assert done == ["vg04s", "vg04v", "vg04d"], done

J = json.dumps(definition, ensure_ascii=False)
JM = json.dumps(NEW_MEAS, ensure_ascii=False)
assert "$json$" not in J + JM
sql = f"""-- 30-Dec-2026 (Finance, Dhyanu): CREDITOR GAP REPORT tab 04 ADVANCE, advance ageing columns (user: "in advance have
-- the ageing columsn there too"): Adv 0-30, 31-60, 61-120, 121-180, 181-365, 366-730, > 730 (days since posting), the
-- buckets of the CREDITORS REPORT ADVANCE AGEING page, on the STATUS, vendor and detail tables of tab 04.
-- Data: GOLD.FIN_VENDOR_GAP.ADV_AGE_* from the creditors ADV_AGE_* columns (SP_REFRESH_FIN_VENDOR_GAP); they add up to
-- the advance (checked 30-Dec: Rs 21,78,68,319.02 on 29-Dec, the same buckets as the creditors report).
-- 1. Dataset fin_vendor_gap: the 7 measures added (kept where they exist). 2. Report {RID}: definition replaced
-- (gen_0082_migration.py: 0081's + the buckets on tab 04). Safe to re-run.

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
out = os.path.join("db", "migrations", "0082_fin_creditor_gap_adv_ageing.sql")
open(out, "w", encoding="utf-8", newline="\n").write(sql)
if os.environ.get("DEF_JSON"):
    json.dump({"new_measures": NEW_MEAS, "report": {"definition": definition}},
              open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out, "tab 04:", ", ".join(done))
