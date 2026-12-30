set client_encoding = 'UTF8';
-- BD (custom:bd tree), 24-Dec-2026 (Pratham): every folder of BD > SUB DEPT (01-MOTHER DASHBOARD .. 20-ANNUAL BUSINESS PLAN, 19 folders)
-- moves into BD > OLD REPORTS with its sub-folders and reports, and SUB DEPT gets one new, empty folder: ROUTING.
-- Folder ids stay the same, so saved links to a folder or report keep working. No report, name or access setting is changed.
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL). Runs ONCE: the fixed id of ROUTING marks it as done (also when ROUTING is later
-- renamed, moved or archived in the library), so folders added to SUB DEPT afterwards are never moved.
-- Undo: move the 19 folders back to SUB DEPT in the library (Edit > Move to...); keep the ROUTING row, or this runs again.
do $$
declare
  routing constant uuid := 'f5c8efff-ce76-470f-b91f-80a7a5d5547f';
  root_id uuid;
  sd      record;
  oldr    record;
  k       record;
begin
  if exists (select 1 from nav.folder where id = routing) then return; end if;
  select id into root_id from nav.folder where section = 'reports' and tree = 'custom:bd' and parent_id is null and name = 'BD' and not is_archived limit 1;
  select id, path, audience_roles into sd from nav.folder where parent_id = root_id and name = 'SUB DEPT' and not is_archived limit 1;
  select id, path, audience_roles into oldr from nav.folder where parent_id = root_id and name = 'OLD REPORTS' and not is_archived limit 1;
  if sd.id is null or oldr.id is null then return; end if;
  if sd.audience_roles is distinct from oldr.audience_roles then
    raise exception 'SUB DEPT and OLD REPORTS are open to different roles: nothing moved';
  end if;

  for k in select id, path from nav.folder where parent_id = sd.id and not is_archived loop
    update nav.folder set path = oldr.path || k.id || '/' || substr(path, length(k.path) + 1) where path like k.path || '%';
    update nav.folder set parent_id = oldr.id, updated_at = now() where id = k.id;
  end loop;

  insert into nav.folder (id, section, tree, parent_id, name, path, sort_order)
  values (routing, 'reports', 'custom:bd', sd.id, 'ROUTING', sd.path || routing || '/', 10);
end $$;
