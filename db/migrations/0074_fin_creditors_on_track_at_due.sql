-- CREDITORS REPORT (dataset fin_creditors, Finance, Aakash), 29-Dec-2026: "add the on track at due date band".
-- Snowflake side (applied 29-Dec, snowflake/fin-creditors/03 + 01): GOLD.CREDITORS_BILL_ST_DAY keeps the FinanceHUB
-- 60-day percent of every GRN for each day of its window; the view reads the day before the bill due date and compares
-- it with the FinanceHUB target for that age (none under day 30, 15 pct at day 30 rising to 29, 30 pct at day 45 rising
-- to 39.33, 40 pct from day 60). ST_DUE_BAND: ON TRACK AT DUE DATE / BEHIND AT DUE DATE, before the due date ON TRACK /
-- BEHIND SO FAR (NOT DUE YET) or NOT DUE YET (UNDER 30 DAYS), TOO EARLY AT DUE (DUE BEFORE DAY 30), NO DUE DATE.
-- This migration: 4 fields on the dataset; on page SALE THROUGH a slicer for the band, a table st3 (credit term x band)
-- under st0 (st1 / st2 move down 7 rows), and the 4 fields at the end of the bill list st2.
-- Safe to re-run: fields, slicer, table and columns are added only when missing; rows move only when st3 is added.

update bi.dataset d
   set dimensions = d.dimensions || coalesce((
         select jsonb_agg(n.e order by n.ord) from jsonb_array_elements($json$[{"key": "st_due_band", "label": "On track at due date", "col": "ST_DUE_BAND", "type": "text", "group": "Sale-through"}, {"key": "st_due_pct", "label": "Sale-through % at due date (so far if not due)", "col": "ST_DUE_PCT", "type": "number", "group": "Sale-through"}, {"key": "st_due_target", "label": "Target % at that age (FinanceHUB line)", "col": "ST_DUE_TARGET", "type": "number", "group": "Sale-through"}, {"key": "st_due_age", "label": "Bill age at due date (today if not due)", "col": "ST_DUE_AGE", "type": "number", "group": "Sale-through"}]$json$::jsonb) with ordinality n(e, ord)
          where not exists (select 1 from jsonb_array_elements(d.dimensions) x where x->>'key' = n.e->>'key')), '[]'::jsonb),
       updated_at = now()
 where d.code = 'fin_creditors' and jsonb_typeof(d.dimensions) = 'array';

update bi.report r
   set definition = jsonb_set(r.definition, '{pages}', (
         select jsonb_agg(
                  case when pp.p->>'name' = 'SALE THROUGH' and jsonb_typeof(pp.p->'visuals') = 'array'
                            and jsonb_array_length(pp.p->'visuals') > 0 then
                    pp.p || jsonb_build_object(
                      'slicers',
                        case when jsonb_typeof(pp.p->'slicers') = 'array'
                                  and not exists (select 1 from jsonb_array_elements(pp.p->'slicers') s where s->>'dim' = 'st_due_band') then
                          (select jsonb_agg(z.e order by z.o) from (
                             select s.e, s.o::numeric as o from jsonb_array_elements(pp.p->'slicers') with ordinality s(e, o)
                             union all
                             select '{"dim": "st_due_band"}'::jsonb,
                                    coalesce((select s2.o from jsonb_array_elements(pp.p->'slicers') with ordinality s2(e, o)
                                               where s2.e->>'dim' = 'st_term' limit 1), 1000) + 0.5) z)
                        else pp.p->'slicers' end,
                      'visuals', (
                        select jsonb_agg(z.v order by z.o) from (
                          select case
                                   when v->>'id' = 'st2' and jsonb_typeof(v->'dims') = 'array' then
                                     v || jsonb_build_object('dims', v->'dims' || coalesce((
                                            select jsonb_agg(n.e order by n.o) from jsonb_array_elements($json$["st_due_age", "st_due_pct", "st_due_target", "st_due_band"]$json$::jsonb) with ordinality n(e, o)
                                             where not (v->'dims' @> jsonb_build_array(n.e))), '[]'::jsonb))
                                       || case when h.has_st3 or jsonb_typeof(v->'y') <> 'number' then '{}'::jsonb
                                               else jsonb_build_object('y', (v->>'y')::numeric + 7) end
                                   when v->>'id' = 'st1' and not h.has_st3 and jsonb_typeof(v->'y') = 'number' then
                                     v || jsonb_build_object('y', (v->>'y')::numeric + 7)
                                   else v end as v,
                                 vi::numeric as o
                            from jsonb_array_elements(pp.p->'visuals') with ordinality pv(v, vi)
                          union all
                          select $json${"id": "st3", "type": "table", "title": "On track at due date: sale-through on the due date against the FinanceHUB target (none under day 30, 15% at day 30, 30% at day 45, 40% from day 60); not due yet = so far", "dims": ["st_term", "st_due_band"], "measures": ["payable", "docs", "vendors"], "x": 0, "y": 9, "w": 12, "h": 7, "limit": 50, "totalsTop": true, "absSort": "payable", "fullTotals": true}$json$::jsonb,
                                 coalesce((select q.qi from jsonb_array_elements(pp.p->'visuals') with ordinality q(v, qi)
                                            where q.v->>'id' = 'st0' limit 1), 1000) + 0.5
                           where not h.has_st3) z))
                  else pp.p end
                  order by pp.pi)
           from jsonb_array_elements(r.definition->'pages') with ordinality pp(p, pi)
           cross join lateral (select exists (select 1 from jsonb_array_elements(
                                       case when jsonb_typeof(pp.p->'visuals') = 'array' then pp.p->'visuals' else '[]'::jsonb end) x
                                       where x->>'id' = 'st3') as has_st3) h))
 where r.visibility = 'library' and r.name = 'CREDITORS REPORT' and r.dataset_code = 'fin_creditors'
   and jsonb_typeof(r.definition->'pages') = 'array' and jsonb_array_length(r.definition->'pages') > 0;
