set client_encoding = 'UTF8';
-- Reports > Retail Support fixes (14-Dec-2026, V64150):
--  1. The four Retail HR gap masters in 01-PAN INDIA SUPPORT > GAP REPORT were still 'draft' (admins only), although their
--     folder items exist and their deploy scripts (add_hr_seat_bgt_gap / add_hr_naps_gap / add_hr_att_gaps) set them live.
--     Switched to live so every user who sees the folder can open them.
--  2. 03-RETAIL HR > Dashboard (hr-retail-store-tree) linked to the absolute https://v2pulse.v2retail.com/mis/hr-retail,
--     which sends local / dev users to production. Made relative like every other report.
-- Idempotent (safe to re-run).
begin;

update mst.master set status = 'live', updated_at = now()
 where code in ('hr-seat-bgt-vs-act', 'hr-naps-bgt-vs-act', 'hr-geo-attendance', 'hr-punch-location-gap')
   and status <> 'live';

update rpt.report set url = '/mis/hr-retail'
 where code = 'hr-retail-store-tree' and url is distinct from '/mis/hr-retail';

commit;

select 'master' as kind, code, status as value from mst.master
 where code in ('hr-seat-bgt-vs-act', 'hr-naps-bgt-vs-act', 'hr-geo-attendance', 'hr-punch-location-gap')
union all
select 'report', code, url from rpt.report where code = 'hr-retail-store-tree'
order by 1, 2;
