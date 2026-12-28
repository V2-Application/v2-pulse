set client_encoding = 'UTF8';
-- Reports > Allocation (custom:allocation) > ALLOCATION > HR and T_CODE (not the empty HR folder at the top level): the team's Excels as
-- reports, a tab per Excel sheet (28-Dec-2026, V64150: "create two reports from these excel data inside the Allocation > HR folder",
-- then a screenshot of ALLOCATION > HR: "these reports will be inside this folder").
-- Data: Snowflake V2RETAIL.PULSE.ALC_HR_* / ALC_TCODE_FUNCTION (snowflake/scm-masters/load_alc_excels.py); page /scm-master/alc-* (pulse/modules/scm_masters.py).
-- layer / dept / owner as the other Allocation reports. No role list: whoever sees the folder.
-- Idempotent: a report is refreshed and filed once; a later move in the library stays.
-- Run at start-up (seed.DEPLOY_FOLDER_SQL). (start-up runs only the first DO block of a deploy script)
do $$
declare
  r    record;
  fid  uuid;
  rid  uuid;
begin
  for r in
    select * from (values
      ('alc-hr-hierarchy', 'REPLENISHMENT TEAM HIERARCHY', 'HR', 10,
       'The replenishment team: designation, reporting head and function of each member (tab HIERARCHY) and each person''s KRA list (tab REP), from NEW-HIERARCHY-UPDATED-08.06.2026.xlsb.'),
      ('alc-hr-team-kra', 'REPLENISHMENT TEAM KRA', 'HR', 20,
       'The replenishment team''s planned tasks with task type, time, KRA and frequency: Planned Blocks and a tab per person, from TEAMS NEW KRA.xlsx.'),
      ('alc-tcode-function', 'FUNCTION-USER-SUPER USER MASTER - ALLOCATION', 'T_CODE', 10,
       'Every allocation function and activity with its app, T-code, path, owner, 2nd owner and super owner, from FUNCTION-USER-SUPER USER-MASTER - ALLOCATION.xlsx.')
    ) v(code, name, folder, ord, descr)
  loop
    fid := null;
    select f.id into fid
      from nav.folder f join nav.folder p on p.id = f.parent_id
     where f.tree = 'custom:allocation' and f.section = 'reports' and upper(trim(f.name)) = r.folder and not f.is_archived
       and upper(trim(p.name)) = 'ALLOCATION' and p.parent_id is null and not p.is_archived
     order by f.created_at limit 1;
    if fid is null then raise exception 'Allocation > ALLOCATION > % not found', r.folder; end if;

    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, audience_roles, tags, matrix)
    values (r.code, r.name, r.descr, 'department', 'MERCH', 'Allocation', 'link', '/scm-master/' || r.code, '{}'::text[],
            array['ALLOCATION', r.folder]::text[], 'report_detail')
    on conflict (code) do update set name = excluded.name, description = excluded.description, kind = excluded.kind, url = excluded.url,
      tags = excluded.tags, matrix = excluded.matrix
    returning id into rid;
    if not exists (select 1 from nav.item i where i.report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, r.ord);
    end if;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('alc-hr-hierarchy', 'alc-hr-team-kra', 'alc-tcode-function') order by i.sort_order;

-- Undo:
-- delete from nav.item where report_id in (select id from rpt.report where code in ('alc-hr-hierarchy', 'alc-hr-team-kra', 'alc-tcode-function'));
-- delete from rpt.report where code in ('alc-hr-hierarchy', 'alc-hr-team-kra', 'alc-tcode-function');
