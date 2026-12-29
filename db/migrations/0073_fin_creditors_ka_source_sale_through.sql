-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: source RE of a tagged KA + 60-day sale-through.
-- User: "using those re for now 1 re can we find the po no and all things that we are doing the re rows" and
-- "make sure to show the sale through percentage as 60 days with 40% threshold".
-- Snowflake side (applied 29-Dec, snowflake/fin-creditors/03_creditors_ka_source_st.sql + 01_v_fin_creditors.sql):
--  * a KA tagged against exactly one RE (followed through re-tagged KAs) carries that RE PO, MIRO, GRN, gate entry and
--    vendor invoice no / date; SOURCE_RE / SOURCE_RE_COUNT / DETAIL_FROM say so. 28-Dec: 453 KAs, PO NO filled 8,216 -> 8,669.
--  * every trading bill gets the sale-through of its GRN: units sold within 60 days of the GRN date / units received
--    (pooled per article), band GREEN at 40% or more after 60 days, RED below; under 60 days GREEN EARLY / PENDING.
--    Discounting partners (M1, Kredx, ABCL, Ujjivan, SMFG) are not rated. ST_TERM splits credit term under / from 60 days.
-- This migration: 8 fields + 3 measures on the dataset (ratio measure st_pct = sold / received), 02-DETAIL gains
-- Source RE, band and ST %, new page SALE THROUGH after 02-DETAIL, ST % coloured red below 40% / green from 40%.
-- Safe to re-run: fields, columns and the page are added only when missing.

update bi.dataset d
   set dimensions = d.dimensions || coalesce((
         select jsonb_agg(n.e order by n.ord) from jsonb_array_elements($json$[{"key": "source_re", "label": "Source RE (KA tagged to one RE)", "col": "SOURCE_RE", "type": "text", "group": "Document"}, {"key": "source_re_count", "label": "REs the KA is tagged to", "col": "SOURCE_RE_COUNT", "type": "number", "group": "Document"}, {"key": "detail_from", "label": "Details from", "col": "DETAIL_FROM", "type": "text", "group": "Document"}, {"key": "st_band", "label": "Sale-through band (60 days, 40%)", "col": "ST_BAND", "type": "text", "group": "Sale-through"}, {"key": "st_term", "label": "Credit term vs 60 days", "col": "ST_TERM", "type": "text", "group": "Sale-through"}, {"key": "st_pct_60", "label": "Sale-through % of the bill (60 days)", "col": "ST_PCT_60", "type": "number", "group": "Sale-through"}, {"key": "st_days", "label": "Days counted (max 60)", "col": "ST_DAYS", "type": "number", "group": "Sale-through"}, {"key": "st_grn_date", "label": "GRN date", "col": "ST_GRN_DATE", "type": "date", "group": "Sale-through"}]$json$::jsonb) with ordinality n(e, ord)
          where not exists (select 1 from jsonb_array_elements(d.dimensions) x where x->>'key' = n.e->>'key')), '[]'::jsonb),
       measures = d.measures || coalesce((
         select jsonb_agg(n.e order by n.ord) from jsonb_array_elements($json$[{"key": "st_units", "label": "Units received", "col": "ST_UNITS", "agg": "sum", "format": "num", "time_agg": "last"}, {"key": "st_sold_60", "label": "Units sold in 60 days", "col": "ST_SOLD_60", "agg": "sum", "format": "num", "time_agg": "last"}, {"key": "st_pct", "label": "Sale-through % (60 days)", "agg": "ratio", "num": "st_sold_60", "den": "st_units", "format": "pct"}]$json$::jsonb) with ordinality n(e, ord)
          where not exists (select 1 from jsonb_array_elements(d.measures) x where x->>'key' = n.e->>'key')), '[]'::jsonb),
       updated_at = now()
 where d.code = 'fin_creditors' and jsonb_typeof(d.dimensions) = 'array' and jsonb_typeof(d.measures) = 'array';

