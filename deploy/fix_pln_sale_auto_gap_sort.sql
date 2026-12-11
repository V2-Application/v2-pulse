-- 10-Dec-2026: in GAP REPORTS > BGT VS AUTO SALE GAP the folder's 1_LINER first (10), its core report second (20), as in BGT VS LYSP SALE GAP.
update nav.item set sort_order = 20
 where report_id = (select id from rpt.report where code = 'pln-sale-auto-gap')
   and folder_id = (select id from nav.folder where name = 'BGT VS AUTO SALE GAP' and not is_archived);
