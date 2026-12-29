-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: one PO column, Total row over all rows.
-- User: "why showing 2 columns keep one as a po number and why the net payable is not matching up with the summed up
-- data shown in the columns".
--  * PO: the view PULSE.V_FIN_CREDITORS now gives PO_NO = the SAP PO, else the PO read from an advance text
--    (snowflake/fin-creditors/01_v_fin_creditors.sql, applied 29-Dec; 28-Dec: 8,216 lines = 7,189 SAP + 1,027 advance).
--    So 02-DETAIL drops the separate Advance PO column (adv_po stays on CASHFLOW).
--  * Total: the open-documents table summed only the rows it loaded (1,000), not every document, so it did not match the
--    cards (Payable 646 Cr). fullTotals makes it the server grand total of every matching row ("Total (all rows)").
-- Only visual d1 changes. Safe to re-run.

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' and jsonb_array_length(p->'visuals') > 0 then
                    jsonb_set(p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'id' = 'd1' and v->>'type' = 'table' and jsonb_typeof(v->'dims') = 'array' then
                                 v || jsonb_build_object('fullTotals', true,
                                        'dims', coalesce((select jsonb_agg(a.e order by a.ord)
                                                            from jsonb_array_elements(v->'dims') with ordinality a(e, ord)
                                                           where a.e <> '"adv_po"'::jsonb), '[]'::jsonb))
                               else v end
                               order by vi)
                        from jsonb_array_elements(p->'visuals') with ordinality pv(v, vi)))
                  else p end
                  order by pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
