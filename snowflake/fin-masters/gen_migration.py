# Writes a finance-masters migration from fin_masters_spec.py (run from the repo root):
#   python snowflake/fin-masters/gen_migration.py --out db/migrations/00NN_<name>.sql [--nav-only] [def_dir]
# --out: the new migration file (never rewrite an applied one; 0054 and 0055 are applied history).
# --nav-only: only the folder / link block (as in 0055), no datasets or reports.
# --only KEY[,KEY]: datasets / reports for those masters only (the link block always covers every master; links already
#   there are left alone), e.g. 0056 = --only ELECTRICITY.
# def_dir (optional): also writes one def_<KEY>.json per master for the validator.
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fin_masters_spec import MASTERS, ROOT, columns  # noqa: E402

ROLES = "{EXEC,MIS_CENTRAL,PLATFORM,HO_STAFF,FINANCE}"
# rates / percentages: shown as a column and offered as a filter, never added up
RATE = {"TAX_PCT", "TAX_PCT_AC", "NEW_TAX_RATE", "HSN_TAX_PCT", "INTEREST_RATE", "CMS_CHG", "CONDITION_AMOUNT"}
# counts and sizes, not rupees
PLAIN = {"AREA", "SQ_FT", "NO_OF_COUNTER", "CASH_TOTAL", "CASH_ACTIVE", "CASH_INACTIVE", "PAYTM_TOTAL", "PAYTM_ACTIVE",
         "PAYTM_INACTIVE", "PINE_TOTAL", "PINE_ACTIVE", "PINE_INACTIVE"}

# 0055 (history, used by --nav-only): 00-MASTERS with REVENUE / EXPENSE / COMMERCIAL / TAX folders.
# Links: one top folder 00-MASTERS in the dept:FINANCE tree (next to 00-MOTHER DASHBOARD / 00-ALL FINANCE REPORTS),
# with REVENUE / EXPENSE / COMMERCIAL / TAX folders. The per-area FINANCE > <area> > MASTER links of 0054 are removed,
# and a MASTER folder that 0054 created is archived once it is empty. 00-ALL FINANCE REPORTS keeps its links.
NAV_SQL_0055 = """
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  nm    constant text := '00-MASTERS';
  areas constant text[] := array['REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX'];
  top_id   uuid;
  top_path text;
  sub_id   uuid;
  fin_id   uuid;
  all_id   uuid;
  ar       text;
  n        int := 0;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;
  create temp table fin_mst (area text, ord int, id uuid) on commit drop;
  insert into fin_mst (area, ord, id) values
%s;

  -- 1. top folder 00-MASTERS, right after 00-ALL FINANCE REPORTS
  select id, path into top_id, top_path from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(nm) and not is_archived;
  if top_id is null then
    top_id := gen_random_uuid();
    top_path := '/' || top_id || '/';
    insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
    values (top_id, 'reports', t, null, nm, 'Finance masters by area (finance''s Masters-finance.xlsx).', top_path,
            coalesce((select min(sort_order) + 1 from nav.folder
                       where section = 'reports' and tree = t and parent_id is null and not is_archived
                         and lower(btrim(name)) = '00-all finance reports'),
                     (select min(sort_order) - 10 from nav.folder
                       where section = 'reports' and tree = t and parent_id is null and not is_archived),
                     100));
  end if;

  -- 2. REVENUE / EXPENSE / COMMERCIAL / TAX folders inside it, with the master links
  foreach ar in array areas loop
    n := n + 10;
    sub_id := null;
    select id into sub_id from nav.folder where parent_id = top_id and upper(btrim(name)) = ar and not is_archived;
    if sub_id is null then
      sub_id := gen_random_uuid();
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (sub_id, 'reports', t, top_id, ar, '', top_path || sub_id || '/', n);
    end if;
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select sub_id, 'link', base || r.id, r.name, x.ord
      from fin_mst x join bi.report r on r.id = x.id and r.visibility = 'library'
     where x.area = ar
       and not exists (select 1 from nav.item i where i.folder_id = sub_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
  end loop;

  -- 3. take the master links out of FINANCE > <area> > MASTER; archive a MASTER folder 0054 created once it is empty
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;
  if fin_id is not null then
    delete from nav.item i
     using nav.folder m, nav.folder a
     where i.folder_id = m.id and m.parent_id = a.id and a.parent_id = fin_id and not a.is_archived
       and upper(btrim(a.name)) = any(areas) and lower(btrim(m.name)) in ('master', 'masters')
       and exists (select 1 from fin_mst x where i.url ilike '%%/reports/dynamic/' || x.id || '%%');
    update nav.folder m set is_archived = true, updated_at = now()
      from nav.folder a
     where m.parent_id = a.id and a.parent_id = fin_id and upper(btrim(a.name)) = any(areas)
       and lower(btrim(m.name)) = 'master' and not m.is_archived
       and m.description = 'Finance masters (finance''s Masters-finance.xlsx).'
       and not exists (select 1 from nav.item i where i.folder_id = m.id)
       and not exists (select 1 from nav.folder c where c.parent_id = m.id and not c.is_archived);
  end if;

  -- 4. 00-ALL FINANCE REPORTS keeps every master too
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || r.id, r.name, 900 + x.ord
      from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
  end if;
end $$;
"""


