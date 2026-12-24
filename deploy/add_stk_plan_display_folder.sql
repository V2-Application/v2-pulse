set client_encoding = 'UTF8';
-- Planning > DISPLAY (15-Dec-2026): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- User: "create a new folder DISPLAY; from CURRENT MRST DISPLAY GAP a separate gap report for each gap - fixture gondola gap:
-- BGT VS MODEL-FIX, BGT VS MODEL-G/D%, BGT VS AUTO(L7D)-FIX, BGT VS AUTO(L7D)-G/D%, INST GONDOLA VS BGT FIX (5); stk qty gap:
-- BGT VS MODEL / AUTO / LYSP QTY GAP (3)". Folders (15-Dec, user: "not under STK PLAN - outside, after RXL- PLAN/TARGET"):
-- DISPLAY is a top-level Planning folder (same tree / level as STK PLAN), placed right after RXL- PLAN/TARGET. The first run had
-- made it inside STK PLAN: that folder is moved out, once.
--   DISPLAY    the 5 fixture gap reports directly in it (no sub-folders)   /mis/stk-plan-mrst-gap-dfix*
--   STK PLAN   the 3 qty gap reports, after CURRENT MRDC DISPLAY GAP         /mis/stk-plan-mrst-gap-dqty*
-- Pages / APIs: pulse/modules/mis_mrst_gap_hier.py (DISPLAY_GAPS). Layer / owner / matrix copied from CURRENT MRST DISPLAY GAP.
-- A folder or card the user later moves, renames or archives is never re-made or moved back.
-- 22-Dec-2026 (user: "remove these report BGT VS MODEL QTY GAP, BGT VS AUTO QTY GAP, BGT VS LYSP QTY GAP" from Planning >
-- STK PLAN OTHER-LOC): the 3 qty gap cards are no longer filed here. This script re-made any of the 8 cards that had no card
-- anywhere, so a removed qty gap card came back at the next start; now only the 5 fixture gap cards are kept filed. The 3
-- reports' rpt.report rows and pages (/mis/stk-plan-mrst-gap-dqty*) stay, so their links still open.
do $$
declare
  stk   nav.folder%rowtype;
  dsp   nav.folder%rowtype;
  fid   uuid;
  tgt   uuid;
  rid   uuid;
  so    int;
  r     record;
  isnew boolean;
