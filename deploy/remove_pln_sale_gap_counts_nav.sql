set client_encoding = 'UTF8';
-- 10-Dec-2026 (user: "remove these 4" - BGT vs LYSP GAP COUNT - SEG / DIV / SUB DIV / MAJ CAT in Planning > GAP REPORTS): their menu
-- links come out of every folder. The report definitions (rpt.report pln-sale-gap-cnt-*), the Pulse code and the Snowflake count
-- views stay, so add_pln_sale_gap_counts.sql puts them back. Idempotent.
delete from nav.item i using rpt.report r
 where i.report_id = r.id and r.code in ('pln-sale-gap-cnt-seg', 'pln-sale-gap-cnt-div', 'pln-sale-gap-cnt-subdiv', 'pln-sale-gap-cnt-majcat');
