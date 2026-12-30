set client_encoding = 'UTF8';
-- 30-Dec-2026: Admin > DG > MASTER > 1.5 DG MASTER: DG SERVICE DASHBOARD (REPORT / One liner) taken out of the library on request.
-- Only its link in that folder goes; a library report behind it is set to draft (not deleted) when no other folder links it.
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent. Undo: take this script out of the list, add the link back, publish the report.
do $$
declare
  fld uuid;
  r record;
begin
  select f.id into fld from nav.folder f join nav.folder m on m.id = f.parent_id join nav.folder d on d.id = m.parent_id
   where f.section = 'reports' and f.tree = 'custom:admin' and f.name = '1.5 DG MASTER' and m.name = 'MASTER' and d.name = 'DG'
     and not f.is_archived and not m.is_archived and not d.is_archived limit 1;
  if fld is null then return; end if;

  for r in
    select i.id, i.url from nav.item i
      left join bi.report br on i.url ~ '^/reports/dynamic/[0-9a-f-]{36}$' and br.id = substring(i.url from 18)::uuid
      left join rpt.report rr on rr.id = i.report_id
     where i.folder_id = fld and upper(btrim(coalesce(i.title, br.name, rr.name, ''))) = 'DG SERVICE DASHBOARD'
  loop
    delete from nav.item where id = r.id;
    if r.url ~ '^/reports/dynamic/[0-9a-f-]{36}$' and not exists (select 1 from nav.item where url = r.url) then
      update bi.report set status = 'draft', updated_at = now() where id = substring(r.url from 18)::uuid and status <> 'draft';
    end if;
  end loop;
end $$;
