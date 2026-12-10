-- 10-Dec-2026: in GAP REPORTS > BGT VS ACTUAL SALE GAP the folder's 1_LINER first (10), its core report second (20), as in its siblings.
update nav.item set sort_order = 20
 where report_id = (select id from rpt.report where code = 'pln-sale-act-gap')
   and folder_id = (select id from nav.folder where name = 'BGT VS ACTUAL SALE GAP' and not is_archived);
