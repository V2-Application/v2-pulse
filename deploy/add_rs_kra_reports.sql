set client_encoding = 'UTF8';
-- Reports > Retail Support (custom:retailsupport) > Y/N: the KRA planned blocks, one report per department (21-Dec-2026, V64150:
-- UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx, "All Planned Blocks": "I NEED EACH DEPARTMENT WISE REPORT" - "ADD THE EXCEL DATA TO
-- SNOWFLAKE AND THEN PREPARE REPORT" - "INSIDE THIS FOLDER Retail Support, Y/N").
-- Data: Snowflake V2RETAIL.PULSE.RS_KRA_PLANNED_BLOCKS (snowflake/scm-masters/load_rs_kra.py); page /scm-master/rs-kra-<dept>
-- (pulse/modules/scm_masters.py, spec rs-kra-* in scm_masters_spec.json, from load_scm_masters.py's RS_KRA list).
-- No role list: whoever sees the folder. Idempotent: a report is refreshed and filed once; a later move in the library stays.
-- Run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  r    record;
  fid  uuid;
  rid  uuid;
begin
  select f.id into fid
    from nav.folder f
   where f.tree = 'custom:retailsupport' and f.section = 'reports' and f.name = 'Y/N' and f.parent_id is null and not f.is_archived
   order by f.created_at limit 1;
  if fid is null then raise exception 'Retail Support > Y/N not found'; end if;

  for r in
    select * from (values
      -- 24-Dec-2026 (V64150: "IN ONE REPORT SHOW ALL THESE REPORTS AS TABS ..." - "replace them"): the one report, a tab per
      -- department and per person (load_scm_masters.py RS_KRA_ALL); the 14 below stay as reports but leave the folder (end of block)
      ('rs-kra-all',               'KRA - ALL DEPARTMENTS',   'ALL DEPARTMENTS (a tab each, and a tab per person)', 5),
      ('rs-kra-retail-operations', 'KRA - RETAIL OPERATIONS', 'RETAIL OPERATIONS', 10),
      ('rs-kra-hr',                'KRA - HR',                'HR',                20),
      ('rs-kra-retail-support',    'KRA - RETAIL SUPPORT',    'RETAIL SUPPORT',    30),
      ('rs-kra-retail-planning',   'KRA - RETAIL PLANNING',   'RETAIL PLANNING',   40),
      ('rs-kra-retail-finance',    'KRA - RETAIL FINANCE',    'RETAIL FINANCE',    50),
      ('rs-kra-retail-admin',      'KRA - RETAIL ADMIN',      'RETAIL ADMIN',      60),
      ('rs-kra-retail-it',         'KRA - RETAIL I.T',        'RETAIL I.T',        70),
      ('rs-kra-retail-inventory',  'KRA - RETAIL INVENTORY',  'RETAIL INVENTORY',  80),
      ('rs-kra-retail-allocation', 'KRA - RETAIL ALLOCATION', 'RETAIL ALLOCATION', 90),
      ('rs-kra-retail-marketing',  'KRA - RETAIL MARKETING',  'RETAIL MARKETING',  100),
      ('rs-kra-retail-logistics',  'KRA - RETAIL LOGISTICS',  'RETAIL LOGISTICS',  110),
      -- 21-Dec-2026 (V64150: "THESE THREE SHEETS ... AS 3 REPORT INSIDE THIS SAME FOLDER" - "SORT THE REPORTS FIRST ALL KRA
      -- DEPARTMENT WISE THEN THESE 3 REPORTS"): each person's own sheet, after the departments
      ('rs-kra-mohit-singhal',     'MOHIT SINGHAL – SUPPORT HEAD',   'MOHIT SINGHAL (SUPPORT HEAD)',   120),
      ('rs-kra-dinesh-prasad',     'DINESH PRASAD – RETAIL SUPPORT', 'DINESH PRASAD (RETAIL SUPPORT)', 130),
      ('rs-kra-ajay-kumar',        'AJAY KUMAR – ASSISTANT',         'AJAY KUMAR (ASSISTANT)',         140)
    ) v(code, name, dept, ord)
  loop
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name,
            case when r.code = 'rs-kra-all' then
              'All the KRA planned blocks in one report: a tab per department and a tab per person (Mohit Singhal, Dinesh Prasad, Ajay Kumar - '
              || 'each person in their own tab only, with their department tasks, the same task once). Who, when, task, task type, KRA, '
              || 'frequency, budgeted quantity from UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx: KPI cards that follow the column filters, '
              || 'filters, freeze, sort and Excel download.' else
            'The ' || r.dept || ' KRA planned blocks (who, when, task, task type, KRA, frequency, budgeted quantity) from the KRA '
            || 'department-wise planner (UPDATE_KRA_DEPARTMENT_WISE_UPDATED_V3.xlsx): KPI cards that follow the column filters, filters, freeze, sort and Excel download.' end,
            'department', 'RETAIL_OPS', 'Retail Support', 'link', '/scm-master/' || r.code, '{}'::text[],
            array['RETAIL SUPPORT', 'KRA', 'Y/N']::text[], 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;
    if r.code = 'rs-kra-all' and not exists (select 1 from nav.item i where i.report_id = rid and i.folder_id = fid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, r.ord);
    end if;
  end loop;
  -- 24-Dec-2026: KRA - ALL DEPARTMENTS replaces the 14 department / person entries in Y/N (their pages still open by link)
  delete from nav.item ni using rpt.report rr
   where ni.report_id = rr.id and ni.folder_id = fid and rr.code like 'rs-kra-%' and rr.code <> 'rs-kra-all';
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code like 'rs-kra-%'
 order by i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code like 'rs-kra-%');
-- delete from rpt.report where code like 'rs-kra-%';