# Links (from 0056): every master once, directly in the top folder 00-MASTERS (no area folders; user, 24-Dec). The
# REVENUE / EXPENSE / COMMERCIAL / TAX folders of 0055 inside 00-MASTERS and 00-PROJECT are emptied into their top folder
# and archived; other sub-folders stay. 00-ALL FINANCE REPORTS keeps every master.
NAV_SQL = """
do $$
declare
  t     constant text := 'dept:FINANCE';
  base  constant text := 'https://v2pulse.v2retail.com/reports/dynamic/';
  tops  constant text[] := array['00-MASTERS', '00-PROJECT'];
  k        int;
  top_id   uuid;
  top_path text;
  all_id   uuid;
  kids     uuid[];
  cid      uuid;
  cpath    text;
  g        record;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;
  create temp table fin_mst (area text, ord int, id uuid) on commit drop;
  insert into fin_mst (area, ord, id) values
%s;

  for k in 1 .. 2 loop
    -- top folder: 00-MASTERS right after 00-ALL FINANCE REPORTS, 00-PROJECT right after 00-MASTERS
    top_id := null;
    select id, path into top_id, top_path from nav.folder
     where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(tops[k]) and not is_archived;
    if top_id is null then
      top_id := gen_random_uuid();
      top_path := '/' || top_id || '/';
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (top_id, 'reports', t, null, tops[k],
              case k when 1 then 'Finance masters (finance''s Masters-finance.xlsx).' else 'Finance projects.' end, top_path,
              coalesce((select min(sort_order) + 1 from nav.folder
                         where section = 'reports' and tree = t and parent_id is null and not is_archived
                           and lower(btrim(name)) = case k when 1 then '00-all finance reports' else lower(tops[1]) end),
                       100));
    end if;

    if k = 1 then
      -- every master once, straight in 00-MASTERS
      insert into nav.item (folder_id, kind, url, title, sort_order)
      select top_id, 'link', base || r.id, r.name, x.ord
        from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
       where not exists (select 1 from nav.item i where i.folder_id = top_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
    end if;

    -- the REVENUE / EXPENSE / COMMERCIAL / TAX folders of 0055 inside the top folder: empty them into it, then archive.
    -- Only those four names, so any other sub-folder (also one moved up here) stays a folder.
    select array_agg(id) into kids from nav.folder
     where parent_id = top_id and not is_archived and upper(btrim(name)) in ('REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX');
    foreach cid in array coalesce(kids, '{}'::uuid[]) loop
      select path into cpath from nav.folder where id = cid;
      delete from nav.item i
       where i.folder_id = cid
         and exists (select 1 from nav.item j where j.folder_id = top_id and j.kind = i.kind
                        and coalesce(j.url, '') = coalesce(i.url, '')
                        and coalesce(j.report_id::text, '') = coalesce(i.report_id::text, '')
                        and coalesce(j.portal_id::text, '') = coalesce(i.portal_id::text, ''));
      update nav.item set folder_id = top_id where folder_id = cid;
      for g in select f.id, f.path, f.name from nav.folder f where f.parent_id = cid and not f.is_archived loop
        if not exists (select 1 from nav.folder x where x.parent_id = top_id and not x.is_archived and lower(x.name) = lower(g.name)) then
          update nav.folder set path = top_path || substr(path, length(cpath) + 1), updated_at = now()
           where path like g.path || '%%';
          update nav.folder set parent_id = top_id where id = g.id;
        end if;
      end loop;
      update nav.folder set is_archived = true, updated_at = now()
       where id = cid
         and not exists (select 1 from nav.item i where i.folder_id = cid)
         and not exists (select 1 from nav.folder f where f.parent_id = cid and not f.is_archived);
    end loop;
  end loop;

  -- 00-ALL FINANCE REPORTS keeps every master too
  select id into all_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = '00-all finance reports' and not is_archived;
  if all_id is not null then
    insert into nav.item (folder_id, kind, url, title, sort_order)
    select all_id, 'link', base || r.id, r.name, 900 + x.ord
      from (select id, min(ord) as ord from fin_mst group by id) x join bi.report r on r.id = x.id and r.visibility = 'library'
     where not exists (select 1 from nav.item i where i.folder_id = all_id and i.url ilike '%%/reports/dynamic/' || r.id || '%%');
  end if;
end $$;
"""

