-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: Total row over ALL rows on every table.
-- User: "in the creditors report add fullTotals to all tables".
--  * A flat table sums only the rows it loaded (limit 500 / 1,000 / 5,000), so its Total can differ from the cards.
--    fullTotals asks the server for the grand total of every matching row ("Total (all rows)"), as 0070 did for d1.
--  * Tree tables (aa0, cf0, od0, tree1) already take their Total from a server query over all rows (TreeTable.tsx), and
--    the frontend ignores fullTotals on tree / pivot tables, so they are left as they are.
-- Every table visual without tree / pivot gets fullTotals = true; nothing else changes. Safe to re-run.

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' and jsonb_array_length(p->'visuals') > 0 then
                    jsonb_set(p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'type' = 'table' and not (v ? 'tree') and not (v ? 'pivot') then
                                 v || jsonb_build_object('fullTotals', true)
                               else v end
                               order by vi)
                        from jsonb_array_elements(p->'visuals') with ordinality pv(v, vi)))
                  else p end
                  order by pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
