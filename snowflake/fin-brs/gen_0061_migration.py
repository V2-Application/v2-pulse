# Writes db/migrations/0061_fin_brs.sql (run from the repo root).
# BRS (bank reconciliation statement, BOM-7601) as FinanceHUB Bank Reconciliation builds it: the main statement and
# its 4 gap sections, one dataset + one library report each. Data = the lines the FinanceHUB BRS worker saves in
# public.bank_reco_lines, copied to Snowflake by fin_brs_pulse.py (see README.md).
# Folder links: FINANCE > REVENUE (user, 28-Dec-2026).
# Set DEF_JSON=<file> to also write the datasets + definitions as JSON (for bi validators).
import json, os

ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,FINANCE}"
J = lambda o: json.dumps(o, ensure_ascii=False)
TABLE = {"type": "table", "x": 0, "y": 0, "w": 12, "h": 22, "totalsTop": True, "fullTotals": True, "fitScreen": True}
REFRESH = ("Every 30 min 08:00-22:00 IST (fin_brs_pulse.py on the reports PC) from FinanceHUB bank_reco_lines: the latest "
           "done PROD BRS run per as-on date (the after-posting re-run replaces the first run).")
AS_ON = {"key": "as_on", "label": "BRS AS ON", "col": "AS_ON", "type": "date", "group": "BRS"}
BANK = {"key": "bank", "label": "BANK ACCOUNT", "col": "BANK_ACCOUNT", "type": "text", "group": "BRS"}
SLICERS = [{"dim": "as_on", "mode": "range"}, {"dim": "bank"}]
NOTE = (" Opens on the latest BRS date; pick a BRS AS ON date to see an earlier BRS (pick one date - a range shows its "
        "last date).")


def amount(label="AMOUNT"):
    return {"key": "amt", "label": label, "col": "AMOUNT", "agg": "sum", "format": "inr", "time_agg": "last"}


LINES = {"key": "lines", "label": "LINES", "col": "LINE_NO", "agg": "count", "format": "count", "time_agg": "last"}
AGE = {"key": "age", "label": "DAYS OLD", "col": "AGE_DAYS", "agg": "max", "format": "count", "time_agg": "last"}

common = lambda: [
    AS_ON, BANK,
    {"key": "line_no", "label": "S.NO", "col": "LINE_NO", "type": "number", "group": "Line"},
    {"key": "name", "label": "NAME", "col": "NAME", "type": "text", "group": "Line"},
    {"key": "txn_date", "label": "DATE", "col": "TXN_DATE", "type": "date", "group": "Line"},
    {"key": "ref_no", "label": "CHQ / REF NO", "col": "REF_NO", "type": "text", "group": "Line"},
    {"key": "age_bucket", "label": "AGEING", "col": "AGE_BUCKET", "type": "text", "group": "Line"},
]

SECTIONS = [
    ("s1", "6ef0be2c-4ae2-4505-afc1-4fb2aceb5b08", "BRS GAP - CREDIT RECEIVED BUT ENTRY NOT YET DONE IN BOOKS",
     "Less: credits on the bank statement with no entry yet in SAP books (section 1 of the BRS).",
     [{"key": "remarks", "label": "REMARKS", "col": "REMARKS", "type": "text", "group": "Line"}], ["remarks"]),
    ("s2", "5c8c0ccb-219a-40b7-a514-a7a0f849f6af", "BRS GAP - AMOUNT DEBITED BY BANK ENTRY PENDING IN BOOKS",
     "Add: debits on the bank statement (payments, bank charges, GST) with no entry yet in SAP books (section 2).",
     [{"key": "remarks", "label": "REMARKS", "col": "REMARKS", "type": "text", "group": "Line"}], ["remarks"]),
    ("s3", "1b7b2f76-8773-490c-9adb-a3837a44e40c", "BRS GAP - CHEQUES DEPOSITED BUT NOT YET CREDITED BY BANK",
     "Add: receipts booked in SAP (incoming G/L 2330000174) not yet credited by the bank (section 3).",
     [{"key": "clearing_date", "label": "CLEARING DATE", "col": "CLEARING_DATE", "type": "text", "group": "Line"}],
     ["clearing_date"]),
    ("s4", "3e720e77-18a6-4349-b9a2-7e6ae947c375", "BRS GAP - CHEQUES ISSUED BUT NOT YET PRESENTED FOR PAYMENT",
     "Less: payments booked in SAP (outgoing G/L 2330000172) not yet debited by the bank (section 4). Amounts are "
     "negative, as in the BRS.",
     [{"key": "doc_no", "label": "DOCUMENT NUMBER", "col": "DOC_NO", "type": "text", "group": "Line"},
      {"key": "bank_line", "label": "BANK LINE", "col": "BANK_LINE", "type": "text", "group": "Line"},
      {"key": "clearing_doc", "label": "CLEARING DC NO", "col": "CLEARING_DOC", "type": "text", "group": "Line"}],
     ["doc_no", "bank_line", "clearing_doc"]),
]

