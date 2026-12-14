set client_encoding = 'UTF8';
-- Planning > STK PLAN (14-Dec-2026): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- User: "both reports have 3 or 4 gaps - a separate gap report for each gap, with hierarchy, and a separate link here; click it
-- and one gap shows in one report". Six GAP · Detailed cards, right below CURRENT MRDC DISPLAY GAP, in this order:
--   MRST FIXTURE GAP    /mis/stk-plan-mrst-gap-fix      MRDC GND GAP        /mis/stk-plan-mrdc-gap-gnd
--   MRST QTY GAP        /mis/stk-plan-mrst-gap-qty      MRDC QTY GAP        /mis/stk-plan-mrdc-gap-qty
--   MRST CONTB% GAP     /mis/stk-plan-mrst-gap-contb    MRDC FILL RATE GAP  /mis/stk-plan-mrdc-gap-fill
-- The folder = the one holding the CURRENT MRST card (Planning > STK PLAN, dept:MERCH) - CURRENT MRDC also has a card in
-- Sourcing > PLANNING > STK PLAN, which is not this folder. Layer / owner / matrix copied from the CURRENT MRDC report.
-- The first version's two combined reports (pln-mrst-gap-hierarchy, pln-mrdc-gap-hierarchy - filed in the Sourcing folder by
-- mistake) are removed. A later move or rename in the library is never undone.
do $$
declare
  fid  uuid;
  so   int;
  rid  uuid;
  r    record;
begin
  -- the first version's combined reports (made only by this script)
  delete from nav.item where report_id in (select id from rpt.report where code in ('pln-mrst-gap-hierarchy', 'pln-mrdc-gap-hierarchy'));
  delete from rpt.report where code in ('pln-mrst-gap-hierarchy', 'pln-mrdc-gap-hierarchy');

  select i.folder_id into fid from nav.item i join rpt.report rr on rr.id = i.report_id
   where rr.code = 'pln-current-mrst-display-gap' limit 1;
  if fid is null then raise exception 'CURRENT MRST DISPLAY GAP card not found'; end if;
  select i.sort_order into so from nav.item i join rpt.report rr on rr.id = i.report_id
   where rr.code = 'pln-current-mrdc-display-gap' and i.folder_id = fid limit 1;
  if so is null then
    select coalesce(max(sort_order), 0) into so from nav.item where folder_id = fid;
  end if;

  for r in select * from (values
      (1, 'pln-mrst-fixture-gap', 'MRST FIXTURE GAP', '/mis/stk-plan-mrst-gap-fix',
       'One gap of CURRENT MRST DISPLAY GAP as a drill-down tree Zone > Region > Store > Floor > Division > Sub-division > Maj-cat: BGT fixtures vs model / auto (L-7D), installed vs BGT.'),
      (2, 'pln-mrst-qty-gap', 'MRST QTY GAP', '/mis/stk-plan-mrst-gap-qty',
       'One gap of CURRENT MRST DISPLAY GAP as a drill-down tree Zone > Region > Store > Floor > Division > Sub-division > Maj-cat: BGT MBQ vs model / auto / LYSP, GAP beyond +/-20%.'),
      (3, 'pln-mrst-contb-gap', 'MRST CONTB% GAP', '/mis/stk-plan-mrst-gap-contb',
       'One gap of CURRENT MRST DISPLAY GAP as a drill-down tree Zone > Region > Store > Floor > Division > Sub-division > Maj-cat: 0001 stock share vs BGT / MTD sale share, GAP beyond +/-20%.'),
      (4, 'pln-mrdc-gnd-gap', 'MRDC GND GAP', '/mis/stk-plan-mrdc-gap-gnd',
       'One gap of CURRENT MRDC DISPLAY GAP (DC level) as a drill-down tree Segment > Division > Sub-division > Maj-cat: GND vs model / auto / LYSP.'),
      (5, 'pln-mrdc-qty-gap', 'MRDC QTY GAP', '/mis/stk-plan-mrdc-gap-qty',
       'One gap of CURRENT MRDC DISPLAY GAP (DC level) as a drill-down tree Segment > Division > Sub-division > Maj-cat: display MBQ vs model / auto.'),
      (6, 'pln-mrdc-fill-rate-gap', 'MRDC FILL RATE GAP', '/mis/stk-plan-mrdc-gap-fill',
       'One gap of CURRENT MRDC DISPLAY GAP (DC level) as a drill-down tree Segment > Division > Sub-division > Maj-cat: 0001 stock vs display MBQ (fill rate %), with DC stock.')
    ) v(n, code, name, path, descr) order by n
  loop
    select id into rid from rpt.report where code = r.code;
    if rid is null then
      insert into rpt.report (code, name, description, layer, owner_dept, owner_name, kind, url, tags, matrix)
      select r.code, r.name, r.descr, t.layer, t.owner_dept, t.owner_name, t.kind, 'https://v2pulse.v2retail.com' || r.path, t.tags, t.matrix
        from rpt.report t where t.code = 'pln-current-mrdc-display-gap'
      returning id into rid;
    end if;
    if not exists (select 1 from nav.item where report_id = rid) then
      update nav.item set sort_order = sort_order + 1 where folder_id = fid and sort_order > so + r.n - 1;
      insert into nav.item (folder_id, kind, report_id, sort_order) values (fid, 'report', rid, so + r.n);
    end if;
  end loop;
end $$;
