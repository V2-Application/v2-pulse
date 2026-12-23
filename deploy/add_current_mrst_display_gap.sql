set client_encoding = 'UTF8';
-- Planning > STK PLAN (08-Dec-2026, V65022): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
--  1. "Current MRST Display Gap" (MIS page /mis/stk-plan-explorer, tabs ST DIV / ST FL DIV / ST FL SUBDIV / ST-SSN /
--     ST_MAJCAT) filed in Planning > STK PLAN as a GAP · Detailed card, after ROLLING GAP.
--  2. The ROLLING GAP · ST-MJ card renamed "Planning Rolling GAP ST-MJ" (user) - only while it still has the old title,
--     so a later rename in the library is never undone.
-- v3 (08-Dec 11:30): the ROLLING GAP cards are nav.item LINK cards (title + url on the item, no rpt.report row), and there
-- are 16 folders named STK PLAN (one per division / CO / FA). The folder = the one holding the ROLLING GAP card, else the
-- top-level Planning STK PLAN (parent_id null). v2 had filed the card in the CO STK PLAN folder: that item is moved.
-- v4 (08-Dec-2026, user: "the naming of both reports should be in capital"): CURRENT MRST DISPLAY GAP and
-- PLANNING ROLLING GAP ST-MJ. Only the old / v3 spellings are renamed, so a later rename in the library is never undone.
-- v5 (22-Dec-2026, user: "move these reports into DISPLAY - no need to move the ROLLING GAP report"): the CURRENT MRST card
-- now sits in Planning > DISPLAY while the ROLLING GAP cards stay in STK PLAN OTHER-LOC. The card's folder = the folder it is
-- already in (Planning tree); the ROLLING GAP folder is used only to rename that card and to file a missing CURRENT MRST card.
do $$
declare
  fid  uuid;
  rfid uuid;
  rid  uuid;
  so   int;
begin
  select i.folder_id into fid from nav.item i join nav.folder f on f.id = i.folder_id
   where not f.is_archived and regexp_replace(upper(coalesce(i.title, '')), '[^A-Z]', '', 'g') in ('ROLLINGGAPSTMJ', 'PLANNINGROLLINGGAPSTMJ')
   order by f.parent_id is null desc, f.created_at limit 1;
  if fid is null then
    select f.id into fid from nav.folder f
     where upper(f.name) = 'STK PLAN' and f.parent_id is null and not f.is_archived and f.tree = 'dept:MERCH'
     order by f.created_at limit 1;
  end if;
  if fid is null then raise exception 'Planning STK PLAN folder not found'; end if;

  rfid := fid;
  update nav.item set title = 'PLANNING ROLLING GAP ST-MJ'
   where folder_id = rfid and (regexp_replace(upper(coalesce(title, '')), '[^A-Z]', '', 'g') = 'ROLLINGGAPSTMJ'
                              or title = 'Planning Rolling GAP ST-MJ');

  select id into rid from rpt.report where code = 'pln-current-mrst-display-gap';
  if rid is null then
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    select 'pln-current-mrst-display-gap', 'CURRENT MRST DISPLAY GAP',
           'The MRST (ST-MJ) report with tabs ST DIV, ST FL DIV, ST FL SUBDIV, ST-SSN, ST_MAJCAT - same numbers and columns as the ST-MJ Explorer, rolled up to the tab''s grain. Rebuilt every morning.',
           r.layer, r.owner_dept, r.owner_name, r.kind, 'https://v2pulse.v2retail.com/mis/stk-plan-explorer?tab=st-div', r.tags, 'gap_detail'
      from rpt.report r where r.code = 'pln-trf-gap'
    returning id into rid;
    if rid is null then raise exception 'template report pln-trf-gap not found'; end if;
  end if;
  update rpt.report set name = 'CURRENT MRST DISPLAY GAP', updated_at = now()
   where id = rid and name = 'Current MRST Display Gap';

  -- v5: keep the card where it is (it was moved by the user); the ROLLING GAP folder only when it has no Planning card
  select i.folder_id into fid from nav.item i join nav.folder f on f.id = i.folder_id
   where i.report_id = rid and f.tree = 'dept:MERCH' and not f.is_archived
   order by (i.folder_id = rfid) desc, i.created_at limit 1;
  if fid is null then fid := rfid; end if;

  -- only this report's own card (v2 misfiled it). 14-Dec-2026: only inside the Planning tree - the copy filed in
  -- B&M > PLANNING > STK PLAN (another department's tree) was deleted at every start.
  delete from nav.item where report_id = rid and folder_id <> fid
     and folder_id in (select id from nav.folder where tree = 'dept:MERCH');
  if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
    select coalesce(max(sort_order), 0) + 10 into so from nav.item where folder_id = fid;
    insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so);
  end if;
end $$;