items = []   # (code, rid, name, desc, source, dims, meas, definition)

st_dims = [AS_ON, BANK,
           {"key": "line_no", "label": "S.NO", "col": "LINE_NO", "type": "number", "group": "BRS"},
           {"key": "particular", "label": "PARTICULARS", "col": "PARTICULAR", "type": "text", "group": "BRS"},
           {"key": "bank_name", "label": "BANK", "col": "BANK_NAME", "type": "text", "group": "BRS"},
           {"key": "requested_by", "label": "RUN", "col": "REQUESTED_BY", "type": "text", "group": "BRS"}]
st_meas = [{"key": "items", "label": "ITEMS", "col": "ITEMS", "agg": "sum", "format": "count", "time_agg": "last"},
           amount("AMOUNT (Rs.)")]
st_def = {"pages": [{"name": "BRS", "slicers": SLICERS, "visuals": [dict(
    TABLE, id="brs0", title="BANK RECONCILIATION STATEMENT - BANK OF MAHARASHTRA A/C 60532657601." + NOTE,
    dims=["line_no", "particular"], measures=["items", "amt"], sort={"by": "line_no", "dir": "asc"}, limit=100,
    pageRows=100, totalsTop=False, fullTotals=False)]}]}
items.append(("fin_brs_statement", "e101050e-be65-4981-af4b-4361be288697", "BRS - BANK RECONCILIATION STATEMENT",
              "FinanceHUB's BRS for BOM-7601: balance as per bank, the 4 gap sections (items + amount), balance as per "
              "books, SAP in-coming / out-going / main, net balance and the difference, as on each BRS date. Lines of "
              "each section are in the 4 BRS GAP reports.",
              "V2RETAIL.PULSE.V_FIN_BRS_STATEMENT", st_dims, st_meas, st_def))

for key, rid, name, desc, extra, extra_keys in SECTIONS:
    dims = common() + extra
    meas = [amount(), LINES, AGE]
    cols = ["line_no", "name", "txn_date", "ref_no"] + extra_keys
    definition = {"pages": [
        {"name": "LINES", "slicers": SLICERS, "visuals": [dict(
            TABLE, id="brs%sa" % key, title=name + ": every line, oldest first." + NOTE, dims=cols,
            measures=["amt", "age"], sort={"by": "txn_date", "dir": "asc"}, limit=5000, pageRows=1000)]},
        {"name": "AGEING", "slicers": SLICERS, "visuals": [dict(
            TABLE, id="brs%sb" % key, title=name + ": lines and amount by age (days from the line date to the BRS date)",
            dims=["age_bucket"], measures=["lines", "amt"], sort={"by": "age_bucket", "dir": "asc"}, limit=10,
            pageRows=10)]},
    ]}
    items.append(("fin_brs_" + key, rid, name, desc + " From FinanceHUB Bank Reconciliation (BOM-7601).",
                  "V2RETAIL.PULSE.V_FIN_BRS_" + key.upper(), dims, meas, definition))

