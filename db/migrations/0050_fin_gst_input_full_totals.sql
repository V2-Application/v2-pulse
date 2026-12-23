-- 23-Dec-2026 (Finance, Dhyanu): the Total row of the GST INPUT reports adds up every matching row, not only the rows
-- the table shows. On 01-VND-PUR-INV-WISE-GST-INPUT > VND-INV (1,000 rows shown) the Total read MTD DIFF MM-FI
-- -8,718.06 while the whole month was -6,17,292.09.
--
-- Every table visual of these three library reports gets "fullTotals": true (the existing opt-in: one summary query
-- over all matching rows; the row is labelled "Total (all rows)"; with a number filter on it falls back to the loaded
-- rows). Pivot and tree tables ignore the switch. Nothing else in the definitions changes.
--   4716fcc7-88e4-4d3a-9af8-004f4a71ec91  01-VND-PUR-INV-WISE-GST-INPUT
--   c7f83058-5390-46b8-9bbb-3ade15209f79  02-VND-PUR-DATE-WISE-INV-WISE-GST-INPUT
--   b68488ea-c347-4f2d-8238-eed9b896ea9b  05-STO-PUR-INV-WISE-GST-INPUT
-- Safe to re-run; a report that is not in this database is skipped.
update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' then
                    jsonb_set(p, '{visuals}', (
                      select coalesce(jsonb_agg(case when v->>'type' = 'table' then v || '{"fullTotals": true}'::jsonb else v end
                                                order by vo), '[]'::jsonb)
                        from jsonb_array_elements(p->'visuals') with ordinality as x(v, vo)))
                  else p end
                  order by po)
           from jsonb_array_elements(r.definition->'pages') with ordinality as y(p, po))),
       updated_at = now()
 where r.id in ('4716fcc7-88e4-4d3a-9af8-004f4a71ec91', 'c7f83058-5390-46b8-9bbb-3ade15209f79',
                'b68488ea-c347-4f2d-8238-eed9b896ea9b')
   and jsonb_typeof(r.definition->'pages') = 'array'
   and exists (select 1
                 from jsonb_array_elements(r.definition->'pages') p,
                      jsonb_array_elements(case when jsonb_typeof(p->'visuals') = 'array' then p->'visuals' else '[]'::jsonb end) v
                where v->>'type' = 'table' and coalesce(v->>'fullTotals', '') <> 'true');
