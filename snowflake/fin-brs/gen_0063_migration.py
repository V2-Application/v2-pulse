# Writes db/migrations/0063_fin_brs_pnb.sql (run from the repo root).
# 28-Dec-2026 (user: "have the brs gap report against the brs and add the pnb brs too and same gap reports 4"):
#   - PNB-0252 gets the same 5 reports as BOM-7601 (statement + 4 BRS GAP), over PULSE.V_FIN_BRS_PNB_* (fin_brs.sql);
#   - the 5 BOM reports are renamed with "BOM-7601" so the two banks can be told apart (report, dataset, folder link titles);
#   - folder links as 0061: statement in FINANCE > REVENUE > REPORTS, gaps in > GAP REPORTS, all in 00-ALL FINANCE REPORTS.
# The gap-beside-its-report pairs are in pulse/theme/overrides.js (GAP_PAIRS).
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
LINES = {"key": "lines", "label": "LINES", "col": "LINE_NO", "agg": "count", "format": "count", "time_agg": "last"}
AGE = {"key": "age", "label": "DAYS OLD", "col": "AGE_DAYS", "agg": "max", "format": "count", "time_agg": "last"}


def amount(label="AMOUNT"):
    return {"key": "amt", "label": label, "col": "AMOUNT", "agg": "sum", "format": "inr", "time_agg": "last"}


def common():
    return [AS_ON, BANK,
            {"key": "line_no", "label": "S.NO", "col": "LINE_NO", "type": "number", "group": "Line"},
            {"key": "name", "label": "NAME", "col": "NAME", "type": "text", "group": "Line"},
            {"key": "txn_date", "label": "DATE", "col": "TXN_DATE", "type": "date", "group": "Line"},
            {"key": "ref_no", "label": "CHQ / REF NO", "col": "REF_NO", "type": "text", "group": "Line"},
            {"key": "age_bucket", "label": "AGEING", "col": "AGE_BUCKET", "type": "text", "group": "Line"}]


REMARKS = [{"key": "remarks", "label": "REMARKS", "col": "REMARKS", "type": "text", "group": "Line"}]
CLEAR = [{"key": "clearing_date", "label": "CLEARING DATE", "col": "CLEARING_DATE", "type": "text", "group": "Line"}]
S4X = [{"key": "doc_no", "label": "DOCUMENT NUMBER", "col": "DOC_NO", "type": "text", "group": "Line"},
       {"key": "bank_line", "label": "BANK LINE", "col": "BANK_LINE", "type": "text", "group": "Line"},
       {"key": "clearing_doc", "label": "CLEARING DC NO", "col": "CLEARING_DOC", "type": "text", "group": "Line"}]

BANKS = [
    {"acct": "BOM-7601", "title": "BANK OF MAHARASHTRA A/C 60532657601", "code": "fin_brs", "view": "V_FIN_BRS_",
     "gl_in": "2330000174", "gl_out": "2330000172",
     "rid": {"st": "e101050e-be65-4981-af4b-4361be288697", "s1": "6ef0be2c-4ae2-4505-afc1-4fb2aceb5b08",
             "s2": "5c8c0ccb-219a-40b7-a514-a7a0f849f6af", "s3": "1b7b2f76-8773-490c-9adb-a3837a44e40c",
             "s4": "3e720e77-18a6-4349-b9a2-7e6ae947c375"}},
    {"acct": "PNB-0252", "title": "PUNJAB NATIONAL BANK A/C 4615008700000252", "code": "fin_brs_pnb", "view": "V_FIN_BRS_PNB_",
     "gl_in": "2330000133", "gl_out": "2330000132",
     "rid": {"st": "d3f33412-8f54-468f-8e6b-2f66c34f376b", "s1": "25c2ac76-8f14-4eb7-9c10-7c8e02b78293",
             "s2": "224253ad-0fef-46fe-9ce1-bbf03bd46d66", "s3": "53c7a718-c9cd-44d3-874d-e4e51f46b113",
             "s4": "d04b2a61-c974-4843-b8ed-21fdbdb4d620"}},
]

