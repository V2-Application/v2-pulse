set client_encoding = 'UTF8';
-- Planning > GAP REPORTS > BGT VS LYSP SALE GAP (10-Dec-2026, user: "they want to do something like this" [MDM > GAP REPORT >
-- PO RAISING GAP: one sub-folder per gap condition with a 1_LINER and a GAP REPORT] "... we have one core report which is to be
-- made into these" / "Yes, build 4 folders"). Every entry opens the one core report pln-sale-mth-gap
-- (/mis/pln-explorer?rpt=pln-sale-mth-gap): &gap=<condition> locks it to that condition, &one=1 (1_LINER) opens its
-- GAP COUNT SUMMARY panel (stmj-explorer.js, PLN block, GAPC). Matrix gap_one = One liner column, gap_detail = Detailed.
-- No ATR (user chose to build without it). The core report also stays at the top of GAP REPORTS. Idempotent.
do $$
declare
  t     rpt.report%rowtype;
  gr    nav.folder%rowtype;
  core  uuid;
  top   uuid;
  base  text;
  x     record;
  fid   uuid;
  rid   uuid;
  so    int;

begin
  select r.* into t from rpt.report r where r.code = 'pln-sale-mth-gap';
  if not found then raise exception 'Core report pln-sale-mth-gap not found (run add_pln_sale_mth_gap.sql first)'; end if;
  core := t.id;
  base := t.url;
  select f.* into gr from nav.folder f
   where f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS' and not f.is_archived
   order by f.created_at limit 1;
  if not found then raise exception 'No top-level GAP REPORTS folder in the Planning tree (dept:MERCH)'; end if;

  -- the folder BGT VS LYSP SALE GAP
  select id into top from nav.folder where tree = gr.tree and parent_id = gr.id and upper(name) = 'BGT VS LYSP SALE GAP' and not is_archived;
  if top is null then
    top := gen_random_uuid();
    insert into nav.folder (id, tree, parent_id, name, description, path, sort_order, section)
    values (top, gr.tree, gr.id, 'BGT VS LYSP SALE GAP',
            'BGT vs LYSP SALE GAP by gap condition: DIFF-(BGT-LYSP)-V / GAP-(BGT-LYSP)-Q above 130% or below 70%.',
            gr.path || top || '/', (select coalesce(max(sort_order), 0) + 10 from nav.folder where parent_id = gr.id), gr.section);
  end if;

  -- (folder, sort, code, name, url suffix, matrix): the folder's own two, then 2 per condition
  for x in
    select * from (values
      (null::text, 10, 'pln-sale-mth-gap-1l', 'BGT VS LYSP SALE GAP 1_LINER', '&one=1', 'report_one',   -- 10-Dec-2026: under REPORT (move_pln_sale_gap_core_to_report.sql)
       'Counts by SEG / DIV / SUB DIV / MAJ CAT (GAP COUNT SUMMARY) of BGT vs LYSP SALE GAP rows: >130% / <70% / 70-130% for V and Q.'),
      (null, 20, 'pln-sale-mth-gap', null, null, null, null),
      ('DIFF GAP V (>130%)', 10, 'pln-sale-mth-gap-v-gt130-1l', 'DIFF GAP V (>130%) 1_LINER', '&gap=v-gt130&one=1', 'gap_one', 'Count of store x maj-cat rows whose DIFF-(BGT-LYSP)-V is above 130%, by SEG / DIV / SUB DIV / MAJ CAT.'),
      ('DIFF GAP V (>130%)', 20, 'pln-sale-mth-gap-v-gt130', 'DIFF GAP V (>130%) GAP REPORT', '&gap=v-gt130', 'gap_detail', 'BGT vs LYSP SALE GAP rows whose DIFF-(BGT-LYSP)-V is above 130% (BGT VS LYSP DIFF GAP V = >130%).'),
      ('DIFF GAP V (<70%)', 10, 'pln-sale-mth-gap-v-lt70-1l', 'DIFF GAP V (<70%) 1_LINER', '&gap=v-lt70&one=1', 'gap_one', 'Count of store x maj-cat rows whose DIFF-(BGT-LYSP)-V is below 70%, by SEG / DIV / SUB DIV / MAJ CAT.'),
      ('DIFF GAP V (<70%)', 20, 'pln-sale-mth-gap-v-lt70', 'DIFF GAP V (<70%) GAP REPORT', '&gap=v-lt70', 'gap_detail', 'BGT vs LYSP SALE GAP rows whose DIFF-(BGT-LYSP)-V is below 70% (BGT VS LYSP DIFF GAP V = <70%).'),
      ('DIFF GAP Q (>130%)', 10, 'pln-sale-mth-gap-q-gt130-1l', 'DIFF GAP Q (>130%) 1_LINER', '&gap=q-gt130&one=1', 'gap_one', 'Count of store x maj-cat rows whose GAP-(BGT-LYSP)-Q is above 130%, by SEG / DIV / SUB DIV / MAJ CAT.'),
      ('DIFF GAP Q (>130%)', 20, 'pln-sale-mth-gap-q-gt130', 'DIFF GAP Q (>130%) GAP REPORT', '&gap=q-gt130', 'gap_detail', 'BGT vs LYSP SALE GAP rows whose GAP-(BGT-LYSP)-Q is above 130% (BGT VS LYSP DIFF GAP Q = >130%).'),
      ('DIFF GAP Q (<70%)', 10, 'pln-sale-mth-gap-q-lt70-1l', 'DIFF GAP Q (<70%) 1_LINER', '&gap=q-lt70&one=1', 'gap_one', 'Count of store x maj-cat rows whose GAP-(BGT-LYSP)-Q is below 70%, by SEG / DIV / SUB DIV / MAJ CAT.'),
      ('DIFF GAP Q (<70%)', 20, 'pln-sale-mth-gap-q-lt70', 'DIFF GAP Q (<70%) GAP REPORT', '&gap=q-lt70', 'gap_detail', 'BGT vs LYSP SALE GAP rows whose GAP-(BGT-LYSP)-Q is below 70% (BGT VS LYSP DIFF GAP Q = <70%).')
    ) v(folder, sort, code, name, sfx, matrix, descr)
  loop
    -- where it goes
    if x.folder is null then
      fid := top;
    else
      select id into fid from nav.folder where parent_id = top and name = x.folder and not is_archived;
      if fid is null then
        fid := gen_random_uuid();
        insert into nav.folder (id, tree, parent_id, name, description, path, sort_order, section)
        values (fid, gr.tree, top, x.folder, 'BGT vs LYSP SALE GAP locked to ' || x.folder || ': its 1_LINER (counts) and GAP REPORT (rows).',
                gr.path || top || '/' || fid || '/',
                case x.folder when 'DIFF GAP V (>130%)' then 10 when 'DIFF GAP V (<70%)' then 20 when 'DIFF GAP Q (>130%)' then 30 else 40 end, gr.section);
      end if;
    end if;
    -- the report entry (the core report itself, or a link that opens it with a condition)
    if x.name is null then
      rid := core;
    else
      select id into rid from rpt.report where code = x.code;
      if rid is null then
        insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
        values (x.code, x.name, x.descr, t.layer, t.owner_dept, t.owner_name, t.kind, base || x.sfx, t.tags, x.matrix)
        returning id into rid;
      else
        update rpt.report set name = x.name, description = x.descr, url = base || x.sfx, matrix = x.matrix where id = rid;
      end if;
    end if;
    if not exists (select 1 from nav.item where folder_id = fid and report_id = rid) then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, x.sort);
    end if;
  end loop;
end $$;

select f.path, f.name folder, i.sort_order, r.code, r.name, r.matrix, r.url
  from nav.folder f join nav.item i on i.folder_id = f.id join rpt.report r on r.id = i.report_id
 where f.path like '/e7094994-7430-4261-9a57-95ce2b695726/%' and f.parent_id is not null and not f.is_archived
 order by f.path, i.sort_order;
