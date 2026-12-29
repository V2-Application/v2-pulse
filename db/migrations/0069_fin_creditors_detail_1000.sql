-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: 02-DETAIL loads 1,000 rows, not 5,000.
-- User: the 02-DETAIL page showed "page is not responding" after 0068 added two columns (5,000 rows x 30 columns);
-- "lower it to 1000 rows and release to main".
-- Only the open-documents table (visual d1) changes: limit 5000 -> 1000 and its title says 1,000 rows max.
-- Picking a vendor or division still narrows the list; a selection with more than 1,000 open documents is cut at
-- 1,000 (28-Dec: only MYND SOLUTIONS 203083 has more, 1,639).
-- Safe to re-run: sets the same values again.

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' and jsonb_array_length(p->'visuals') > 0 then
                    jsonb_set(p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'id' = 'd1' and v->>'type' = 'table' then
                                 v || jsonb_build_object('limit', 1000,
                                        'title', replace(coalesce(v->>'title', ''), '(5,000 rows max)', '(1,000 rows max)'))
                               else v end
                               order by vi)
                        from jsonb_array_elements(p->'visuals') with ordinality pv(v, vi)))
                  else p end
                  order by pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
