set client_encoding = 'UTF8';
-- Planning > GRID CONTRIBUTION (16-Dec-2026, V65022 / Mohit Kumar): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- User: "make a new folder GRID CONTRIBUTION with 2 sub-folders FIT, FAB MAIN MVGR 2" (made by hand in the live library on
-- 16-Dec, top-level Planning folder after STK PLAN; made here too when missing), then "in DFS I made a contribution report per
-- hierarchy, national and store - the same format here; FIT national first":
--   GRID CONTRIBUTION > FIT   NAT-FIT   /mis/pln-explorer?rpt=pln-cont-nat-fit
--   GRID CONTRIBUTION > FIT   ST-FIT    /mis/pln-explorer?rpt=pln-cont-st-fit   (store level, 16-Dec)
--   GRID CONTRIBUTION > FAB MAIN MVGR 2   NAT-FAB_MAIN_MVGR_2   /mis/pln-explorer?rpt=pln-cont-nat-fmm2   (16-Dec)
--   GRID CONTRIBUTION > FAB MAIN MVGR 2   ST-FAB_MAIN_MVGR_2    /mis/pln-explorer?rpt=pln-cont-st-fmm2    (16-Dec)
--   GRID CONTRIBUTION > FAB MAIN MVGR 1   NAT-FAB_MAIN_MVGR_1   /mis/pln-explorer?rpt=pln-cont-nat-fmm1   (28-Dec, DFS key MVGR1)
--   GRID CONTRIBUTION > FAB MAIN MVGR 1   ST-FAB_MAIN_MVGR_1    /mis/pln-explorer?rpt=pln-cont-st-fmm1    (28-Dec)
--   GRID CONTRIBUTION > SIZE              NAT-SZ                /mis/pln-explorer?rpt=pln-cont-nat-sz     (17-Dec, DFS's SIZE layout)
--   GRID CONTRIBUTION > SIZE              ST-SZ                 /mis/pln-explorer?rpt=pln-cont-st-sz      (17-Dec, store level)
-- Page / API: pulse/modules/mis_pln_explorers.py (pln-cont-nat-fit) over PULSE.V_PLN_CONT_NAT_FIT (snowflake/cont-report/).
-- Layer / owner / kind (link) copied from a Planning explorer Detailed report (pln-algo), url as theirs. A folder or card the user later moves, renames or archives
-- is never re-made or moved back.
do $$
declare
  src  rpt.report%rowtype;
  stk  nav.folder%rowtype;
  gc   nav.folder%rowtype;
  fit  nav.folder%rowtype;
  fmm  nav.folder%rowtype;
  fm1  nav.folder%rowtype;
  szf  nav.folder%rowtype;
  fid  uuid;
  rid  uuid;
begin
  select r.* into src from rpt.report r
   where r.url like '%/mis/pln-explorer?rpt=%' and r.matrix = 'report_detail' and r.owner_dept = 'MERCH'
   order by (r.code = 'pln-algo') desc, r.created_at limit 1;
  if not found then raise exception 'No Planning explorer report (url .../mis/pln-explorer?rpt=, Detailed) in rpt.report'; end if;

  -- Planning's top level = where STK PLAN (the CURRENT MRST DISPLAY GAP card) is
  -- 24-Dec-2026: the card's TOP-LEVEL folder (path root) - the card may sit in a sub-folder (DISPLAY > CURRENT MRST DISPLAY GAP,
  -- deploy/display_section_folders.sql); its own folder made this script build its folders one level too deep
  select t.* into stk from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report rr on rr.id = i.report_id
    join nav.folder t on t.id = split_part(f.path, '/', 2)::uuid
   where rr.code = 'pln-current-mrst-display-gap' and f.tree = 'dept:MERCH' and not f.is_archived limit 1;
  if not found then raise exception 'CURRENT MRST DISPLAY GAP card (Planning > STK PLAN) not found'; end if;

  select * into gc from nav.folder
   where tree = stk.tree and section is not distinct from stk.section and parent_id is not distinct from stk.parent_id
     and upper(trim(name)) = 'GRID CONTRIBUTION' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, stk.tree, stk.section, stk.parent_id, 'GRID CONTRIBUTION',
            coalesce(left(stk.path, length(stk.path) - length(stk.id::text) - 1), '/') || fid || '/', stk.sort_order + 5)
    returning * into gc;
  end if;
  select * into fit from nav.folder where tree = gc.tree and parent_id = gc.id and upper(trim(name)) = 'FIT' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, gc.tree, gc.section, gc.id, 'FIT', gc.path || fid || '/', 10) returning * into fit;
  end if;
  select * into fmm from nav.folder where tree = gc.tree and parent_id = gc.id and upper(trim(name)) = 'FAB MAIN MVGR 2' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, gc.tree, gc.section, gc.id, 'FAB MAIN MVGR 2', gc.path || fid || '/', 20) returning * into fmm;
  end if;
  -- 28-Dec-2026 (user: "add a new folder MVGR 1 like MVGR 2"): between FIT (10) and FAB MAIN MVGR 2 (20)
  select * into fm1 from nav.folder where tree = gc.tree and parent_id = gc.id and upper(trim(name)) = 'FAB MAIN MVGR 1' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, gc.tree, gc.section, gc.id, 'FAB MAIN MVGR 1', gc.path || fid || '/', 15) returning * into fm1;
  end if;
  select * into szf from nav.folder where tree = gc.tree and parent_id = gc.id and upper(trim(name)) = 'SIZE' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, path, sort_order)
    values (fid, gc.tree, gc.section, gc.id, 'SIZE', gc.path || fid || '/', 30) returning * into szf;
  end if;

  select id into rid from rpt.report where code = 'pln-cont-nat-fit';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-nat-fit', 'NAT-FIT',
            'DFS Contribution Report (Planning > Contribution % (ARS)), national level, hierarchy FIT: one row per MAJCAT x FIT in DFS''s NAT-FIT format - the same columns, order and heading bands. DFS''s own numbers, its latest FIT load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-nat-fit', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fit.id, 'report', rid, 10);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-st-fit';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-st-fit', 'ST-FIT',
            'DFS Contribution Report (Planning > Contribution % (ARS)), store level, hierarchy FIT: one row per store x MAJCAT x FIT in DFS''s ST-FIT format - the same columns, order and heading bands. DFS''s own numbers, its latest FIT load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-st-fit', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fit.id, 'report', rid, 20);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-nat-fmm2';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-nat-fmm2', 'NAT-FAB_MAIN_MVGR_2',
            'DFS Contribution Report (Planning > Contribution % (ARS)), national level, hierarchy FAB_MAIN_MVGR_2: one row per MAJCAT x FAB_MAIN_MVGR_2 in DFS''s format - the same columns, order and heading bands as NAT-FIT. DFS''s own numbers, its latest FAB_MAIN_MVGR_2 load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-nat-fmm2', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fmm.id, 'report', rid, 10);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-st-fmm2';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-st-fmm2', 'ST-FAB_MAIN_MVGR_2',
            'DFS Contribution Report (Planning > Contribution % (ARS)), store level, hierarchy FAB_MAIN_MVGR_2: one row per store x MAJCAT x FAB_MAIN_MVGR_2 in DFS''s format - the same columns, order and heading bands as ST-FIT. DFS''s own numbers, its latest FAB_MAIN_MVGR_2 load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-st-fmm2', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fmm.id, 'report', rid, 20);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-nat-fmm1';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-nat-fmm1', 'NAT-FAB_MAIN_MVGR_1',
            'DFS Contribution Report (Planning > Contribution % (ARS)), national level, hierarchy FAB_MAIN_MVGR_1: one row per MAJCAT x FAB_MAIN_MVGR_1 in DFS''s format - the same columns, order and heading bands as NAT-FIT. DFS''s own numbers, its latest FAB_MAIN_MVGR_1 load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-nat-fmm1', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fm1.id, 'report', rid, 10);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-st-fmm1';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-st-fmm1', 'ST-FAB_MAIN_MVGR_1',
            'DFS Contribution Report (Planning > Contribution % (ARS)), store level, hierarchy FAB_MAIN_MVGR_1: one row per store x MAJCAT x FAB_MAIN_MVGR_1 in DFS''s format - the same columns, order and heading bands as ST-FIT. DFS''s own numbers, its latest FAB_MAIN_MVGR_1 load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-st-fmm1', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fm1.id, 'report', rid, 20);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-nat-sz';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-nat-sz', 'NAT-SZ',
            'DFS Contribution Report (Planning > Contribution % (ARS)), national level, hierarchy SIZE (SZ): one row per MAJCAT x SIZE in DFS''s own SIZE format (sheet NAT MAJ SIZE) - the same columns, order and heading bands; the columns DFS hides start hidden. DFS''s own numbers, its latest SZ load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-nat-sz', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (szf.id, 'report', rid, 10);
  end if;

  rid := null;
  select id into rid from rpt.report where code = 'pln-cont-st-sz';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    values ('pln-cont-st-sz', 'ST-SZ',
            'DFS Contribution Report (Planning > Contribution % (ARS)), store level, hierarchy SIZE (SZ): one row per store x MAJCAT x SIZE in DFS''s own SIZE format (sheet ST MAJ SIZE) - the same columns, order and heading bands; the columns DFS hides start hidden. DFS''s own numbers, its latest SZ load.',
            src.layer, src.owner_dept, src.owner_name, src.kind, 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-cont-st-sz', src.tags, 'report_detail')
    returning id into rid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (szf.id, 'report', rid, 20);
  end if;

  -- 16-Dec-2026 (user: "remove CONTRIBUTION REPORT from the names of all 4 reports"): DFS's sheet names; a name changed
  -- since by hand is left alone
  update rpt.report set name = 'NAT-FIT' where code = 'pln-cont-nat-fit' and name = 'CONTRIBUTION REPORT · NAT-FIT';
  update rpt.report set name = 'ST-FIT' where code = 'pln-cont-st-fit' and name = 'CONTRIBUTION REPORT · ST-FIT';
  update rpt.report set name = 'NAT-FAB_MAIN_MVGR_2' where code = 'pln-cont-nat-fmm2' and name = 'CONTRIBUTION REPORT · NAT-FAB_MAIN_MVGR_2';
  update rpt.report set name = 'ST-FAB_MAIN_MVGR_2' where code = 'pln-cont-st-fmm2' and name = 'CONTRIBUTION REPORT · ST-FAB_MAIN_MVGR_2';
end $$;
