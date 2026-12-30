set client_encoding = 'UTF8';
-- 30-Dec-2026: Admin: AIR CURTAIN MASTER (uploaded Excel master, share 09-MASTER\1.13 AIR CURTAIN MASTER) taken out of the menu on request.
-- Only its links in the Admin tree go (title AIR CURTAIN MASTER, or AIR CURTAIN MASTER - <sheet>); the uploaded master data is kept.
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent. Undo: take this script out of the list and add the links back.
do $$
begin
  delete from nav.item i
   using nav.folder f
   where f.id = i.folder_id and f.section = 'reports' and f.tree = 'custom:admin'
     and upper(regexp_replace(btrim(coalesce(i.title, '')), '\s+', ' ', 'g')) ~ '^AIR[- ]*CURTAIN MASTER( - .*)?$';
end $$;
