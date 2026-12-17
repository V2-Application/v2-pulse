-- B&M DASHBOARD (report 6297b3ba): REV PR + OTB (M0-M5) from the APPROVED (vetted) purchase plan AKS_GOLD.VW_MTF_PP_PLAN_LIVE
-- (BGT_PURCHASE_INITIAL, MONTH_DATE, RDC_CD = 'CO') instead of the working plan AKS_GOLD.MTF_PP_PLAN (script 34).
-- Why (18-Dec-2026 mail, Shubham's direction): PO Wise reads the approved plan; the working plan is not vetted
-- (LADIES Dec-26: working 1,130.7K vs approved 818.0K = PO Wise budget; KIDS 1,084.6K vs 735.5K).
-- "B-" major categories (bigger sizes, own MAJ_CAT) stay mapped through the ZMC_MASTER fallback (cte pmj, unchanged).
-- The approved plan has no "B-" rows yet (working plan 420.7K in Dec-26: LADIES 303.3K, MENS 117.4K), so they show 0 REV PR /
-- OTB until Planning adds them to the approved plan.
-- Full CREATE OR REPLACE = live DDL of 18-Dec-2026 (= script 34) with only cte pplan changed. Then the CALL rebuilds today's rows.
-- Rollback: run 34_sp_bm_dashboard_revpr_live_plan.sql (working plan) + its CALL. Run as the procedure owner role.

CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_BUILD_BM_DASHBOARD_SUBDIV()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS OWNER
AS '

declare n integer default 0;
begin
  create or replace table V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV__STG as
    with rd as (select convert_timezone(''Asia/Kolkata'', current_timestamp())::date as report_date, dateadd(day, -1, convert_timezone(''Asia/Kolkata'', current_timestamp())::date) as data_date),
    prpo as (
      select sub_div,
        sum(m0_rev_pr) m0_rev_pr, sum(m0_ttl_del_pend) m0_del_pend, sum(m0_pos_po_to_be_raised) m0_otb,
        sum(m1_rev_pr) m1_rev_pr, sum(m1_ttl_po) m1_del_pend, sum(m1_pos_po_to_be_raised) m1_otb,
        sum(m2_rev_pr) m2_rev_pr, sum(m2_ttl_po) m2_del_pend, sum(m2_pos_po_to_be_raised) m2_otb,
        sum(m3_rev_pr) m3_rev_pr, sum(m3_ttl_po) m3_del_pend, sum(m3_pos_po_to_be_raised) m3_otb,
        sum(m4_rev_pr) m4_rev_pr, sum(m4_ttl_po) m4_del_pend, sum(m4_pos_po_to_be_raised) m4_otb,
        sum(m5_rev_pr) m5_rev_pr, sum(m5_ttl_po) m5_del_pend, sum(m5_pos_po_to_be_raised) m5_otb,
        max(m0_label) m0_label, max(m1_label) m1_label, max(m2_label) m2_label, max(m3_label) m3_label, max(m4_label) m4_label, max(m5_label) m5_label
      from V2RETAIL.GOLD.PROTB_PR_VS_PO group by 1),
    grc as (
      select sub_div, sum(m0_int_pr) grc_ini_pr, sum(m0_rev_pr) grc_rev_pr, sum(mtd_grc) mtd_grc, sum(mj_min_grc_pr) min_grc_mj
      from V2RETAIL.GOLD.PRGRC_PR_VS_PO group by 1),
    mbq as (
      select sub_div, sum(nullif(m0_rev_pr_15d_mbq, 0)) rev_pr_15d_mbq
      from V2RETAIL.GOLD.PRPEN_PR_VS_PO group by 1),
    pop as (
      select p.sub_div,
        sum(pend_qty) / 1e3 po_ttl_qty, sum(pend_val) / 1e5 po_ttl_val,
        sum(iff(doc_dt = rd.data_date, pend_qty, 0)) / 1e3 po_td_qty, sum(iff(doc_dt = rd.data_date, pend_val, 0)) / 1e5 po_td_val,
        sum(iff(date_trunc(month, ex_fac_dt) = date_trunc(month, rd.data_date), pend_qty, 0)) / 1e3 po_mth_qty,
        sum(iff(date_trunc(month, ex_fac_dt) = date_trunc(month, rd.data_date), pend_val, 0)) / 1e5 po_mth_val
      from V2RETAIL.GOLD.PO_PND_REPORT p cross join rd group by 1),
    sale as (
      select sub_div, sum(bgt_current_month) / 1e5 sale_bgt, sum(sale_mtd) / 1e5 sale_mtd, max(anchor_dt) sale_as_of
      from V2RETAIL.GOLD.ST_MJ_SALE where anchor_dt = (select max(anchor_dt) from V2RETAIL.GOLD.ST_MJ_SALE) group by 1),
    fin as (
      select sub_div, sum(iff(c_amount > 0, c_amount, 0)) / 1e5 debtors, sum(c_amount) / 1e5 creditors
      from V2RETAIL.GOLD.CREDITOR_REPORT_SNAP where nullif(trim(sub_div), '''') is not null group by 1),
    -- 17-Dec-2026 (Pinku, after Shubham''s OTB check "PO Wise vs V2Pulse"): REV PR and OTB (M0-M5) now come from the LIVE
    -- purchase plan (18-Dec-2026: the approved VW_MTF_PP_PLAN_LIVE, see pplan; same plan as the PO Wise OTB page) instead of
    -- GOLD.PROTB_PR_VS_PO, whose PR is the released budget file BRONZE.BUDGET_CO_BGT_AK_CO_MJ_ALL_BGT (last loaded 02/03-Dec).
    -- OTB per MAJ_CAT = plan - used, a negative month carried into the next (same rollover as the RDC PR-VS-PO Excel and
    -- GOLD.PRPO_OTB); used = MTD GRC + DEL PEND in M0, TTL PO in M1-M5 (from GOLD.PROTB_PR_VS_PO, so PO / GRC are unchanged).
    -- Only the positive part is summed per sub-division. WIP (PO Wise approvals / drafts) is not deducted.
    plab as (select to_date(max(M0_LABEL), ''MON-YY'') m0 from V2RETAIL.GOLD.PROTB_PR_VS_PO),
    pmj as (
      select mj, sub_div from (
        select upper(trim(MAJ_CAT)) mj, SUB_DIV sub_div, 1 pri from V2RETAIL.GOLD.PROTB_PR_VS_PO where nullif(trim(SUB_DIV), '''') is not null
        union all select upper(trim(MAJ_CAT)), SUB_DIVISION, 2 from V2RETAIL.BRONZE.ZMC_MASTER where nullif(trim(SUB_DIVISION), '''') is not null)
      qualify row_number() over (partition by mj order by pri, sub_div) = 1),
    -- 18-Dec-2026 (Shubham): APPROVED plan VW_MTF_PP_PLAN_LIVE (CO level, ''000 pcs) in place of the working MTF_PP_PLAN.
    pplan as (
      select upper(trim(p.MAJ_CAT)) mj, datediff(month, l.m0, p.MONTH_DATE) i, sum(p.BGT_PURCHASE_INITIAL) q
      from V2RETAIL.AKS_GOLD.VW_MTF_PP_PLAN_LIVE p cross join plab l
      where p.RDC_CD = ''CO'' and p.MONTH_DATE between l.m0 and dateadd(month, 5, l.m0)
      group by 1, 2),
    pused as (
      select upper(trim(MAJ_CAT)) mj, iff(c in (''A0'', ''B0''), 0, to_number(substr(c, 2, 1))) i, sum(q) q
      from (select MAJ_CAT, M0_MTD_GRC::float a0, M0_TTL_DEL_PEND::float b0, M1_TTL_PO::float a1, M2_TTL_PO::float a2,
                   M3_TTL_PO::float a3, M4_TTL_PO::float a4, M5_TTL_PO::float a5 from V2RETAIL.GOLD.PROTB_PR_VS_PO)
      unpivot (q for c in (a0, b0, a1, a2, a3, a4, a5))
      group by 1, 2),
    pgrid as (
      select coalesce(p.mj, u.mj) mj, coalesce(p.i, u.i) i, coalesce(p.q, 0) plan_q, coalesce(u.q, 0) used_q
      from pplan p full join pused u on u.mj = p.mj and u.i = p.i),
    proll as (
      select g.*, sum(plan_q - used_q) over (partition by mj order by i rows unbounded preceding) s from pgrid g),
    proll2 as (
      select r.*, greatest(0, coalesce(max(s) over (partition by mj order by i rows between unbounded preceding and 1 preceding), 0)) prev_max
      from proll r),
    pl as (
      select m.sub_div,
        sum(iff(r.i = 0, r.plan_q, 0)) m0_rev_pr, sum(iff(r.i = 0, greatest(r.s - r.prev_max, 0), 0)) m0_otb,
        sum(iff(r.i = 1, r.plan_q, 0)) m1_rev_pr, sum(iff(r.i = 1, greatest(r.s - r.prev_max, 0), 0)) m1_otb,
        sum(iff(r.i = 2, r.plan_q, 0)) m2_rev_pr, sum(iff(r.i = 2, greatest(r.s - r.prev_max, 0), 0)) m2_otb,
        sum(iff(r.i = 3, r.plan_q, 0)) m3_rev_pr, sum(iff(r.i = 3, greatest(r.s - r.prev_max, 0), 0)) m3_otb,
        sum(iff(r.i = 4, r.plan_q, 0)) m4_rev_pr, sum(iff(r.i = 4, greatest(r.s - r.prev_max, 0), 0)) m4_otb,
        sum(iff(r.i = 5, r.plan_q, 0)) m5_rev_pr, sum(iff(r.i = 5, greatest(r.s - r.prev_max, 0), 0)) m5_otb
      from proll2 r join pmj m on m.mj = r.mj
      group by 1),
    keys as (
      select sub_div, max(seg) seg, max(div) division from (
        select seg, div, sub_div from V2RETAIL.GOLD.PROTB_PR_VS_PO where seg <> ''NA''
        union all select seg, div, sub_div from V2RETAIL.GOLD.PO_PND_REPORT
        union all select seg, div, sub_div from V2RETAIL.GOLD.ST_MJ_SALE where anchor_dt = (select max(anchor_dt) from V2RETAIL.GOLD.ST_MJ_SALE)) where nullif(trim(sub_div), '''') is not null group by 1)
    select rd.report_date, rd.data_date, k.seg, k.division, k.sub_div,
      r.m0_label, pl.m0_rev_pr, r.m0_del_pend, pl.m0_otb, r.m1_label, pl.m1_rev_pr, r.m1_del_pend, pl.m1_otb,
      r.m2_label, pl.m2_rev_pr, r.m2_del_pend, pl.m2_otb, r.m3_label, pl.m3_rev_pr, r.m3_del_pend, pl.m3_otb,
      r.m4_label, pl.m4_rev_pr, r.m4_del_pend, pl.m4_otb, r.m5_label, pl.m5_rev_pr, r.m5_del_pend, pl.m5_otb,
      o.po_ttl_qty, o.po_ttl_val, o.po_td_qty, o.po_td_val, o.po_mth_qty, o.po_mth_val,
      g.grc_ini_pr, g.grc_rev_pr, coalesce(m.rev_pr_15d_mbq, g.grc_rev_pr) rev_pr_15d_mbq, g.mtd_grc, g.min_grc_mj,
      s.sale_bgt, s.sale_mtd, s.sale_as_of, f.debtors, f.creditors,
      to_varchar(convert_timezone(''Asia/Kolkata'', current_timestamp()), ''DD-Mon-YYYY HH24:MI'') || '' IST'' last_refreshed
    from keys k cross join rd
    left join prpo r on r.sub_div = k.sub_div
    left join pl on pl.sub_div = k.sub_div
    left join grc g on g.sub_div = k.sub_div
    left join mbq m on m.sub_div = k.sub_div
    left join pop o on o.sub_div = k.sub_div
    left join sale s on s.sub_div = k.sub_div
    left join fin f on f.sub_div = k.sub_div
    order by k.seg, k.division, k.sub_div;
  -- 27-Nov-2026 (Pinku, option 1): finance entries with no SUB_DIV (all debit/SA postings, KR / KA / SA ... lines) were
  -- dropped, so DEBTORS was 0 and CREDITORS short. One extra row per report date carries them, so the TOTAL row and the
  -- Creditors tile show the full company figures; every sub-division row stays as it was.
  insert into V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV__STG (report_date, data_date, seg, division, sub_div, debtors, creditors, last_refreshed)
    select convert_timezone(''Asia/Kolkata'', current_timestamp())::date,
           dateadd(day, -1, convert_timezone(''Asia/Kolkata'', current_timestamp())::date),
           ''FIN'', ''UNMAPPED'', ''UNMAPPED'',
           sum(iff(c_amount > 0, c_amount, 0)) / 1e5, sum(c_amount) / 1e5,
           to_varchar(convert_timezone(''Asia/Kolkata'', current_timestamp()), ''DD-Mon-YYYY HH24:MI'') || '' IST''
    from V2RETAIL.GOLD.CREDITOR_REPORT_SNAP
    where nullif(trim(sub_div), '''') is null
    having count(*) > 0;
  select count(*) into :n from V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV__STG;
  if (n = 0) then
    return ''SKIPPED: staging has 0 rows, history kept as is'';
  end if;
  begin transaction;
    delete from V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV where report_date in (select distinct report_date from V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV__STG);
    insert into V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV select * from V2RETAIL.PULSE.BM_DASHBOARD_SUBDIV__STG;
  commit;
  return ''OK: '' || n || '' rows'';
end;

';

call V2RETAIL.PULSE.SP_BUILD_BM_DASHBOARD_SUBDIV();
