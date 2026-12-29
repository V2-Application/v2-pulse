-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: PO number on 02-DETAIL.
-- User: "in the creditor report there is no PO NO columns?" / "yes add the po no column and open the PR".
--
-- The dataset already has both fields (since 0036); no page showed them:
--  * po_no  "PO number"              = GOLD.CREDITORS_OPEN_ITEM.PO_NO from SAP ZRFI_CREDITOR02. SAP fills it on MIRO
--    invoices (RE) only: 28-Dec 7,176 of 7,709 RE lines; KA / KR / SA / UE lines never carry a PO.
--  * adv_po "Advance PO (from text)" = PO read from the text of special-GL A advances (PO52*13421 = 5200013421),
--    28-Dec 1,027 of 2,754 advance lines.
-- Both go into the open-documents table (visual d1) right after the MIRO number.
-- Only that table's column list changes; the rest of the live definition is left as it is.
-- Safe to re-run: a table that already has po_no is skipped.

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when jsonb_typeof(p->'visuals') = 'array' and jsonb_array_length(p->'visuals') > 0 then
                    jsonb_set(p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'id' = 'd1' and v->>'type' = 'table' and jsonb_typeof(v->'dims') = 'array'
                                         and not (v->'dims' ? 'po_no') then
                                 jsonb_set(v, '{dims}', (
                                   select jsonb_agg(z.e order by z.ord)
                                     from (select a.e, a.ord::numeric as ord
                                             from jsonb_array_elements(v->'dims') with ordinality a(e, ord)
                                           union all
                                           select x.e, coalesce((select b.ord::numeric
                                                                   from jsonb_array_elements_text(v->'dims') with ordinality b(t, ord)
                                                                  where b.t = 'miro_no' limit 1), 1000) + x.k
                                             from (values ('"po_no"'::jsonb, 0.1), ('"adv_po"'::jsonb, 0.2)) x(e, k)) z))
                               else v end
                               order by vi)
                        from jsonb_array_elements(p->'visuals') with ordinality pv(v, vi)))
                  else p end
                  order by pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
