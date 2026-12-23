set client_encoding = 'UTF8';
-- Retail Support > DEPT STRUCTURE > 03-RETAIL HR > GAP REPORT > Retail Planning (18-Dec-2026, V64150: "rename this report GND GAP -
-- DETAILED GRID to INSTALLED VS CURRENT GND GAP REPORT and this report will be in this folder ... Retail Planning, and also add the
-- DIV WISE SPACE VS SALE CONTRIBUTION, SSN WISE SPACE VS SALE CONTRIBUTION to this folder").
--   gnd-gap                  renamed INSTALLED VS CURRENT GND GAP REPORT, moved from GAP REPORT > GND GAP (with its ONE LINER)
--   div-ssn-space-sale-gap   DIV WISE SPACE VS SALE CONTRIBUTION, moved from GAP REPORT
--   ssn-div-space-sale-gap   SSN WISE SPACE VS SALE CONTRIBUTION, moved from GAP REPORT
-- Only entries still in their old folders (GAP REPORT, GAP REPORT > GND GAP) are moved, so a later move in the library is never
-- undone. Idempotent; run at start-up (seed.DEPLOY_FOLDER_SQL), before rs_oneliners (which files a one liner next to its report).
-- One DO block (start-up runs the first only).
do $$
declare
  hr   uuid;
  gap  uuid;
  rp   uuid;
  r    record;
begin
  select f.id into hr from nav.folder f join nav.folder p on p.id = f.parent_id
   where f.tree = 'custom:retailsupport' and f.section = 'reports' and f.name = '03-RETAIL HR' and p.name = 'DEPT STRUCTURE'
     and not f.is_archived order by f.created_at limit 1;
  if hr is null then raise exception 'Retail Support > DEPT STRUCTURE > 03-RETAIL HR not found'; end if;
  select id into gap from nav.folder where parent_id = hr and name = 'GAP REPORT' and not is_archived order by created_at limit 1;
  if gap is null then raise exception 'Retail Support > 03-RETAIL HR > GAP REPORT not found'; end if;
  select id into rp from nav.folder where parent_id = gap and name = 'Retail Planning' and not is_archived order by created_at limit 1;
  if rp is null then raise exception 'Retail Support > 03-RETAIL HR > GAP REPORT > Retail Planning not found'; end if;

  update rpt.report set name = 'INSTALLED VS CURRENT GND GAP REPORT' where code = 'gnd-gap' and name <> 'INSTALLED VS CURRENT GND GAP REPORT';

  for r in select * from (values ('gnd-gap', 10), ('gnd-gap-one-liner', 10), ('div-ssn-space-sale-gap', 20),
                                 ('ssn-div-space-sale-gap', 30)) v(code, so) loop
    -- the old places: GAP REPORT itself or its GND GAP folder
    if exists (select 1 from nav.item i join rpt.report x on x.id = i.report_id where x.code = r.code and i.folder_id = rp) then
      delete from nav.item i using rpt.report x
       where x.id = i.report_id and x.code = r.code
         and i.folder_id in (select gap union select id from nav.folder where parent_id = gap and name = 'GND GAP');
    else
      update nav.item i set folder_id = rp, sort_order = r.so
        from rpt.report x
       where x.id = i.report_id and x.code = r.code
         and i.folder_id in (select gap union select id from nav.folder where parent_id = gap and name = 'GND GAP');
    end if;
  end loop;
end $$;

select f.name as folder, i.sort_order, r.code, r.name, r.url
  from nav.item i join nav.folder f on f.id = i.folder_id join rpt.report r on r.id = i.report_id
 where r.code in ('gnd-gap', 'gnd-gap-one-liner', 'div-ssn-space-sale-gap', 'ssn-div-space-sale-gap')
 order by i.sort_order, r.code;
