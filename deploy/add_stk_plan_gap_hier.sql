set client_encoding = 'UTF8';
-- Planning > STK PLAN (14-Dec-2026): run at start-up by pulse/seed.py (DEPLOY_FOLDER_SQL), idempotent.
-- 14-Dec (user: "a separate gap report for each gap, with hierarchy"): six GAP · Detailed cards were filed in Planning > STK
-- PLAN below CURRENT MRDC DISPLAY GAP - MRST FIXTURE GAP, MRST QTY GAP, MRST CONTB% GAP, MRDC GND GAP, MRDC QTY GAP,
-- MRDC FILL RATE GAP (pages /mis/stk-plan-mrst-gap-{fix,qty,contb}, /mis/stk-plan-mrdc-gap-{gnd,qty,fill}).
-- 15-Dec-2026 (user: "from this folder remove these reports"): the six cards are taken OUT of Planning > STK PLAN and are no
-- longer re-made at start-up (the display gaps now live in Planning > DISPLAY, one report per gap). Their rpt.report rows
-- and pages are kept, so their links still open. A card
-- someone files elsewhere by hand is left alone.
do $$
declare
  fid  uuid;
begin
  -- the first version's combined reports (made only by this script)
  delete from nav.item where report_id in (select id from rpt.report where code in ('pln-mrst-gap-hierarchy', 'pln-mrdc-gap-hierarchy'));
  delete from rpt.report where code in ('pln-mrst-gap-hierarchy', 'pln-mrdc-gap-hierarchy');

  select i.folder_id into fid from nav.item i join rpt.report rr on rr.id = i.report_id
   where rr.code = 'pln-current-mrst-display-gap' limit 1;
  if fid is null then return; end if;

  delete from nav.item
   where folder_id = fid
     and report_id in (select id from rpt.report where code in ('pln-mrst-fixture-gap', 'pln-mrst-qty-gap', 'pln-mrst-contb-gap',
                                                              'pln-mrdc-gnd-gap', 'pln-mrdc-qty-gap', 'pln-mrdc-fill-rate-gap'));
end $$;
