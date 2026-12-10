set client_encoding = 'UTF8';
-- 10-Dec-2026 (user: "remove auto sale ajay live from here" - Planning > GAP REPORTS): takes the AUTO SALE LIVE (AJAY) link out of the
-- top-level GAP REPORTS folder (dept:MERCH) only. The report itself and its entry under AUTO SALE PLAN stay. Idempotent.
delete from nav.item i
 using nav.folder f, rpt.report r
 where i.folder_id = f.id and i.report_id = r.id and r.code = 'pln-auto-ajay'
   and f.tree = 'dept:MERCH' and f.parent_id is null and upper(trim(f.name)) = 'GAP REPORTS';
