set client_encoding = 'UTF8';
-- 15-Dec-2026: the 8 Contribution % reports (deploy\37_alc_contribution_views.sql) filed in Allocation > ALLOCATION > CONTRIBUTION %
-- (deploy\add_alc_contribution_folder.sql makes the folder; run that first). Portal order: SEGMENT, MVGR-1, SIZE, VENDOR, MVGR-2,
-- FIT, WEAVE_1, COLOUR. layer / dept / owner / tags copied from alc-genclr-gm. Idempotent (safe to re-run).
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
  select f.id into fid from nav.folder f join nav.folder pf on pf.id = f.parent_id
   where f.tree = tr and upper(f.name) = 'CONTRIBUTION %' and upper(pf.name) = 'ALLOCATION' and not f.is_archived and not pf.is_archived
   order by f.created_at limit 1;
  if fid is null then raise exception 'No Allocation > ALLOCATION > CONTRIBUTION %% folder: run add_alc_contribution_folder.sql first'; end if;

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
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, r.n * 10);
    end if;
  end loop;
end $$;

select f.name folder, r.code, r.name, r.matrix, i.sort_order
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'alc-cont-%' order by i.sort_order;
