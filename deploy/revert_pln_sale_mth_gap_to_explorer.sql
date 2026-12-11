set client_encoding = 'UTF8';

-- 10-Dec-2026 (user: "the original bgt vs sale gap should look like it used to ... revert that change ... its ui change ...
-- others could be like masters but not this"): GAP REPORTS > BGT VS LYSP SALE GAP > BGT vs LYSP SALE GAP (rpt.report
-- pln-sale-mth-gap) opens the MIS explorer again, as add_pln_sale_mth_gap.sql filed it, instead of the Masters page
-- /masters/view/pln-sale-gap-all that add_pln_sale_gap_masters.sql pointed it at. The 4 condition GAP REPORTs stay masters.
-- Same URL as add_pln_sale_mth_gap.sql builds (from the template pln-gap-lysp). Idempotent.

do $$
declare
  t  rpt.report%rowtype;
  u  text;
begin
  select x.* into t from rpt.report x where x.code = 'pln-gap-lysp';
  if not found then raise exception 'Template pln-gap-lysp not found in rpt.report'; end if;
  u := regexp_replace(regexp_replace(t.url, 'rpt=[^&#]*', 'rpt=pln-sale-mth-gap'), '[&]div=[^&#]*', '');
  update rpt.report set url = u, updated_at = now() where code = 'pln-sale-mth-gap';
  if not found then raise exception 'Report pln-sale-mth-gap not found'; end if;
end $$;

select code, name, url from rpt.report where code like 'pln-sale-mth-gap%' order by code;