begin
  -- 24-Dec-2026: the card's TOP-LEVEL folder (path root) - the card may sit in a sub-folder (DISPLAY > CURRENT MRST DISPLAY GAP,
  -- deploy/display_section_folders.sql); its own folder made this script build its folders one level too deep
  select t.* into stk from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report rr on rr.id = i.report_id
    join nav.folder t on t.id = split_part(f.path, '/', 2)::uuid
   where rr.code = 'pln-current-mrst-display-gap' and f.tree = 'dept:MERCH' and not f.is_archived limit 1;
  if not found then raise exception 'CURRENT MRST DISPLAY GAP card (Planning > STK PLAN) not found'; end if;

  -- the first run's DISPLAY inside STK PLAN: move it (and its sub-folders) to STK PLAN's level
  select * into dsp from nav.folder
   where tree = stk.tree and parent_id = stk.id and upper(name) = 'DISPLAY' and not is_archived limit 1;
  if found and not exists (select 1 from nav.folder where tree = stk.tree and parent_id is not distinct from stk.parent_id
                                                     and upper(name) = 'DISPLAY' and not is_archived) then
    update nav.folder set path = replace(path, dsp.path, coalesce(left(stk.path, length(stk.path) - length(stk.id::text) - 1), '/') || dsp.id || '/')
     where path like dsp.path || '%';
    update nav.folder set parent_id = stk.parent_id, sort_order = 0 where id = dsp.id;
  end if;

  select * into dsp from nav.folder
   where tree = stk.tree and section is not distinct from stk.section and parent_id is not distinct from stk.parent_id
     and upper(name) = 'DISPLAY' and not is_archived limit 1;
  if not found then
    fid := gen_random_uuid();
    insert into nav.folder (id, tree, section, parent_id, name, description, path, sort_order)
    values (fid, stk.tree, stk.section, stk.parent_id, 'DISPLAY',
            'CURRENT MRST DISPLAY GAP split into one report per fixture (gondola) gap',
            coalesce(left(stk.path, length(stk.path) - length(stk.id::text) - 1), '/') || fid || '/', 0)
    returning * into dsp;
  end if;
  -- placed right after RXL- PLAN/TARGET (only when it was just made / moved: sort_order 0), the folders after it move down one
  if dsp.sort_order = 0 then
    select sort_order into so from nav.folder
     where tree = stk.tree and parent_id is not distinct from stk.parent_id and section is not distinct from stk.section
       and regexp_replace(upper(name), '[^A-Z]', '', 'g') = 'RXLPLANTARGET' and not is_archived limit 1;
    if so is null then
      select coalesce(max(sort_order), 0) into so from nav.folder
       where tree = stk.tree and parent_id is not distinct from stk.parent_id and section is not distinct from stk.section and not is_archived;
    end if;
    update nav.folder set sort_order = sort_order + 1
     where tree = stk.tree and parent_id is not distinct from stk.parent_id and section is not distinct from stk.section
       and sort_order > so and id <> dsp.id;
    update nav.folder set sort_order = so + 1 where id = dsp.id returning * into dsp;
  end if;

  -- the 8 reports sit directly in DISPLAY (15-Dec, user: "in display folder direct show, do not create sub folder").
  -- The first version had them in sub-folders FIXTURE (GONDOLA) GAP / STK QTY GAP: their cards move up into DISPLAY
  -- and the sub-folders are deleted once empty.
  for r in select * from (values
      (10, 'pln-disp-bgt-vs-model-fix', 'BGT VS MODEL-FIX', 'dfixmdl', 'BGT fixtures - model fixtures (TTL BGT FIX-MTH - ST MDL GND)'),
      (20, 'pln-disp-bgt-vs-model-gd-pct', 'BGT VS MODEL-G/D%', 'dfixmdlpct', 'BGT fixtures / model fixtures - 1, in %'),
      (30, 'pln-disp-bgt-vs-auto-l7d-fix', 'BGT VS AUTO(L7D)-FIX', 'dfixl7d', 'BGT fixtures - auto fixtures of the last 7 days'),
      (40, 'pln-disp-bgt-vs-auto-l7d-gd-pct', 'BGT VS AUTO(L7D)-G/D%', 'dfixl7dpct', 'BGT fixtures / auto fixtures (L-7D) - 1, in %'),
      (50, 'pln-disp-inst-gondola-vs-bgt-fix', 'INST GONDOLA VS BGT FIX', 'dfixinst', 'Installed gondolas of the store floor - the floor''s BGT fixtures')
      -- 22-Dec-2026: BGT VS MODEL / AUTO / LYSP QTY GAP (pln-disp-bgt-vs-{model,auto,lysp}-qty-gap) removed by the user, not re-filed
    ) v(ord, code, name, k, descr) order by ord
  loop
    select id into rid from rpt.report where code = r.code;
    isnew := rid is null;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      select r.code, r.name,
             r.descr || '. One gap of CURRENT MRST DISPLAY GAP as a drill-down tree Zone > Region > Store > Floor > Division > Sub-division > Maj-cat.',
             t.layer, t.owner_dept, t.owner_name, t.kind, 'https://v2pulse.v2retail.com/mis/stk-plan-mrst-gap-' || r.k, t.tags, t.matrix
        from rpt.report t where t.code = 'pln-current-mrst-display-gap'
      returning id into rid;
      if rid is null then raise exception 'template report pln-current-mrst-display-gap not found'; end if;
    end if;
    -- fixture gaps go in DISPLAY; the 3 qty gaps go in STK PLAN, after CURRENT MRDC DISPLAY GAP
    -- (15-Dec, user: "put these three reports under STK PLAN folder")
    tgt := case when r.k like 'dqty%' then stk.id else dsp.id end;
    -- card still where an earlier version of this script put it (DISPLAY or its old sub-folders): move it
    update nav.item i set folder_id = tgt, sort_order = r.ord
      from nav.folder f
     where i.report_id = rid and i.folder_id = f.id and f.id <> tgt
       and (f.id = dsp.id or (f.parent_id = dsp.id and upper(f.name) in ('FIXTURE (GONDOLA) GAP', 'STK QTY GAP')));
    -- 22-Dec-2026 (user: "delete these reports from DISPLAY" - the 5 FIXTURE GAP cards): a card is filed only with a newly
    -- made report, so a card deleted in the library stays deleted
    if isnew and not exists (select 1 from nav.item where report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (tgt, 'report', rid, r.ord);
    end if;
  end loop;

  -- old sub-folders, only when nothing is left in them
  delete from nav.folder f
   where f.parent_id = dsp.id and upper(f.name) in ('FIXTURE (GONDOLA) GAP', 'STK QTY GAP')
     and not exists (select 1 from nav.item i where i.folder_id = f.id)
     and not exists (select 1 from nav.folder c where c.parent_id = f.id);
end $$;
