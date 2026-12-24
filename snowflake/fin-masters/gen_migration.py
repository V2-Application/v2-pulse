# Writes db/migrations/0054_fin_masters.sql from fin_masters_spec.py (run from the repo root):
#   python snowflake/fin-masters/gen_migration.py [def_dir]
# def_dir (optional): also writes one def_<KEY>.json per master for the validator.
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_masters_spec import MASTERS, ROOT, columns  # noqa: E402

OUT = os.path.join("db", "migrations", "0054_fin_masters.sql")
ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"
# rates / percentages: shown as a column and offered as a filter, never added up
RATE = {"TAX_PCT", "TAX_PCT_AC", "NEW_TAX_RATE", "HSN_TAX_PCT", "INTEREST_RATE", "CMS_CHG", "CONDITION_AMOUNT"}
# counts and sizes, not rupees
PLAIN = {"AREA", "SQ_FT", "NO_OF_COUNTER", "CASH_TOTAL", "CASH_ACTIVE", "CASH_INACTIVE", "PAYTM_TOTAL", "PAYTM_ACTIVE",
         "PAYTM_INACTIVE", "PINE_TOTAL", "PINE_ACTIVE", "PINE_INACTIVE"}
AREA_FOLDER = {"REVENUE": "REVENUE", "EXPENSE": "EXPENSE", "COMMERCIAL": "COMMERCIAL", "TAX": "TAX"}


def rid(m):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "v2pulse/finance-master/" + m["key"]))


def build(m):
    dims, meas, tdims, tmeas = [], [], [], []
    for col, typ, label in columns(m):
        k = col.lower()
        if typ == "num" and col not in RATE:
            meas.append({"key": k, "label": label, "col": col, "agg": "sum",
                         "format": "num" if col in PLAIN else "inr", "time_agg": "sum"})
            tmeas.append(k)
        else:
            dims.append({"key": k, "label": label, "col": col,
                         "type": "date" if typ == "date" else ("number" if typ == "num" else "text"), "group": "Master"})
            tdims.append(k)
    meas.append({"key": "rows", "label": "ROWS", "col": m["key_col"], "agg": "count", "format": "count", "time_agg": "sum"})
    tmeas.append("rows")
    dims.append({"key": "last_refreshed", "label": "LAST REFRESHED", "col": "LAST_REFRESHED", "type": "text", "group": "Time"})
    dims.append({"key": "source_file", "label": "SOURCE FILE", "col": "SOURCE_FILE", "type": "text", "group": "Time"})
    tdims.append("last_refreshed")
    assert len(tdims) <= 25 and len(tmeas) <= 40, (m["key"], len(tdims), len(tmeas))
    title = "%s: finance's master (%s). Masked: bank account / card numbers, phones, e-mail, PAN" % (m["title"], m["src"][0])
    vis = {"id": "mst" + m["key"].lower().replace("_", "")[:10], "type": "table", "title": title, "dims": tdims, "measures": tmeas,
           "sort": {"by": m["key_col"].lower(), "dir": "asc"}, "x": 0, "y": 0, "w": 12, "h": 22, "limit": 5000,
           "pageRows": 1000, "totalsTop": True, "fullTotals": True, "fitScreen": True}
    definition = {"pages": [{"name": m["title"], "slicers": [{"dim": s.lower()} for s in m["slicers"]], "visuals": [vis]}]}
    ds = {"code": "fin_mst_" + m["key"].lower(), "name": "FIN MASTER - " + m["title"],
          "source_object": "V2RETAIL.PULSE.V_FIN_MST_" + m["key"], "dimensions": dims, "measures": meas,
          "snapshot_dim": None, "scope_column": None}
    return ds, definition