# 0055 only: top folder 00-PROJECT (empty area folders), and the MASTER / PROJECT folders inside FINANCE > <area> are
# emptied into 00-MASTERS / 00-PROJECT > <area> and archived (user, 24-Dec: one MASTER and one PROJECT folder on top).
REORG_SQL = """
do $$
declare
  t     constant text := 'dept:FINANCE';
  areas constant text[] := array['REVENUE', 'EXPENSE', 'COMMERCIAL', 'TAX'];
  tops  constant text[] := array['00-MASTERS', '00-PROJECT'];
  kinds constant text[] := array['master', 'project'];
  k        int;
  top_id   uuid;
  top_path text;
  sub_id   uuid;
  sub_path text;
  fin_id   uuid;
  ar       text;
  n        int;
  o        record;
  c        record;
begin
  if not exists (select 1 from nav.folder where section = 'reports' and tree = t and not is_archived) then
    return;
  end if;
  select id into fin_id from nav.folder
   where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = 'finance' and not is_archived;

  for k in 1 .. 2 loop
    -- top folder (00-MASTERS already made above; 00-PROJECT goes right after it)
    top_id := null;
    select id, path into top_id, top_path from nav.folder
     where section = 'reports' and tree = t and parent_id is null and lower(btrim(name)) = lower(tops[k]) and not is_archived;
    if top_id is null then
      top_id := gen_random_uuid();
      top_path := '/' || top_id || '/';
      insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
      values (top_id, 'reports', t, null, tops[k], 'Finance ' || kinds[k] || ' folders by area.', top_path,
              coalesce((select min(sort_order) + 1 from nav.folder
                         where section = 'reports' and tree = t and parent_id is null and not is_archived
                           and lower(btrim(name)) = lower(tops[k - 1])),
                       100));
    end if;

    n := 0;
    foreach ar in array areas loop
      n := n + 10;
      sub_id := null;
      select id, path into sub_id, sub_path from nav.folder
       where parent_id = top_id and upper(btrim(name)) = ar and not is_archived;
      if sub_id is null then
        sub_id := gen_random_uuid();
        sub_path := top_path || sub_id || '/';
        insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
        values (sub_id, 'reports', t, top_id, ar, '', sub_path, n);
      end if;
      if fin_id is null then
        continue;
      end if;

      -- the old FINANCE > <area> > MASTER(S) / PROJECT(S) folders
      for o in select m.id, m.path from nav.folder m join nav.folder a on a.id = m.parent_id
                where a.parent_id = fin_id and not a.is_archived and upper(btrim(a.name)) = ar and not m.is_archived
                  and lower(btrim(m.name)) in (kinds[k], kinds[k] || 's') loop
        -- links / reports: drop the ones the new folder already has, move the rest
        delete from nav.item i
         where i.folder_id = o.id
           and exists (select 1 from nav.item j where j.folder_id = sub_id and j.kind = i.kind
                          and coalesce(j.url, '') = coalesce(i.url, '')
                          and coalesce(j.report_id::text, '') = coalesce(i.report_id::text, '')
                          and coalesce(j.portal_id::text, '') = coalesce(i.portal_id::text, ''));
        update nav.item set folder_id = sub_id where folder_id = o.id;
        -- sub-folders move with their whole subtree, unless the new folder has one of the same name
        for c in select f.id, f.path, f.name from nav.folder f where f.parent_id = o.id and not f.is_archived loop
          if not exists (select 1 from nav.folder x where x.parent_id = sub_id and not x.is_archived
                            and lower(x.name) = lower(c.name)) then
            update nav.folder set path = sub_path || substr(path, length(o.path) + 1), updated_at = now()
             where path like c.path || '%';
            update nav.folder set parent_id = sub_id where id = c.id;
          end if;
        end loop;
        update nav.folder set is_archived = true, updated_at = now()
         where id = o.id
           and not exists (select 1 from nav.item i where i.folder_id = o.id)
           and not exists (select 1 from nav.folder f where f.parent_id = o.id and not f.is_archived);
      end loop;
    end loop;
  end loop;
end $$;
"""