sql = ["""-- 28-Dec-2026 (Finance, Dhyanu): BRS in V2Pulse - the main statement and its 4 gap reports, exactly as FinanceHUB
-- Bank Reconciliation builds them for BOM-7601 (finance's BRS BOM.xlsx + the 4 gap files = sections of that BRS).
-- Data: the FinanceHUB BRS worker saves each BRS's lines in FinanceHUB public.bank_reco_lines; snowflake/fin-brs/
-- fin_brs_pulse.py copies the latest done PROD run per as-on date to GOLD.FIN_BRS_RUN / GOLD.FIN_BRS_LINE, read
-- through PULSE.V_FIN_BRS_STATEMENT and PULSE.V_FIN_BRS_S1..S4. snapshot_dim = BRS AS ON, so each report opens on
-- the latest BRS; a date picks an earlier one.
-- Linked in FINANCE > REVENUE > REPORTS (statement) and > GAP REPORTS (4 gaps) + 00-ALL FINANCE REPORTS. Safe to re-run.
"""]
for code, rid, name, desc, src, dims, meas, definition in items:
    for s in (J(dims), J(meas), J(definition), desc, name):
        assert "$json$" not in s and "$t$" not in s
    sql.append(f"""
-- {name}
insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('{code}', $t${name}$t$, $t${desc}$t$, '{src}',
        $json${J(dims)}$json$,
        $json${J(meas)}$json$,
        'as_on', null, $t${REFRESH}$t$, 'live', '{ROLES}', 900)
on conflict (code) do update set name = excluded.name, description = excluded.description,
    source_object = excluded.source_object, dimensions = excluded.dimensions, measures = excluded.measures,
    snapshot_dim = excluded.snapshot_dim, refresh_note = excluded.refresh_note, updated_at = now();

update bi.report set definition = $json${J(definition)}$json$, description = $t${desc}$t$, updated_at = now()
 where id = '{rid}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{rid}', 'library', $t${name}$t$, $t${desc}$t$, 'Finance', '{code}', $json${J(definition)}$json$,
       'published', '{ROLES}'
 where not exists (select 1 from bi.report where id = '{rid}');
""")

NAV = """
-- Folder links (user, 28-Dec-2026: "put the brs in FINANCE > revenue"), the way REVENUE keeps main reports and
-- gap reports apart (0048): the statement in FINANCE > REVENUE > REPORTS, the 4 gap reports in
-- FINANCE > REVENUE > GAP REPORTS (each folder created when missing), all 5 in 00-ALL FINANCE REPORTS.
-- Only the dept:FINANCE reports tree is written. Nothing happens without FINANCE > REVENUE. Safe to re-run.
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  fin_id uuid;
  rev    record;
  rep_id uuid;
  gap_id uuid;
  all_id uuid;
  x      record;
  dest   uuid;
  ord    int;
begin
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is null then
    return;
  end if;
  select id, path into rev from nav.folder
   where section = 'reports' and tree = t and parent_id = fin_id and upper(btrim(name)) = 'REVENUE' and not is_archived;
  if rev.id is null then
    return;
  end if;
  select id into rep_id from nav.folder
   where section = 'reports' and tree = t and parent_id = rev.id and lower(btrim(name)) = 'reports' and not is_archived;
  if rep_id is null then
    rep_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (rep_id, 'reports', t, rev.id, 'REPORTS', 'Revenue finance reports.', rev.path || rep_id || '/', 120);
  end if;
  select id into gap_id from nav.folder
   where section = 'reports' and tree = t and parent_id = rev.id and lower(btrim(name)) = 'gap reports' and not is_archived;
  if gap_id is null then
    gap_id := gen_random_uuid();
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (gap_id, 'reports', t, rev.id, 'GAP REPORTS', 'Revenue gap reports.', rev.path || gap_id || '/', 121);
  end if;
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;

  for x in select r.id, r.name, v.g from (values
      ('%(st)s'::uuid, false), ('%(s1)s'::uuid, true), ('%(s2)s'::uuid, true),
      ('%(s3)s'::uuid, true), ('%(s4)s'::uuid, true)) v(id, g)
      join bi.report r on r.id = v.id and r.visibility = 'library'
  loop
    dest := case when x.g then gap_id else rep_id end;
    select coalesce(max(sort_order), 0) + 1 into ord from nav.item where folder_id = dest;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select dest, 'link', base || x.id, x.name, ord
     where not exists (select 1 from nav.item i where i.folder_id = dest and i.url ilike '%%/reports/dynamic/' || x.id || '%%');
    if all_id is not null then
      select coalesce(max(sort_order), 0) + 1 into ord from nav.item where folder_id = all_id;
      insert into nav.item (folder_id, kind, url, title, sort_order)
      select all_id, 'link', base || x.id, x.name, ord
       where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%%/reports/dynamic/' || x.id || '%%');
    end if;
  end loop;
end $$;
""" % {"st": items[0][1], "s1": items[1][1], "s2": items[2][1], "s3": items[3][1], "s4": items[4][1]}
sql.append(NAV)
out = os.path.join("db", "migrations", "0061_fin_brs.sql")
open(out, "w", encoding="utf-8", newline="\n").write("".join(sql))
if os.environ.get("DEF_JSON"):
    json.dump([{"dataset": {"code": c, "name": n, "source_object": src, "dimensions": d, "measures": m,
                            "snapshot_dim": "as_on", "scope_column": None}, "report": {"definition": df}}
               for c, rid, n, desc, src, d, m, df in items], open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out)
