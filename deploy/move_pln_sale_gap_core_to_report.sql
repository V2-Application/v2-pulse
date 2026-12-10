set client_encoding = 'UTF8';
-- 10-Dec-2026 (user, on GAP REPORTS > BGT VS LYSP SALE GAP: "bring these to report section"): the folder's own BGT VS LYSP SALE GAP
-- 1_LINER and BGT vs LYSP SALE GAP (the whole report, no condition) show under REPORT (One liner / Detailed) instead of GAP.
-- The 4 condition sub-folders stay under GAP. Idempotent.
update rpt.report set matrix = 'report_one' where code = 'pln-sale-mth-gap-1l';
update rpt.report set matrix = 'report_detail' where code = 'pln-sale-mth-gap';
select code, name, matrix from rpt.report where code in ('pln-sale-mth-gap-1l', 'pln-sale-mth-gap') order by 1;
