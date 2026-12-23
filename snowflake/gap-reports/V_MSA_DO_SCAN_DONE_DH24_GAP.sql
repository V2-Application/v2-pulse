-- 23-Dec-2026 (V64150): GAP of DO vs Scanning - DONE DH24 (SCM > RDC-OPS > DO VS SCANNING REPORT, Gap side):
-- "condition: DO VS SCAN BIN WISE ACH LESS THAN 98%". Bin-wise ACH = sum(SCAN) / sum(NET DO QTY) of a BIN on a DO END DATE (user's
-- choice: bin per day). Gap = bin-days with ACH < 98%. Bin-days with no net DO qty have no ACH and are left out.
-- Source V_MSA_DO_SCAN_DONE_DH24 is DATA_PLATFORM_ADMIN's view (the library report scm-msa-do-scan-done-dh24): only read here.

-- One-liner dashboard: one row per gap bin-day (a bin is always on one section / floor)
create or replace view V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24_BIN_GAP copy grants
  COMMENT='DO vs Scanning DONE DH24 GAP: bin-days (BIN x DO END DATE) whose ACH (scan / net DO qty) is below 98%'
as
select DO_END_DATE, max(CYCLE) as CYCLE, BIN, max(SECTION_FLOOR) as SECTION_FLOOR, max(SECTION) as SECTION, max(FLOOR) as FLOOR,
       count(*) as LINES, count(distinct DO_NO) as DOS, count(distinct SITE) as STORES, count(distinct CARD_NO) as PICKERS,
       count(distinct ART) as ARTICLES, sum(DO_QTY) as DO_QTY, sum(NET_DO_QTY) as NET_DO_QTY, sum(SCAN) as SCAN,
       sum(DIFF_QTY) as DIFF_QTY, sum(SCAN) / sum(NET_DO_QTY) as BIN_ACH,
       case when sum(SCAN) / sum(NET_DO_QTY) < 0.5 then '1. Below 50%'
            when sum(SCAN) / sum(NET_DO_QTY) < 0.8 then '2. 50% - 80%'
            when sum(SCAN) / sum(NET_DO_QTY) < 0.9 then '3. 80% - 90%'
            when sum(SCAN) / sum(NET_DO_QTY) < 0.95 then '4. 90% - 95%'
            else '5. 95% - 98%' end as ACH_BAND,
       max(REFRESHED_AT) as REFRESHED_AT
  from V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24
 group by DO_END_DATE, BIN
having sum(NET_DO_QTY) > 0 and sum(SCAN) / sum(NET_DO_QTY) < 0.98;

-- Detailed: the report's lines of those bin-days, + the bin-day totals and ACH % (percent, like the report's ACH %)
create or replace view V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24_GAP copy grants
  COMMENT='DO vs Scanning DONE DH24 GAP: report lines of bin-days whose bin ACH (scan / net DO qty) is below 98%'
as
select d.*, b.NET_DO_QTY as BIN_DAY_DO_QTY, b.SCAN as BIN_DAY_SCAN, round(b.BIN_ACH * 100, 2) as BIN_DAY_ACH_PCT
  from V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24 d
  join V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24_BIN_GAP b
    on b.DO_END_DATE = d.DO_END_DATE and equal_null(b.BIN, d.BIN);

grant select on view V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24_BIN_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_MSA_DO_SCAN_DONE_DH24_GAP to role PULSE_SVC_ROLE
