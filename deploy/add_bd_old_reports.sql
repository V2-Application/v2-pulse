set client_encoding = 'UTF8';
-- BD > OLD REPORTS (custom:bd tree), 24-Dec-2026 (Pratham): the 9 gap dashboards filed in BD > PLANNING on that day (migration 0046)
-- are filed in BD > OLD REPORTS and taken out of PLANNING. Links only: BD > SUB DEPT and the reports themselves are not changed.
-- The OLD REPORTS folder was made in the library. Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent: it files the
-- links only while OLD REPORTS is empty, so a later change made there in the library is not undone, and reports added to PLANNING
-- later are never copied (fixed list below). A link leaves PLANNING only when the same link is in OLD REPORTS and it has no saved tabs;
-- one of these 9 put back in PLANNING by hand is taken out again at the next start (drop the delete below to allow it).
-- Undo: copy the links back the same way, folders swapped, and take this script out of the list.
do $$
declare
  root_id uuid;
  pln     uuid;
  old_id  uuid;
  ids     constant text[] := array[
       'c5ec8e98-b5f4-469f-9f36-f69f7fe9d611', 'a505d664-ed28-4203-895d-a40eff489a7e', '2ede9f8d-f6dd-4b8d-b4bc-d9234187953e',
       'd5c61cce-d4e3-48a1-b48a-9ef39e91f226', '56583985-6f2b-41c2-acfb-39f5337b85d5', '7768a9bf-62cd-4931-9572-a63fee8508e4',
       'eb7b83b3-3783-421f-b35d-1ee266357550', '7efba2ef-1cdb-4429-9fb3-4105acf9465b', '0aea19eb-5362-4fc5-b30b-e455a8e32ae2'];
begin
  select id into root_id from nav.folder where section = 'reports' and tree = 'custom:bd' and parent_id is null and name = 'BD' and not is_archived limit 1;
  select id into pln from nav.folder where parent_id = root_id and name = 'PLANNING' and not is_archived limit 1;
  select id into old_id from nav.folder where parent_id = root_id and name = 'OLD REPORTS' and not is_archived limit 1;
  if pln is null or old_id is null then return; end if;

  if not exists (select 1 from nav.item where folder_id = old_id) then
    insert into nav.item (folder_id, kind, url, title, sort_order, matrix)
    select old_id, i.kind, i.url, i.title, i.sort_order, i.matrix
      from nav.item i
     where i.folder_id = pln and i.kind = 'link' and right(i.url, 36) = any(ids);
  end if;

  delete from nav.item i
   where i.folder_id = pln and i.kind = 'link' and right(i.url, 36) = any(ids)
     and exists (select 1 from nav.item o where o.folder_id = old_id and o.kind = 'link' and o.url = i.url)
     and not exists (select 1 from nav.item_tab t where t.item_id = i.id);
end $$;
