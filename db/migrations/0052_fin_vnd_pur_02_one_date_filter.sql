-- 23-Dec-2026 (Finance, Dhyanu): fix for 0051. The ledger tabs of 02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT
-- (c7f83058-5390-46b8-9bbb-3ade15209f79) showed "No data for these filters".
-- Cause: a report keeps one set of picked filters for all its pages, and also applies the ones the open page does not
-- show. LOB-DIV / VND-STATE / VND open with GRC DT = yesterday; that filter stayed on the ledger tabs, where no cleared bill
-- or advance has a GRC on that day (CLEARED this FY 55,840 rows, with GRC DT 22-Dec 0 rows).
-- Fix:
-- 1. Dataset fin_vnd_pur_02 gets the field rpt_date "DATE (GRC DT / PI DT)" = view column RPT_DATE: the GRC date on the
--    date-wise rows (KIND DW), the PI date on the ledger rows (KIND LEDGER). Already in V2RETAIL.PULSE.V_FIN_VND_PUR_02.
-- 2. Every page of the report filters dates on rpt_date (the GRC DT / PI DT slicers become rpt_date, same presets), so a
--    date carried from one page to another always means the right date there.
-- 3. The LOB, DIV and DOC-TYPE slicers are removed: each exists on one kind of row only, so a pick there emptied the
--    other pages without showing a chip. LOB / DIV stay as the rows of LOB-DIV; DOC-TYPE stays a column with its own
--    column filter.
-- 4. The ledger table titles say which date the filter is, and that Clear filters gives the page its own default.
-- Safe to re-run; a database without the report or the dataset is skipped.

update bi.dataset
   set dimensions = dimensions || '[{"key": "rpt_date", "label": "DATE (GRC DT / PI DT)", "col": "RPT_DATE", "type": "date", "group": "Time"}]'::jsonb,
       updated_at = now()
 where code = 'fin_vnd_pur_02'
   and not exists (select 1 from jsonb_array_elements(dimensions) d where d->>'key' = 'rpt_date');

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  p
                  || jsonb_build_object('slicers', coalesce((
                       select jsonb_agg(case when s->>'dim' in ('date', 'pi_dt') then s || '{"dim": "rpt_date"}'::jsonb else s end
                                        order by so)
                         from jsonb_array_elements(case when jsonb_typeof(p->'slicers') = 'array' then p->'slicers' else '[]'::jsonb end)
                              with ordinality as x(s, so)
                        where coalesce(s->>'dim', '') not in ('segment', 'division', 'doc_type')), '[]'::jsonb))
                  || case p->>'name'
                       when 'VND-INV-CLEARED' then jsonb_build_object('visuals', jsonb_set(p->'visuals', '{0,title}',
                         '"VND-INV-CLEARED (bills paid / adjusted; the date filter is the PI DT; opens on this FY, Clear filters goes back to it)"'))
                       when 'VND-INV-UNCLEARED-CRD.' then jsonb_build_object('visuals', jsonb_set(p->'visuals', '{0,title}',
                         '"VND-INV-UNCLEARED-CRD. (bills not yet paid, bill value 0 or more; the date filter is the PI DT; Clear filters = all dates)"'))
                       when 'VND-INV-UNCLEARED-ADV' then jsonb_build_object('visuals', jsonb_set(p->'visuals', '{0,title}',
                         '"VND-INV-UNCLEARED-ADV (open items below 0: advances, debit notes; the date filter is the PI DT; Clear filters = all dates)"'))
                       else '{}'::jsonb end
                  order by po)
           from jsonb_array_elements(r.definition->'pages') with ordinality as y(p, po))),
       updated_at = now()
 where r.id = 'c7f83058-5390-46b8-9bbb-3ade15209f79'
   and r.dataset_code = 'fin_vnd_pur_02'
   and exists (select 1 from bi.dataset d where d.code = 'fin_vnd_pur_02'
                  and exists (select 1 from jsonb_array_elements(d.dimensions) x where x->>'key' = 'rpt_date'))
   and jsonb_typeof(r.definition->'pages') = 'array'
   and exists (select 1 from jsonb_array_elements(r.definition->'pages') p,
                             jsonb_array_elements(case when jsonb_typeof(p->'slicers') = 'array' then p->'slicers' else '[]'::jsonb end) s
                where s->>'dim' in ('date', 'pi_dt', 'segment', 'division', 'doc_type'));