update bi.report r
   set definition = jsonb_set(
         jsonb_set(r.definition, '{colors}',
                   coalesce(case when jsonb_typeof(r.definition->'colors') = 'object' then r.definition->'colors' end, '{}'::jsonb)
                   || $json${"st_pct": {"good": "up", "at": [0.4]}}$json$::jsonb),
         '{pages}', (
         select jsonb_agg(x.p order by x.k) from (
           select pp.pi::numeric as k,
                  case when jsonb_typeof(pp.p->'visuals') = 'array' and jsonb_array_length(pp.p->'visuals') > 0 then
                    jsonb_set(pp.p, '{visuals}', (
                      select jsonb_agg(
                               case when v->>'id' = 'd1' and v->>'type' = 'table' and jsonb_typeof(v->'dims') = 'array'
                                         and jsonb_typeof(v->'measures') = 'array' then
                                 v || jsonb_build_object(
                                   'dims', (select jsonb_agg(z.e order by z.o) from (
                                              select a.e, a.ord::numeric as o from jsonb_array_elements(v->'dims') with ordinality a(e, ord)
                                              union all
                                              select '"source_re"'::jsonb, coalesce((select b.ord from jsonb_array_elements(v->'dims') with ordinality b(e, ord)
                                                                                      where b.e = '"doc_no"'::jsonb limit 1), 1000) + 0.5
                                               where not (v->'dims' @> '["source_re"]'::jsonb)
                                              union all
                                              select '"st_band"'::jsonb, 2000 where not (v->'dims' @> '["st_band"]'::jsonb)) z),
                                   'measures', v->'measures' || case when v->'measures' @> '["st_pct"]'::jsonb then '[]'::jsonb
                                                                     else '["st_pct"]'::jsonb end)
                               else v end
                               order by vi)
                        from jsonb_array_elements(pp.p->'visuals') with ordinality pv(v, vi)))
                  else pp.p end as p
             from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)
           union all
           select coalesce((select q.qi from jsonb_array_elements(r.definition->'pages') with ordinality q(p, qi)
                             where q.p->>'name' = '02-DETAIL' limit 1), 1000) + 0.5,
                  $json${"name": "SALE THROUGH", "slicers": [{"dim": "date", "mode": "range", "single": true, "preset": "yesterday"}, {"dim": "division"}, {"dim": "sub_division"}, {"dim": "st_band"}, {"dim": "st_term"}, {"dim": "vendor_name"}, {"dim": "doc_type"}], "filters": [{"dim": "st_term", "op": "in", "values": ["CR TERM UNDER 60 DAYS", "CR TERM 60+ DAYS"]}], "visuals": [{"id": "sk1", "type": "kpi", "title": "Payable (trading)", "dims": [], "measures": ["payable"], "x": 0, "y": 0, "w": 2, "h": 2}, {"id": "sk2", "type": "kpi", "title": "Sale-through % (60 days)", "dims": [], "measures": ["st_pct"], "x": 2, "y": 0, "w": 2, "h": 2}, {"id": "sk3", "type": "kpi", "title": "Units received", "dims": [], "measures": ["st_units"], "x": 4, "y": 0, "w": 2, "h": 2}, {"id": "sk4", "type": "kpi", "title": "Units sold in 60 days", "dims": [], "measures": ["st_sold_60"], "x": 6, "y": 0, "w": 2, "h": 2}, {"id": "sk5", "type": "kpi", "title": "Vendors", "dims": [], "measures": ["vendors"], "x": 8, "y": 0, "w": 2, "h": 2}, {"id": "sk6", "type": "kpi", "title": "Open documents", "dims": [], "measures": ["docs"], "x": 10, "y": 0, "w": 2, "h": 2}, {"id": "st0", "type": "table", "title": "Open trading bills by sale-through band: units sold within 60 days of the GRN, line 40% (discounting partners not rated)", "dims": ["st_band", "st_term"], "measures": ["payable", "docs", "vendors", "st_units", "st_sold_60", "st_pct"], "x": 0, "y": 2, "w": 12, "h": 7, "limit": 50, "totalsTop": true, "absSort": "payable", "fullTotals": true}, {"id": "st1", "type": "table", "title": "Vendors: sale-through of their open bills (60 days, 40% line)", "dims": ["vendor", "vendor_name", "division"], "measures": ["payable", "docs", "st_units", "st_sold_60", "st_pct"], "x": 0, "y": 9, "w": 12, "h": 12, "limit": 1000, "totalsTop": true, "absSort": "payable", "fullTotals": true}, {"id": "st2", "type": "table", "title": "Bills (1,000 rows max): pick a vendor or a band. A KA tagged to one RE shows that RE, its PO and GRN", "dims": ["vendor", "vendor_name", "doc_type", "doc_no", "source_re", "po_no", "mat_doc", "st_grn_date", "st_days", "cr_days", "due_date", "st_term", "st_band", "st_pct_60"], "measures": ["payable", "st_units", "st_sold_60", "st_pct"], "x": 0, "y": 21, "w": 12, "h": 14, "limit": 1000, "totalsTop": true, "absSort": "payable", "fullTotals": true}]}$json$::jsonb
            where not exists (select 1 from jsonb_array_elements(r.definition->'pages') q where q->>'name' = 'SALE THROUGH')
         ) x))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
