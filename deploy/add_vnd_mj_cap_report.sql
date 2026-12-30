set client_encoding = 'UTF8';
-- Reports > SOURCING (tree dept:SOURCING) > T&A > VENDOR MANAGEMENT (30-Dec-2026: "REQUIRE REPORT IN PULSE IN NEW FOLDER
-- VENDOR MANAGEMENT IN T&A, same format" - the team's Excel VENDOR WISE MAJ CAT WISE REPORT.xlsx): a new sub-folder of T&A
-- holding "VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE", which opens the MIS Excel grid /mis/vnd-mj-cap
-- (pulse/modules/mis_vnd_mj_cap_explorer.py over Snowflake V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO, snowflake/vendor-mgmt/).
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL). Idempotent: the folder is made only when T&A has never had a sub-folder
-- of that name (a folder the user later renames, moves or archives is never made again); the report is upserted by code and
-- filed in the folder only when it is filed nowhere yet (a link someone moved is left where it is).
-- Undo: delete the nav.item of report code vnd-mj-cap-plan-po and archive the folder; take this script out of the list.
do $$
declare
  tna  nav.folder%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select * into tna from nav.folder
   where tree = 'dept:SOURCING' and section = 'reports' and parent_id is null and upper(trim(name)) = 'T&A' and not is_archived
   order by created_at limit 1;
  if not found then raise exception 'SOURCING > T&A folder not found'; end if;

  select id into fid from nav.folder
   where parent_id = tna.id and upper(trim(name)) = 'VENDOR MANAGEMENT' and not is_archived
   order by created_at limit 1;
  if fid is null then
    if exists (select 1 from nav.folder where parent_id = tna.id and upper(trim(name)) = 'VENDOR MANAGEMENT') then
      return;   -- made before and archived since: leave it
    end if;
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, tna.tree, tna.section, tna.id, 'VENDOR MANAGEMENT', tna.path || fid || '/', 10);
  end if;

  insert into rpt.report (code, name, description, layer, owner_dept, kind, url, audience_roles, tags)
  values ('vnd-mj-cap-plan-po', 'VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE',
          'Vendor x MAJ CAT, this month and the next 12, in the team''s Excel format: V2 CAP (SAP vendor capacity), V2 PLAN (PR budget '
          'split by the vendor''s share of the MAJ CAT''s PO qty), V2PO (51-series PO qty by delivery month), V2 PO GRC (GRC qty by '
          'posting month), OTB FOR VEND (PLAN - PO), CAP VS PLAN %, PL VS PO RAISE %, V2 CAP VS PO RAISE %. Excel grid in the T&A GRC '
          'PEND PO WISE look: filters, sorting, freeze, TOTAL, tree Vendor > MAJ CAT, Excel download.',
          'department', 'SOURCING', 'link', '/mis/vnd-mj-cap', '{}'::text[],
          array['T&A', 'VENDOR', 'CAPACITY', 'PLAN', 'PO', 'GRC', 'OTB']::text[])
  on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
    tags = excluded.tags
  returning id into rid;

  if not exists (select 1 from nav.item where report_id = rid) then
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, 10);
  end if;
end $$;

select f.name as folder, p.name as parent, i.kind, r.name as title, r.url, i.sort_order
  from nav.item i join nav.folder f on f.id = i.folder_id left join nav.folder p on p.id = f.parent_id
  join rpt.report r on r.id = i.report_id
 where r.code = 'vnd-mj-cap-plan-po';