items = []   # (code, rid, name, desc, source, dims, meas, definition, is_gap)
for b in BANKS:
    a = b["acct"]
    st_dims = [AS_ON, BANK,
               {"key": "line_no", "label": "S.NO", "col": "LINE_NO", "type": "number", "group": "BRS"},
               {"key": "particular", "label": "PARTICULARS", "col": "PARTICULAR", "type": "text", "group": "BRS"},
               {"key": "bank_name", "label": "BANK", "col": "BANK_NAME", "type": "text", "group": "BRS"},
               {"key": "requested_by", "label": "RUN", "col": "REQUESTED_BY", "type": "text", "group": "BRS"}]
    st_meas = [{"key": "items", "label": "ITEMS", "col": "ITEMS", "agg": "sum", "format": "count", "time_agg": "last"},
               amount("AMOUNT (Rs.)")]
    st_def = {"pages": [{"name": "BRS", "slicers": SLICERS, "visuals": [dict(
        TABLE, id=("brs0" if a == "BOM-7601" else "brsp0"), title="BANK RECONCILIATION STATEMENT - %s." % b["title"] + NOTE,
        dims=["line_no", "particular"], measures=["items", "amt"], sort={"by": "line_no", "dir": "asc"}, limit=100,
        pageRows=100, totalsTop=False, fullTotals=False)]}]}
    items.append((b["code"] + "_statement", b["rid"]["st"], "BRS %s - BANK RECONCILIATION STATEMENT" % a,
                  "FinanceHUB's BRS for %s: balance as per bank, the 4 gap sections (items + amount), balance as per books, "
                  "SAP in-coming / out-going / main, net balance and the difference, as on each BRS date. Lines of each "
                  "section are in the 4 BRS %s GAP reports." % (a, a),
                  "V2RETAIL.PULSE.%sSTATEMENT" % b["view"], st_dims, st_meas, st_def, False))
    secs = [("s1", "CREDIT RECEIVED BUT ENTRY NOT YET DONE IN BOOKS",
             "Less: credits on the bank statement with no entry yet in SAP books (section 1 of the BRS).", REMARKS, ["remarks"]),
            ("s2", "AMOUNT DEBITED BY BANK ENTRY PENDING IN BOOKS",
             "Add: debits on the bank statement (payments, bank charges, GST) with no entry yet in SAP books (section 2).",
             REMARKS, ["remarks"]),
            ("s3", "CHEQUES DEPOSITED BUT NOT YET CREDITED BY BANK",
             "Add: receipts booked in SAP (incoming G/L %s) not yet credited by the bank (section 3)." % b["gl_in"],
             CLEAR, ["clearing_date"]),
            ("s4", "CHEQUES ISSUED BUT NOT YET PRESENTED FOR PAYMENT",
             "Less: payments booked in SAP (outgoing G/L %s) not yet debited by the bank (section 4). Amounts are negative, "
             "as in the BRS." % b["gl_out"], S4X, ["doc_no", "bank_line", "clearing_doc"])]
    for key, title, desc, extra, extra_keys in secs:
        name = "BRS %s GAP - %s" % (a, title)
        vid = ("brs%s" if a == "BOM-7601" else "brsp%s") % key
        cols = ["line_no", "name", "txn_date", "ref_no"] + extra_keys
        definition = {"pages": [
            {"name": "LINES", "slicers": SLICERS, "visuals": [dict(
                TABLE, id=vid + "a", title=name + ": every line, oldest first." + NOTE, dims=cols,
                measures=["amt", "age"], sort={"by": "txn_date", "dir": "asc"}, limit=5000, pageRows=1000)]},
            {"name": "AGEING", "slicers": SLICERS, "visuals": [dict(
                TABLE, id=vid + "b", title=name + ": lines and amount by age (days from the line date to the BRS date)",
                dims=["age_bucket"], measures=["lines", "amt"], sort={"by": "age_bucket", "dir": "asc"}, limit=10,
                pageRows=10)]}]}
        items.append(("%s_%s" % (b["code"], key), b["rid"][key], name,
                      desc + " From FinanceHUB Bank Reconciliation (%s)." % a,
                      "V2RETAIL.PULSE.%s%s" % (b["view"], key.upper()), common() + extra, [amount(), LINES, AGE],
                      definition, True))

sql = ["""-- 28-Dec-2026 (Finance, Dhyanu; user: "have the brs gap report against the brs and add the pnb brs too and same gap
-- reports 4"). PNB-0252 BRS: the statement + 4 BRS GAP reports, like BOM-7601 (0061), over PULSE.V_FIN_BRS_PNB_* (one
-- bank per view, so each report opens on its own bank's latest BRS). The 5 BOM reports are renamed "BRS BOM-7601 ..." and
-- their folder links retitled. Links: statement in FINANCE > REVENUE > REPORTS, gaps in > GAP REPORTS, all in
-- 00-ALL FINANCE REPORTS. The gaps sit beside their statement through pulse/theme/overrides.js GAP_PAIRS. Safe to re-run.
"""]
for code, rid, name, desc, src, dims, meas, definition, gap in items:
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

update bi.report set name = $t${name}$t$, definition = $json${J(definition)}$json$, description = $t${desc}$t$,
       updated_at = now()
 where id = '{rid}';

insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '{rid}', 'library', $t${name}$t$, $t${desc}$t$, 'Finance', '{code}', $json${J(definition)}$json$,
       'published', '{ROLES}'
 where not exists (select 1 from bi.report where id = '{rid}');
""")

vals = ",\n      ".join("('%s'::uuid, %s)" % (rid, "true" if gap else "false") for _, rid, _, _, _, _, _, _, gap in items)
sql.append("""
-- Folder links (as 0061): new links for PNB; every link of these 10 reports in the dept:FINANCE tree gets the report's
-- current name as its title (the BOM ones were renamed above). Nothing happens without FINANCE > REVENUE.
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
      %s) v(id, g)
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
    update nav.item i set title = x.name
      from nav.folder f
     where f.id = i.folder_id and f.tree = t and i.url ilike '%%/reports/dynamic/' || x.id || '%%' and i.title is distinct from x.name;
  end loop;
end $$;
""" % vals)
out = os.path.join("db", "migrations", "0063_fin_brs_pnb.sql")
open(out, "w", encoding="utf-8", newline="\n").write("".join(sql))
if os.environ.get("DEF_JSON"):
    json.dump([{"dataset": {"code": c, "name": n, "source_object": src, "dimensions": d, "measures": m,
                            "snapshot_dim": "as_on", "scope_column": None}, "report": {"definition": df}}
               for c, rid, n, desc, src, d, m, df, g in items], open(os.environ["DEF_JSON"], "w", encoding="utf-8"), indent=1)
print(out, len(items), "reports")
