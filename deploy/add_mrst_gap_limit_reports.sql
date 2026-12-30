set client_encoding = 'UTF8';
-- Planning > DISPLAY (23-Dec-2026, V65022 / Mohit Kumar, user: "keep MRST - BGT VS AUTO as it is - we will add 2 new reports,
-- MRST BGT VS AUTO < 70% and > 130%, same for the other report (MODEL), with all the new changes"):
--   pln-current-mrst-copy-21  MRST - BGT VS AUTO < 70%     rows whose BGT VS AUTO QTY GAP is below -30% (ratio < 70%)
--   pln-current-mrst-copy-22  MRST - BGT VS AUTO > 130%    ... above +30% (ratio > 130%)
--   (copies 9, 10, 13, 14 are Pinku's MRDC - BGT VS AUTO / MODEL < 70% / > 130% - branch pinku/mrdc-gap-fill-rate)
--   pln-current-mrst-copy-11  MRST - BGT VS MODEL < 70%    BGT VS MODEL QTY GAP below -30%
--   pln-current-mrst-copy-12  MRST - BGT VS MODEL > 130%   ... above +30%
-- Pages /mis/stk-plan-mrst-gap-c11, c12, c21, c22 (pages/stmj-explorer.js), server pulse/modules/mis_stk_plan_div.py COPY_PICK.
-- Each card is filed right after its report's card (MRST - BGT VS AUTO / MODEL), in that card's folder. Run at start-up by
-- pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent: a report and its card are made only when the report is new, so a card
-- deleted or moved in the library later stays as the library has it.
do $$
declare
  rec  record;
  rid  uuid;
  fid  uuid;
  so   int;
begin
  for rec in select * from (values
      (21, 'MRST - BGT VS AUTO < 70%',   1, 2, 'BGT VS AUTO QTY GAP below -30% (BGT MBQ / AUTO L(7D) under 70%)'),
      (22, 'MRST - BGT VS AUTO > 130%',  1, 4, 'BGT VS AUTO QTY GAP above +30% (BGT MBQ / AUTO L(7D) over 130%)'),
      (11, 'MRST - BGT VS MODEL < 70%',  2, 2, 'BGT VS MODEL QTY GAP below -30% (BGT MBQ / MODEL MBQ under 70%)'),
      (12, 'MRST - BGT VS MODEL > 130%', 2, 4, 'BGT VS MODEL QTY GAP above +30% (BGT MBQ / MODEL MBQ over 130%)')
    ) v(n, nm, src, off, rule)
  loop
    if exists (select 1 from rpt.report where code = 'pln-current-mrst-copy-' || rec.n) then
      continue;
    end if;
    insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
    select 'pln-current-mrst-copy-' || rec.n, rec.nm,
           'MRST - ' || (case rec.src when 1 then 'BGT VS AUTO' else 'BGT VS MODEL' end) || ' rows whose ' || rec.rule
             || ', with FILL RATE %, the fixture GAP flag and the BGT VS ' || (case rec.src when 1 then 'AUTO' else 'MODEL' end)
             || ' QTY column; GAP flags at +/-30%. Same tabs (ONE LINER, ST DIV, ST FL DIV, ST FL SUBDIV, ST-SSN, ST_MAJCAT). Rebuilt every morning.',
           t.layer, t.owner_dept, t.owner_name, t.kind,
           'https://v2pulse.v2retail.com/mis/stk-plan-mrst-gap-c' || rec.n || '?tab=st-div', t.tags, t.matrix
      from rpt.report t where t.code = 'pln-current-mrst-copy-' || rec.src
    returning id into rid;
    if rid is null then raise exception 'template report pln-current-mrst-copy-% not found', rec.src; end if;
    select i.folder_id, i.sort_order into fid, so from nav.item i join rpt.report r on r.id = i.report_id
      join nav.folder f on f.id = i.folder_id
     where r.code = 'pln-current-mrst-copy-' || rec.src and not f.is_archived
     order by i.created_at limit 1;
    if fid is not null then
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so + rec.off);
    end if;
  end loop;
end $$;
