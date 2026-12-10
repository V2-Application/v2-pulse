set client_encoding = 'UTF8';
-- 10-Dec-2026 (user: "are they same?" -> "yes" to removing the duplicate): BGT vs LYSP SALE GAP was linked twice - directly in
-- Planning > GAP REPORTS and as the Detailed report of its own folder GAP REPORTS > BGT VS LYSP SALE GAP. The top-level link goes
-- (MDM's PO RAISING GAP keeps its main report only inside its folder); the folder's entry stays. Idempotent.
delete from nav.item i using rpt.report r
 where i.report_id = r.id and r.code = 'pln-sale-mth-gap' and i.folder_id = 'e7094994-7430-4261-9a57-95ce2b695726';
