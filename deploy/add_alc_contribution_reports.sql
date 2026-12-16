set client_encoding = 'UTF8';
-- 15-Dec-2026: the 8 Contribution % reports (deploy\37_alc_contribution_views.sql) filed DIRECTLY in Allocation > ALLOCATION > MASTER,
-- after DISPLAY MASTER / AUTO SALE LIVE / STORE MASTER (user: "remove the contr% folder...just drop these files in master folder").
-- Portal order: SEGMENT, MVGR-1, SIZE, VENDOR, MVGR-2, FIT, WEAVE_1, COLOUR (sort 40..110). A CONTRIBUTION % folder from an earlier
-- version is emptied and archived (not deleted). layer / dept / owner / tags copied from alc-genclr-gm. Idempotent (safe to re-run).
do $$
declare
  tr   text := 'custom:allocation';
  src  rpt.report%rowtype;
  fid  uuid;
  rid  uuid;
  r    record;
begin
  select * into src from rpt.report where code = 'alc-genclr-gm';
  if not found then
    select rr.* into src from rpt.report rr join nav.item i on i.report_id = rr.id join nav.folder f on f.id = i.folder_id
     where f.tree = tr and not f.is_archived order by (rr.kind = 'link') desc, rr.created_at limit 1;
  end if;
  select id into fid from nav.folder where id = 'bcefd9e8-15a8-46e5-9849-c994a00d300d' and tree = tr and not is_archived;
  if fid is null then
    select f.id into fid from nav.folder f join nav.folder pf on pf.id = f.parent_id
     where f.tree = tr and upper(f.name) = 'MASTER' and upper(pf.name) = 'ALLOCATION' and not f.is_archived and not pf.is_archived
     order by f.created_at limit 1;
  end if;
  if fid is null then raise exception 'No Allocation > ALLOCATION > MASTER folder found'; end if;

  -- earlier version: a CONTRIBUTION % folder holding these reports -> take them out, archive the folder
  delete from nav.item i using nav.folder f
   where i.folder_id = f.id and f.tree = tr and upper(f.name) = 'CONTRIBUTION %'
     and i.report_id in (select id from rpt.report where code like 'alc-cont-%');
  update nav.folder f set is_archived = true, updated_at = now()
   where f.tree = tr and upper(f.name) = 'CONTRIBUTION %' and not f.is_archived
     and not exists (select 1 from nav.item i where i.folder_id = f.id)
     and not exists (select 1 from nav.folder c where c.parent_id = f.id and not c.is_archived);

  for r in select * from (values
    ('alc-cont-seg', 'CONT % - SEGMENT', 1, 'Contribution % per store x MAJ_CAT x SEG by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_SEG.'),
    ('alc-cont-mvgr', 'CONT % - FAB_MAIN MVGR-1', 2, 'Contribution % per store x MAJ_CAT x FAB_MAIN_MVGR_1 by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_MVGR.'),
    ('alc-cont-sz', 'CONT % - SIZE', 3, 'Contribution % per store x MAJ_CAT x SZ by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_SZ.'),
    ('alc-cont-vnd', 'CONT % - VENDOR', 4, 'Contribution % per RDC (company) x season x MAJ_CAT x VENDOR_CD by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_CONT_VND.'),
    ('alc-cont-yrn', 'CONT % - FAB_MAIN MVGR-2', 5, 'Contribution % per store x MAJ_CAT x FAB_MAIN_MVGR_2 by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_YRN.'),
    ('alc-cont-fit', 'CONT % - FIT', 6, 'Contribution % per store x MAJ_CAT x FIT by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_FIT.'),
    ('alc-cont-wv1', 'CONT % - WEAVE_1', 7, 'Contribution % per store x MAJ_CAT x WEAVE_1 by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_ST_CONT_WV1.'),
    ('alc-cont-clr', 'CONT % - COLOUR', 8, 'Contribution % per RDC (company) x season x MAJ_CAT x CLR by month (DFS Transfer In Plan > Contribution %). Source V2RETAIL.AKS_SILVER.SLV_MTF_CONT_CLR.')
  ) v(code, name, n, descr) order by n loop
    select id into rid from rpt.report where code = r.code;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      values (r.code, r.name, r.descr, coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
              '/mis/alc-explorer?rpt=' || r.code, coalesce(src.tags, '{}'), 'report_detail')
      returning id into rid;
    else
      update rpt.report set url = '/mis/alc-explorer?rpt=' || r.code, matrix = 'report_detail', status = 'live' where id = rid;
    end if;
    if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, 30 + r.n * 10);
    end if;
  end loop;
end $$;

select f.name folder, r.code, r.name, r.matrix, i.sort_order
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'alc-cont-%' order by i.sort_order;
