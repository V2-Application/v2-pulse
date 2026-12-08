set client_encoding = 'UTF8';
-- Reports > Allocation > MSA VS ALLOC REVIEW (30-Nov-2026): new top-level folder in the Allocation library
-- (tree custom:allocation, next to ALL-ALLOCATION / REPORTS / GAP REPORT ...) with one Detailed report per tab of the
-- ARS "MSA vs Alloc Review" store page: MJ first, then the Grid Builder grids. Each opens the allocation explorer
-- /mis/alc-explorer?rpt=alc-sv-<grid> over V2RETAIL.PULSE.V_RPT_ALC_SV_<GRID> (deploy\32_alc_store_view_views.sql).
-- layer / dept / owner / tags are copied from a report already filed in the Allocation library. Idempotent (safe to re-run).
do $$
declare
  tr    text := 'custom:allocation';
  sec   text;
  src   rpt.report%rowtype;
  fld   nav.folder%rowtype;
  fid   uuid;
  rid   uuid;
  n     int := 0;
  r     record;
begin
  -- the Allocation library must exist (the folder GAP REPORT sits at its top level)
  select f.section into sec from nav.folder f
   where f.tree = tr and f.parent_id is null and not f.is_archived order by (upper(f.name) = 'GAP REPORT') desc, f.created_at limit 1;
  if sec is null then raise exception 'No Allocation library (tree %) found in nav.folder', tr; end if;

  -- a report already filed in the Allocation library, to copy layer / dept / owner / tags from
  select rr.* into src from rpt.report rr
    join nav.item i on i.report_id = rr.id
    join nav.folder f on f.id = i.folder_id
   where f.tree = tr and not f.is_archived
   order by (rr.kind = 'link') desc, rr.created_at limit 1;

  -- the folder (top level of the Allocation library)
  select * into fld from nav.folder
   where tree = tr and section = sec and parent_id is null and lower(name) = 'msa vs alloc review' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, tr, sec, null, 'MSA VS ALLOC REVIEW',
            'ARS MSA vs Alloc Review, store page: per store its MAJ_CATs and every grid tab, for each approved ARS run',
            '/' || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder
              where tree = tr and section = sec and parent_id is null and not is_archived))
    returning * into fld;
  end if;

  -- one Detailed report per tab
  for r in
    select * from (values
      ('alc-sv-mj',            'STORE VIEW · MJ (MAJ-CAT)',  'MJ'),
      ('alc-sv-merge-rng-seg', 'STORE VIEW · MERGE_RNG_SEG', 'MERGE_RNG_SEG'),
      ('alc-sv-rng-seg',       'STORE VIEW · RNG_SEG',       'RNG_SEG'),
      ('alc-sv-fit',           'STORE VIEW · FIT',           'FIT'),
      ('alc-sv-m-yarn-02',     'STORE VIEW · M_YARN_02',     'M_YARN_02'),
      ('alc-sv-weave-2',       'STORE VIEW · WEAVE_2',       'WEAVE_2'),
      ('alc-sv-fab',           'STORE VIEW · FAB',           'FAB'),
      ('alc-sv-clr',           'STORE VIEW · CLR',           'CLR'),
      ('alc-sv-m-vnd-cd',      'STORE VIEW · M_VND_CD',      'M_VND_CD')
    ) as t(code, name, grid)
  loop
    n := n + 1;
    select id into rid from rpt.report where code = r.code;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      values (r.code, r.name,
              'ARS MSA vs Alloc Review store page, ' || r.grid || ' tab: per store x MAJ_CAT'
                || case when r.grid = 'MJ' then '' else ' x ' || r.grid || ' value' end
                || ' - plan, stock, need, shipped (RL / TBC / TBL), hold, stock after the run, fill %, '
                || case when r.grid = 'MJ' then 'excess / GRT, MSA left, MSA rem opts, ' else '' end
                || 'MJ need left, options, status. Source V2RETAIL.PULSE.V_RPT_ALC_SV_' || r.grid
                || ' (ARS report 90 after each approve).',
              coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
              '/mis/alc-explorer?rpt=' || r.code, coalesce(src.tags, '{}'), 'report_detail')
      returning id into rid;
    else
      update rpt.report set url = '/mis/alc-explorer?rpt=' || r.code, matrix = 'report_detail', status = 'live'
       where id = rid;
    end if;
    if not exists (select 1 from nav.item where folder_id = fld.id and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fld.id, 'report', rid, 10 * n);
    end if;
  end loop;
end $$;

select f.name folder, f.tree, r.code, r.name, r.matrix, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'alc-sv-%'
 order by i.sort_order;