NAV_ONLY_HEADER = """-- 24-Dec-2026 (Finance, Dhyanu): finance masters move to one top folder.
-- User: one MASTER folder alongside 00-MOTHER DASHBOARD / 00-ALL FINANCE REPORTS, with REVENUE / EXPENSE / COMMERCIAL /
-- TAX folders inside it.
-- 1. New top folder 00-MASTERS in the dept:FINANCE reports tree, right after 00-ALL FINANCE REPORTS, with folders
--    REVENUE / EXPENSE / COMMERCIAL / TAX. The masters of 0054 are linked there by the areas of finance's index.
-- 2. Those master links are removed from FINANCE > REVENUE / EXPENSE / COMMERCIAL / TAX > MASTER. A MASTER folder that 0054
--    created is archived once it is empty; a MASTER folder that existed before 0054 stays as it was.
-- 3. New top folder 00-PROJECT, right after 00-MASTERS, with empty REVENUE / EXPENSE / COMMERCIAL / TAX folders.
-- 4. User: remove MASTER and PROJECT from the internal folders. Every FINANCE > <area> > MASTER(S) / PROJECT(S) folder is
--    emptied into 00-MASTERS / 00-PROJECT > <area> (links and sub-folders move; a link the new folder already has is
--    dropped; a sub-folder whose name the new folder already has stays) and then archived (is_archived, not deleted).
-- 5. 00-ALL FINANCE REPORTS keeps every master. Reports and datasets are not touched.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run: folders are reused, links are added only when missing.
"""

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
    args = sys.argv[1:]
    nav_only = "--nav-only" in args
    if nav_only:
        args.remove("--nav-only")
    if "--out" not in args:
        sys.exit("--out db/migrations/00NN_<name>.sql is required")
    i = args.index("--out")
    out = args[i + 1]
    del args[i:i + 2]
    only = None
    if "--only" in args:
        i = args.index("--only")
        only = set(args[i + 1].upper().split(","))
        del args[i:i + 2]
    defdir = args[0] if args else None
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
    if nav_only:
        parts = [NAV_ONLY_HEADER]
    elif only:
        pick = [m for m in MASTERS if m["key"] in only]
        assert len(pick) == len(only), "unknown key in --only"
        parts = ["""-- Finance masters added to V2Pulse: %s (Dhyanu; spec snowflake/fin-masters/fin_masters_spec.py).
-- Data: fin_masters_gold.py loads V2RETAIL.GOLD.FIN_MST_<KEY> (bank account / card numbers, phones, e-mail and PAN masked),
-- read through V2RETAIL.PULSE.V_FIN_MST_<KEY>; reloaded at 09:30 and 18:30 IST when the file has changed.
-- 1. One dataset fin_mst_<key> and one library report per master added here (table of every column, the master's filters).
-- 2. Every master is linked once, directly in the top folder 00-MASTERS (no area folders), and in 00-ALL FINANCE REPORTS.
--    The link block covers every master; a link already there is left alone.
-- 3. The REVENUE / EXPENSE / COMMERCIAL / TAX folders of 0055 inside 00-MASTERS and 00-PROJECT are emptied into their top
--    folder (a link the top folder already has is dropped; sub-folders move unless the name is taken) and archived
--    (is_archived, not deleted). User, 24-Dec: all the masters under 00-MASTERS, the same for 00-PROJECT.
-- * Only the dept:FINANCE reports tree is written. Safe to re-run.
""" % ", ".join("%s (%s)" % (m["title"], "\\".join(m["src"])) for m in pick)]
    links = []
    for n, m in enumerate(MASTERS):
        ds, definition = build(m)
        r = rid(m)
        for a in m["areas"]:
            links.append("    ('%s', %d, '%s')" % (AREA_FOLDER[a], 10 * (n + 1), r))
        if nav_only or (only and m["key"] not in only):
            continue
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
        if defdir:
            json.dump({"dataset": ds, "report": {"definition": definition}},
                      open(os.path.join(defdir, "def_%s.json" % m["key"]), "w", encoding="utf-8"))
    if nav_only:
        parts.append(NAV_SQL_0055 % ",\n".join(links))
        parts.append(REORG_SQL)
    else:
        parts.append(NAV_SQL % ",\n".join(links))
    open(out, "w", encoding="utf-8", newline="\n").write("".join(parts))
    print(out, len(MASTERS), "masters", "(links only)" if nav_only else "")


if __name__ == "__main__":
    main()