def main():
    defdir = sys.argv[1] if len(sys.argv) > 1 else None
    parts = ["""-- 24-Dec-2026 (Finance, Dhyanu): finance's masters in V2Pulse, as listed in finance's index Masters-finance.xlsx
-- (sheets REV / EXP / Commercial / TAX; files in %s).
-- Data: the loader snowflake/fin-masters/fin_masters_gold.py reads each master file, MASKS bank account and card numbers,
-- phone numbers, e-mail and PAN, and loads V2RETAIL.GOLD.FIN_MST_<KEY>, read through V2RETAIL.PULSE.V_FIN_MST_<KEY>.
-- It reloads a master only when its file has changed, and keeps the old rows when a file comes back empty or under half size.
--
-- %d masters with data. Finance's empty masters (MOP, SCRAP, AMC, DEP, EMP, ELECTRICITY, BANKING & FINANCE) and the 4 TAX
-- masters with no file yet are not here; add them to the spec when finance fills them.
-- 1. One dataset fin_mst_<key> and one library report per master (table of every column, the master's filters).
-- 2. Each report is linked in the MASTER folder of the areas the index lists it under (FINANCE > REVENUE / EXPENSE /
--    COMMERCIAL / TAX > MASTER; the folder is created when missing): SITE, GL and T-CODE in all four, the EXP masters in
--    EXPENSE and COMMERCIAL (the index lists the same ones on both). Also linked in 00-ALL FINANCE REPORTS.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run: datasets are refreshed, reports are created once and
--   their pages refreshed, links are added only when missing.
""" % (ROOT, len(MASTERS))]
    links = []
    for n, m in enumerate(MASTERS):
        ds, definition = build(m)
        r = rid(m)
        name = m["title"]
        desc = ("Finance master %s from %s\\%s. Reloaded when the file changes (09:30 and 18:30 IST). Bank account and card "
                "numbers, phones, e-mail and PAN are masked." % (m["title"], ROOT, m["src"][0]))
        J = lambda o: json.dumps(o, ensure_ascii=False)
        for s in (J(ds["dimensions"]), J(ds["measures"]), J(definition), desc, name):
            assert "$json$" not in s and "$t$" not in s
        parts.append("""
-- %(title)s
insert into bi.dataset (code, name, description, source_object, dimensions, measures, snapshot_dim, scope_column,
                        refresh_note, status, audience_roles, cache_seconds)
values ('%(code)s', $t$%(dsname)s$t$, $t$%(desc)s$t$, '%(src)s', $json$%(dims)s$json$, $json$%(meas)s$json$, null, null,
        $t$Loader fin_masters_gold.py at 09:30 and 18:30 IST, when the master file has changed. See LAST REFRESHED.$t$,
        'live', '%(roles)s', 900)
on conflict (code) do update set name = excluded.name, description = excluded.description, source_object = excluded.source_object,
    dimensions = excluded.dimensions, measures = excluded.measures, refresh_note = excluded.refresh_note, updated_at = now();
update bi.report set definition = $json$%(defn)s$json$, description = $t$%(desc)s$t$, updated_at = now() where id = '%(rid)s';
insert into bi.report (id, visibility, name, description, category, dataset_code, definition, status, audience_roles)
select '%(rid)s', 'library', $t$%(name)s$t$, $t$%(desc)s$t$, 'Finance', '%(code)s', $json$%(defn)s$json$, 'published', '%(roles)s'
 where not exists (select 1 from bi.report where id = '%(rid)s');
""" % dict(title=m["title"], code=ds["code"], dsname=ds["name"], desc=desc, src=ds["source_object"], dims=J(ds["dimensions"]),
           meas=J(ds["measures"]), roles=ROLES, defn=J(definition), rid=r, name=name))
        for a in m["areas"]:
            links.append("    ('%s', %d, '%s')" % (AREA_FOLDER[a], 10 * (n + 1), r))
        if defdir:
            json.dump({"dataset": ds, "report": {"definition": definition}},
                      open(os.path.join(defdir, "def_%s.json" % m["key"]), "w", encoding="utf-8"))
    parts.append("""
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  fin_id uuid;
  all_id uuid;
  a      record;
  mst_id uuid;
begin
  create temp table fin_mst (area text, ord int, id uuid) on commit drop;
  insert into fin_mst (area, ord, id) values
%s;

  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is not null then
    for a in select f.id, f.path, upper(btrim(f.name)) as area from nav.folder f
              where f.parent_id = fin_id and not f.is_archived and upper(btrim(f.name)) in ('REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX') loop
      mst_id := null;
      select id into mst_id from nav.folder
       where parent_id = a.id and lower(btrim(name)) in ('master', 'masters') and not is_archived
       order by sort_order limit 1;
      if mst_id is null then
        mst_id := gen_random_uuid();
        insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
        select mst_id, 'reports', t, a.id, 'MASTER', 'Finance masters (finance''s Masters-finance.xlsx).', a.path || mst_id || '/',
               coalesce(min(sort_order), 110) - 10
          from nav.folder where parent_id = a.id and not is_archived;
      end if;
      insert into nav.item (folder_id, kind, url, title, sort_order)
      select mst_id, 'link', base || r.id, r.name, x.ord
        from fin_mst x join bi.report r on r.id = x.id and r.visibility = 'library'
       where x.area = a.area
         and not exists (select 1 from nav.item i where i.folder_id = mst_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
    end loop;
  end if;

  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || r.id, r.name, 900 + x.ord
      from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
  end if;
end $$;
""" % ",\n".join(links))
    open(OUT, "w", encoding="utf-8", newline="\n").write("".join(parts))
    print(OUT, len(MASTERS), "masters")


if __name__ == "__main__":
    main()
