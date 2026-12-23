-- 21-Dec-2026 (BD, Pranjul): the existing BD gap dashboards and routing dashboards linked into the BD commandment folders
-- (custom:bd tree, BD > PLANNING 9 / PROJECT 21 / MASTER 11 / TASK TRACKER 1), as done live through the V2Pulse API the same day.
-- Extra links only: each report keeps its place under BD > SUB DEPT; no report is changed. Titles come from the report.
-- A report missing in this database, a missing folder, or a link already there is skipped. Only custom:bd is written. Safe to re-run.
do $$
declare
  root_id uuid;
  fid     uuid;
  a       record;
begin
  select id into root_id from nav.folder where section = 'reports' and tree = 'custom:bd' and parent_id is null and name = 'BD' and not is_archived limit 1;
  if root_id is null then return; end if;
  for a in select v.folder, v.ord, v.rid, r.name from (values
    ('PLANNING', 10, 'c5ec8e98-b5f4-469f-9f36-f69f7fe9d611'),
    ('PLANNING', 20, 'a505d664-ed28-4203-895d-a40eff489a7e'),
    ('PLANNING', 30, '2ede9f8d-f6dd-4b8d-b4bc-d9234187953e'),
    ('PLANNING', 40, 'd5c61cce-d4e3-48a1-b48a-9ef39e91f226'),
    ('PLANNING', 50, '56583985-6f2b-41c2-acfb-39f5337b85d5'),
    ('PLANNING', 60, '7768a9bf-62cd-4931-9572-a63fee8508e4'),
    ('PLANNING', 70, 'eb7b83b3-3783-421f-b35d-1ee266357550'),
    ('PLANNING', 80, '7efba2ef-1cdb-4429-9fb3-4105acf9465b'),
    ('PLANNING', 90, '0aea19eb-5362-4fc5-b30b-e455a8e32ae2'),
    ('PROJECT', 100, '02022f31-6fee-4c9d-91d5-58417cf7f215'),
    ('PROJECT', 110, '23722035-7f37-4155-9500-6658784d9b3b'),
    ('PROJECT', 120, '84b6629a-cb96-4ff4-beca-37e2c8a732cf'),
    ('PROJECT', 130, '10ad994e-7fcd-4f14-b6bd-f389a33a4a8b'),
    ('PROJECT', 140, 'a0bebd2f-0afc-4235-bbd1-39a74c98a508'),
    ('PROJECT', 150, '6f8839da-790b-45e9-9cd0-f876a41fd6a1'),
    ('PROJECT', 160, 'c9a921b9-d168-491a-bd1d-9f1579b7852a'),
    ('PROJECT', 170, 'a9705262-1095-4a12-be26-a12a5fe4684d'),
    ('PROJECT', 180, 'bf54ad16-a9e7-48b6-925b-ac8838525330'),
    ('PROJECT', 190, 'b6d0bad3-aa09-4221-a29e-597059ca6bff'),
    ('PROJECT', 200, '34a56b4f-3cf5-4f49-813d-c3a2e8e760b2'),
    ('PROJECT', 210, 'de6cc3b2-1963-43c8-9f30-0af2c8cd9d2c'),
    ('PROJECT', 220, '5fc2d2d1-64a1-4a43-ae2f-d66b4a71e2fd'),
    ('PROJECT', 230, '345dd4ca-9492-45df-acb4-b6682ac9704f'),
    ('PROJECT', 240, 'f88d19a4-5c6f-4a19-ba06-eecb3ce6e831'),
    ('PROJECT', 250, '2e0cd55b-4d14-4751-a087-2aa3cf092a7c'),
    ('PROJECT', 260, '4f08a745-b601-4e45-abf7-62fbab2d8f76'),
    ('PROJECT', 270, 'a2f148d1-3fcc-4d0f-964c-29955e961c83'),
    ('PROJECT', 280, 'dd1f2f05-a4a1-46a3-bd4c-82c8389494de'),
    ('PROJECT', 290, '9fefb44b-2f1d-477c-91c6-aea997a8d5d2'),
    ('PROJECT', 300, 'c0cfa7ef-c1ee-4119-9ae8-8e36e47105af'),
    ('MASTER', 310, '35913d46-2b82-4953-aef1-471463e405d1'),
    ('MASTER', 320, 'ad5a54b6-8e17-49f5-9877-53374d8014ef'),
    ('MASTER', 330, '42c3583d-cf19-459e-9279-f17323e85439'),
    ('MASTER', 340, '4a4a0c73-00a4-471f-b20c-3b31a32b40ce'),
    ('MASTER', 350, '18bb135d-11ff-4f66-90f1-e597f74e4ce9'),
    ('MASTER', 360, 'd9a150f6-be5a-4d51-b91d-75358ef646dd'),
    ('MASTER', 370, '35893025-7a70-48ee-82e1-a414432dad8c'),
    ('MASTER', 380, '16a7d5b0-5b0a-46a6-a2f0-632edfbe70d4'),
    ('MASTER', 390, '1ad1faef-c315-4eb2-acb7-47d17b65d5cd'),
    ('MASTER', 400, '1d907c96-f783-45dc-b650-03a9bc214527'),
    ('MASTER', 410, '13b11976-d9e3-460e-be94-e65a3f95dfb9'),
    ('TASK TRACKER', 420, '4b0d0fde-99cd-4e8b-980c-50b59fbdd7f6')) v(folder, ord, rid) join bi.report r on r.id = v.rid::uuid loop
    select id into fid from nav.folder where parent_id = root_id and name = a.folder and not is_archived limit 1;
    continue when fid is null;
    if not exists (select 1 from nav.item where folder_id = fid and url = '/reports/dynamic/' || a.rid) then
      insert into nav.item (folder_id, kind, url, title, sort_order)
      values (fid, 'link', '/reports/dynamic/' || a.rid, a.name, a.ord + 1000);
    end if;
  end loop;
end $$;
