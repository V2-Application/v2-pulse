-- VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (V2Pulse Reports > B&M CURRENT > T&A > VENDOR MANAGEMENT, the MIS Excel
-- grid /mis/vnd-mj-cap, pulse/modules/mis_vnd_mj_cap_explorer.py). Format: the team's Excel "VENDOR WISE MAJ CAT WISE REPORT.xlsx" -
-- one row per vendor x MAJ CAT, 12 months (this month + 11, the DFS bands CM .. CM+11), per month: V2 CAP, V2 PLAN, V2PO, V2 PO GRC,
-- OTB FOR VEND, CAP VS PLAN %, PL VS PO RAISE %, V2 CAP VS PO RAISE % (the GRC / OTB / % columns are worked out in the explorer).
--
-- Sources (30-Dec-2026, the user's rules; v2 - the first build used SAP capacity and a split PR budget):
--   ROWS        SRM vendor KYC lines (vendor x MAJ CAT the vendor is assigned), BRONZE.SRM_VENDOR_KYC_LINE, pushed from SRM
--               vendor_kyc_line by the push-srm-reports-to-snowflake lane vkyc_line (07:30 / 10:30 / 13:30 / 16:30 IST).
--   VENDOR      code and name from SRM (BRONZE.SRM_VENDOR_KYC); the code is shown without leading zeros.
--   DIV/SUB DIV ZMC_MASTER by the MAJ CAT name; the DFS row's PM_DIV / PM_SUB_DIV where ZMC has no such MAJ CAT.
--   V2 CAP      the KYC line's monthly V2 qty (PLAN_QTY, Jan..Dec 2027 - "Monthly qty and machines (Jan-Dec 2027)"); months
--               outside 2027 have no capacity.
--   V2 PLAN     DFS vendor-wise plan SILVER.VW_VAR_PO_PR_PO_MJ_VND "<band>-INT-PR-Q" (INT PR only, as chosen).
--   V2PO        same view, "<band>-TOTAL-PO-RAISED-QTY" (PO qty raised for the vendor in that month).
--   V2 PO GRC   = V2PO - V2 PLAN; OTB FOR VEND = V2 PLAN - V2PO (as the user wrote them).
-- Run as DATA_PLATFORM_ADMIN. Task: 09:15 and 15:15 IST.

create or replace procedure V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH()
returns varchar
language sql
execute as owner
as
$$
declare n number;
begin
  create or replace temporary table T_VND_MJ_CAP as
  with td as (select date_trunc('month', convert_timezone('Asia/Kolkata', current_timestamp())::date) M0),
  mon as (select seq4() I, dateadd(month, seq4(), td.M0) M from td, table(generator(rowcount => 12))),
  kl as (
    select ltrim(l.VENDOR_CODE, '0') VND_CD, upper(trim(l.MAJOR_CATEGORY)) MAJ_CAT, l.SORT, l.PLAN_QTY,
           coalesce(nullif(trim(k.VENDOR_NAME), ''), ltrim(l.VENDOR_CODE, '0')) VND_NM, k.STATUS KYC_STATUS
    from V2RETAIL.BRONZE.SRM_VENDOR_KYC_LINE l
    left join V2RETAIL.BRONZE.SRM_VENDOR_KYC k on k.KYC_ID = l.KYC_ID
    where nullif(trim(l.MAJOR_CATEGORY), '') is not null
    qualify row_number() over (partition by ltrim(l.VENDOR_CODE, '0'), upper(trim(l.MAJOR_CATEGORY)) order by l.UPDATED_AT desc nulls last) = 1
  ),
  d as (
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 0 I, "CM-INT-PR-Q" PLAN_Q, "CM-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 1 I, "CM+1-INT-PR-Q" PLAN_Q, "CM+1-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 2 I, "CM+2-INT-PR-Q" PLAN_Q, "CM+2-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 3 I, "CM+3-INT-PR-Q" PLAN_Q, "CM+3-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 4 I, "CM+4-INT-PR-Q" PLAN_Q, "CM+4-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 5 I, "CM+5-INT-PR-Q" PLAN_Q, "CM+5-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 6 I, "CM+6-INT-PR-Q" PLAN_Q, "CM+6-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 7 I, "CM+7-INT-PR-Q" PLAN_Q, "CM+7-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 8 I, "CM+8-INT-PR-Q" PLAN_Q, "CM+8-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 9 I, "CM+9-INT-PR-Q" PLAN_Q, "CM+9-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 10 I, "CM+10-INT-PR-Q" PLAN_Q, "CM+10-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
    union all
    select ltrim(PM_MERGE_VENDOR_CODE, '0') VND_CD, upper(trim(MAJ_CAT)) MAJ_CAT, 11 I, "CM+11-INT-PR-Q" PLAN_Q, "CM+11-TOTAL-PO-RAISED-QTY" PO_Q, PM_DIV, PM_SUB_DIV from V2RETAIL.SILVER.VW_VAR_PO_PR_PO_MJ_VND
  ),
  dfs as (select VND_CD, MAJ_CAT, I, sum(PLAN_Q) PLAN_Q, sum(PO_Q) PO_Q from d group by 1, 2, 3),
  dfs_dv as (select VND_CD, MAJ_CAT, max(PM_DIV) PM_DIV, max(PM_SUB_DIV) PM_SUB_DIV from d group by 1, 2),
  z as (select upper(trim(MAJ_CAT)) MAJ_CAT, mode(DIVISION) DIVISION, mode(SUB_DIVISION) SUB_DIV
        from V2RETAIL.BRONZE.ZMC_MASTER where nullif(trim(MAJ_CAT), '') is not null group by 1),
  cell as (
    select kl.VND_CD, kl.MAJ_CAT, mon.I,
           iff(year(mon.M) = 2027, try_to_number(parse_json(kl.PLAN_QTY)[month(mon.M) - 1]::varchar), null) CAP_Q,
           f.PLAN_Q, f.PO_Q
    from kl cross join mon
    left join dfs f on f.VND_CD = kl.VND_CD and f.MAJ_CAT = kl.MAJ_CAT and f.I = mon.I
  ),
  wide as (
    select VND_CD, MAJ_CAT,
      sum(iff(I = 0, CAP_Q, null)) M00_CAP, sum(iff(I = 0, PLAN_Q, null)) M00_PLAN, sum(iff(I = 0, PO_Q, null)) M00_PO,
      sum(iff(I = 1, CAP_Q, null)) M01_CAP, sum(iff(I = 1, PLAN_Q, null)) M01_PLAN, sum(iff(I = 1, PO_Q, null)) M01_PO,
      sum(iff(I = 2, CAP_Q, null)) M02_CAP, sum(iff(I = 2, PLAN_Q, null)) M02_PLAN, sum(iff(I = 2, PO_Q, null)) M02_PO,
      sum(iff(I = 3, CAP_Q, null)) M03_CAP, sum(iff(I = 3, PLAN_Q, null)) M03_PLAN, sum(iff(I = 3, PO_Q, null)) M03_PO,
      sum(iff(I = 4, CAP_Q, null)) M04_CAP, sum(iff(I = 4, PLAN_Q, null)) M04_PLAN, sum(iff(I = 4, PO_Q, null)) M04_PO,
      sum(iff(I = 5, CAP_Q, null)) M05_CAP, sum(iff(I = 5, PLAN_Q, null)) M05_PLAN, sum(iff(I = 5, PO_Q, null)) M05_PO,
      sum(iff(I = 6, CAP_Q, null)) M06_CAP, sum(iff(I = 6, PLAN_Q, null)) M06_PLAN, sum(iff(I = 6, PO_Q, null)) M06_PO,
      sum(iff(I = 7, CAP_Q, null)) M07_CAP, sum(iff(I = 7, PLAN_Q, null)) M07_PLAN, sum(iff(I = 7, PO_Q, null)) M07_PO,
      sum(iff(I = 8, CAP_Q, null)) M08_CAP, sum(iff(I = 8, PLAN_Q, null)) M08_PLAN, sum(iff(I = 8, PO_Q, null)) M08_PO,
      sum(iff(I = 9, CAP_Q, null)) M09_CAP, sum(iff(I = 9, PLAN_Q, null)) M09_PLAN, sum(iff(I = 9, PO_Q, null)) M09_PO,
      sum(iff(I = 10, CAP_Q, null)) M10_CAP, sum(iff(I = 10, PLAN_Q, null)) M10_PLAN, sum(iff(I = 10, PO_Q, null)) M10_PO,
      sum(iff(I = 11, CAP_Q, null)) M11_CAP, sum(iff(I = 11, PLAN_Q, null)) M11_PLAN, sum(iff(I = 11, PO_Q, null)) M11_PO
    from cell group by 1, 2
  )
  select kl.VND_CD, kl.VND_NM,
         coalesce(z.DIVISION, dv.PM_DIV, '(NO MC)') DIVISION, coalesce(z.SUB_DIV, dv.PM_SUB_DIV, '(NO MC)') SUB_DIV, kl.MAJ_CAT,
         kl.VND_CD || '|' || kl.MAJ_CAT LINE_KEY, kl.KYC_STATUS,
         row_number() over (order by try_to_number(kl.VND_CD), kl.VND_CD, kl.SORT, kl.MAJ_CAT) S_NO,
         iff(dv.VND_CD is null, 'N', 'Y') IN_DFS,
         (select M0 from td) M0,
         w.* exclude (VND_CD, MAJ_CAT),
         convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz LAST_REFRESHED
  from kl
  join wide w on w.VND_CD = kl.VND_CD and w.MAJ_CAT = kl.MAJ_CAT
  left join z on z.MAJ_CAT = kl.MAJ_CAT
  left join dfs_dv dv on dv.VND_CD = kl.VND_CD and dv.MAJ_CAT = kl.MAJ_CAT;

  select count(*) into :n from T_VND_MJ_CAP;
  if (n < 100) then return 'SKIPPED: only ' || n || ' rows'; end if;
  create or replace table V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO copy grants as select * from T_VND_MJ_CAP;
  return 'OK rows ' || n;
end;
$$;

call V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH();

create or replace view V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO
  comment = 'V2Pulse: VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE (Reports > B&M CURRENT > T&A > VENDOR MANAGEMENT, /mis/vnd-mj-cap): SRM KYC lines x DFS vendor plan / PO. snowflake/vendor-mgmt/vnd_mj_cap_plan_po.sql'
as select * from V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO;

grant select on table V2RETAIL.PULSE.VND_MJ_CAP_PLAN_PO to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_VND_MJ_CAP_PLAN_PO to role PULSE_SVC_ROLE;

create or replace task V2RETAIL.PULSE.T_VND_MJ_CAP_PLAN_PO_REFRESH
  schedule = 'USING CRON 15 9,15 * * * Asia/Kolkata'
  comment = 'VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE - Pulse T&A > VENDOR MANAGEMENT (/mis/vnd-mj-cap), 09:15 and 15:15 IST'
as call V2RETAIL.PULSE.SP_VND_MJ_CAP_PLAN_PO_REFRESH();
alter task V2RETAIL.PULSE.T_VND_MJ_CAP_PLAN_PO_REFRESH resume;
