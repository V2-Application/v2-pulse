set client_encoding = 'UTF8';
-- 10-Dec-2026 (user, showing the explorer report: "make it look like this again"): the 4 GAP REPORT menu entries open BGT vs LYSP
-- SALE GAP in the MIS explorer again, locked to their condition (&gap=), as before add_pln_sale_gap_masters.sql. The Masters-page
-- versions (mst.master pln-sale-gap-*) go to draft: off the Masters library, kept (and their Snowflake views) in case. Idempotent.
update rpt.report set url = '/mis/pln-explorer?rpt=pln-sale-mth-gap&gap=' || substr(code, length('pln-sale-mth-gap-') + 1)
 where code in ('pln-sale-mth-gap-v-gt130', 'pln-sale-mth-gap-v-lt70', 'pln-sale-mth-gap-q-gt130', 'pln-sale-mth-gap-q-lt70');
update rpt.report set url = '/mis/pln-explorer?rpt=pln-sale-mth-gap' where code = 'pln-sale-mth-gap';
update mst.master set status = 'draft', updated_at = now() where code like 'pln-sale-gap-%' and status <> 'draft';
