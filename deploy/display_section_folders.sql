set client_encoding = 'UTF8';
-- Planning > DISPLAY in sections (24-Dec-2026, V65022 / Mohit Kumar, user: "divide it in section wise reports under headings
-- 1. planning rolling report 2. current MRST display gap 3. current MRDC display gap 4. MRST BGT vs AUTO 5. MRST BGT vs model
-- 6. MRDC BGT vs AUTO 7. MRDC BGT vs model, and put reports acc to headings"):
-- one sub-folder per heading under DISPLAY, each card moved into its heading's folder. The library page draws DISPLAY with one
-- heading band per sub-folder (pulse/theme/overrides.js PLN_GAP_ROWS / PLN_HEADS). AUTO DISPLAY LIVE PLAN stays in DISPLAY
-- itself (no heading, on top).
-- Run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent: a folder is made only when DISPLAY has none of that name,
-- and a card is moved only while it is still filed in DISPLAY itself - a card moved elsewhere later stays where it is.
do $$
declare
  disp uuid := 'a4453a65-7035-43a0-9c76-c5eefda1dadb';
  rec  record;
  fid  uuid;
begin
  if not exists (select 1 from nav.folder where id = disp and not is_archived) then
    return;
  end if;
  for rec in select * from (values
      (10, 'PLANNING ROLLING REPORT',  array[]::text[],
           array['https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-roll-lysp-1l',
                 'https://v2pulse.v2retail.com/mis/pln-explorer?rpt=pln-roll-lysp']),
      (20, 'CURRENT MRST DISPLAY GAP', array['pln-current-mrst-display-gap'], array[]::text[]),   -- CURRENT MRST 5 .. 8: cards deleted (user, 24-Dec)
      (30, 'CURRENT MRDC DISPLAY GAP', array['pln-current-mrdc-display-gap'], array[]::text[]),
      (40, 'MRST - BGT VS AUTO',       array['pln-current-mrst-copy-1', 'pln-current-mrst-copy-21', 'pln-current-mrst-copy-22'], array[]::text[]),
      (50, 'MRST - BGT VS MODEL',      array['pln-current-mrst-copy-2', 'pln-current-mrst-copy-11', 'pln-current-mrst-copy-12'], array[]::text[]),
      (60, 'MRDC - BGT VS AUTO',       array['pln-current-mrst-copy-3', 'pln-current-mrst-copy-9', 'pln-current-mrst-copy-10'], array[]::text[]),
      (70, 'MRDC - BGT VS MODEL',      array['pln-current-mrst-copy-4', 'pln-current-mrst-copy-13', 'pln-current-mrst-copy-14'], array[]::text[])
    ) v(so, nm, codes, urls)
  loop
    select id into fid from nav.folder where parent_id = disp and name = rec.nm and not is_archived limit 1;
    if fid is null then
      fid := gen_random_uuid();
      insert into nav.folder (id, tree, section, parent_id, name, sort_order, path)
      select fid, p.tree, p.section, disp, rec.nm, rec.so, p.path || fid::text || '/' from nav.folder p where p.id = disp;
    end if;
    update nav.item i set folder_id = fid
      from rpt.report r
     where i.folder_id = disp and i.kind = 'report' and r.id = i.report_id and r.code = any (rec.codes);
    update nav.item i set folder_id = fid
     where i.folder_id = disp and i.kind = 'link' and i.url = any (rec.urls);
  end loop;
end $$;
