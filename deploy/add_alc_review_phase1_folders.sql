set client_encoding = 'UTF8';
-- Reports > Allocation > MSA VS ALLOC REVIEW, phase 1 (30-Nov-2026): the ARS MSA vs Alloc Review page's analysis as
-- allocation explorers, in three sub-folders:
--   01 MAJ_CAT VIEW                  alc-mv-<grid>  (the ARS national table, one report per grid tab)
--   02 STORE VIEW                    alc-sv-<grid>  (the store page; the 9 reports already in the folder move here)
--   03 OPTIONS - MSA BY RDC - GRT    alc-store-options, alc-msa-rdc, alc-sv-grt
-- Each report opens /mis/alc-explorer?rpt=<code> (deploy\33_alc_review_phase1_views.sql + 32_alc_store_view_views.sql).
-- Makes the top folder too when deploy\add_alc_store_view_folder.bat was not run. Idempotent (safe to re-run).
do $$
declare
  tr    text := 'custom:allocation';
  sec   text;
  src   rpt.report%rowtype;
  top   nav.folder%rowtype;
  sub   nav.folder%rowtype;
  fid   uuid;
  rid   uuid;
  r     record;
  s     record;
  n     int;
begin
  select f.section into sec from nav.folder f
   where f.tree = tr and f.parent_id is null and not f.is_archived order by (upper(f.name) = 'GAP REPORT') desc, f.created_at limit 1;
  if sec is null then raise exception 'No Allocation library (tree %) found in nav.folder', tr; end if;

  select rr.* into src from rpt.report rr
    join nav.item i on i.report_id = rr.id
    join nav.folder f on f.id = i.folder_id
   where f.tree = tr and not f.is_archived and rr.code not like 'alc-sv-%' and rr.code not like 'alc-mv-%'
   order by (rr.kind = 'link') desc, rr.created_at limit 1;

  -- the top folder
  select * into top from nav.folder
   where tree = tr and section = sec and parent_id is null and lower(name) = 'msa vs alloc review' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, tr, sec, null, 'MSA VS ALLOC REVIEW',
            'ARS MSA vs Alloc Review for each approved ARS run: MAJ_CAT view, store view, store options, MSA by RDC, GRT list',
            '/' || fid || '/',
            (select coalesce(max(sort_order), 0) + 10 from nav.folder
              where tree = tr and section = sec and parent_id is null and not is_archived))
    returning * into top;
  end if;

  for s in
    select * from (values
      (10, '01 MAJ_CAT VIEW',               'The ARS national table: per MAJ_CAT (and per grid value) plan, stock, need, shipped, MSA and MSA left, PARAMETER, fill, over 100%, excess / GRT'),
      (20, '02 STORE VIEW',                 'The ARS store page: per store its MAJ_CATs and every grid tab'),
      (30, '03 OPTIONS - MSA BY RDC - GRT', 'A store''s options with the rule that stopped them; MSA by RDC; GRT list of stock to send back')
    ) as t(ord, name, descr)
  loop
    select * into sub from nav.folder
     where tree = tr and section = sec and parent_id = top.id and lower(name) = lower(s.name) and not is_archived limit 1;
    if not found then
      fid := gen_random_uuid();
      insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
      values (fid, tr, sec, top.id, s.name, s.descr, top.path || fid || '/', s.ord)
      returning * into sub;
    end if;

    n := 0;
    for r in
      select * from (values
        ('01', 'alc-mv-mj',            'MAJ_CAT VIEW · MJ',            'MJ'),
        ('01', 'alc-mv-merge-rng-seg', 'MAJ_CAT VIEW · MERGE_RNG_SEG', 'MERGE_RNG_SEG'),
        ('01', 'alc-mv-rng-seg',       'MAJ_CAT VIEW · RNG_SEG',       'RNG_SEG'),
        ('01', 'alc-mv-fit',           'MAJ_CAT VIEW · FIT',           'FIT'),
        ('01', 'alc-mv-m-yarn-02',     'MAJ_CAT VIEW · M_YARN_02',     'M_YARN_02'),
        ('01', 'alc-mv-weave-2',       'MAJ_CAT VIEW · WEAVE_2',       'WEAVE_2'),
        ('01', 'alc-mv-fab',           'MAJ_CAT VIEW · FAB',           'FAB'),
        ('01', 'alc-mv-clr',           'MAJ_CAT VIEW · CLR',           'CLR'),
        ('01', 'alc-mv-m-vnd-cd',      'MAJ_CAT VIEW · M_VND_CD',      'M_VND_CD'),
        ('02', 'alc-sv-mj',            'STORE VIEW · MJ (MAJ-CAT)',    'MJ'),
        ('02', 'alc-sv-merge-rng-seg', 'STORE VIEW · MERGE_RNG_SEG',   'MERGE_RNG_SEG'),
        ('02', 'alc-sv-rng-seg',       'STORE VIEW · RNG_SEG',         'RNG_SEG'),
        ('02', 'alc-sv-fit',           'STORE VIEW · FIT',             'FIT'),
        ('02', 'alc-sv-m-yarn-02',     'STORE VIEW · M_YARN_02',       'M_YARN_02'),
        ('02', 'alc-sv-weave-2',       'STORE VIEW · WEAVE_2',         'WEAVE_2'),
        ('02', 'alc-sv-fab',           'STORE VIEW · FAB',             'FAB'),
        ('02', 'alc-sv-clr',           'STORE VIEW · CLR',             'CLR'),
        ('02', 'alc-sv-m-vnd-cd',      'STORE VIEW · M_VND_CD',        'M_VND_CD'),
        ('03', 'alc-store-options',    'STORE OPTIONS (STATUS + RULE AT EACH STORE)', ''),
        ('03', 'alc-msa-rdc',          'MSA BY RDC',                   ''),
        ('03', 'alc-sv-grt',           'GRT LIST (EXCESS TO SEND BACK TO RDC)', '')
      ) as t(fold, code, name, grid)
      where t.fold = left(s.name, 2)
    loop
      n := n + 1;
      select id into rid from rpt.report where code = r.code;
      if rid is null then
        insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
        values (r.code, r.name,
                case
                  when r.code like 'alc-mv-%' then 'ARS MSA vs Alloc Review national table, ' || r.grid || ' tab: per MAJ_CAT'
                       || case when r.grid = 'MJ' then '' else ' x ' || r.grid || ' value' end
                       || ' - stores (planned / short), plan, stock, need, shipped (RL / TBC / TBL), MSA and MSA left, SHIP %, '
                       || 'MJ need left, PARAMETER, fill %, '
                       || case when r.grid = 'MJ' then 'over 100%, excess / GRT, MSA rem opts, ' else '' end
                       || 'options. Source V2RETAIL.PULSE.V_RPT_ALC_MV_' || r.grid || ' (ARS report 90 after each approve).'
                  when r.code like 'alc-sv-%' and r.grid <> '' then 'ARS MSA vs Alloc Review store page, ' || r.grid || ' tab.'
                  when r.code = 'alc-store-options' then 'Each store''s options of every MAJ_CAT: status at the store (allocated / partial / skipped / listed / not listed), the rule in plain words, option MBQ / stock / need, size need, shipped, variants, MSA and MSA left of the option. Drill by RULE = why MSA was left. Source V2RETAIL.PULSE.V_RPT_ALC_STORE_OPTIONS.'
                  when r.code = 'alc-msa-rdc' then 'MSA by RDC per MAJ_CAT: the run''s MSA, used, MSA left, shipped; processed / unprocessed GRT stock and open pending at the RDC (live at load). Source V2RETAIL.PULSE.V_RPT_ALC_MSA_RDC.'
                  else 'Stores with stock above display + 45 days of sale after the run: GRT qty to pack and send back to the RDC, by RDC > store > MAJ_CAT. Source V2RETAIL.PULSE.V_RPT_ALC_SV_GRT.'
                end,
                coalesce(src.layer, 'department'), src.owner_dept, src.owner_name, 'link',
                '/mis/alc-explorer?rpt=' || r.code, coalesce(src.tags, '{}'), 'report_detail')
        returning id into rid;
      else
        update rpt.report set url = '/mis/alc-explorer?rpt=' || r.code, matrix = 'report_detail', status = 'live' where id = rid;
      end if;
      -- one place per report: out of the top folder (phase 0 put the store views there), into its sub-folder
      delete from nav.item where folder_id = top.id and report_id = rid;
      if not exists (select 1 from nav.item where folder_id = sub.id and report_id = rid) then
        insert into nav.item (folder_id, kind, report_id, sort_order) values (sub.id, 'report', rid, 10 * n);
      end if;
    end loop;
  end loop;
end $$;

select f.name folder, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'alc-mv-%' or r.code like 'alc-sv-%' or r.code in ('alc-store-options', 'alc-msa-rdc')
 order by f.sort_order, i.sort_order;
