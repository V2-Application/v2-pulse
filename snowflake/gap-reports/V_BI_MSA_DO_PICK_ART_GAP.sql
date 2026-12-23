-- 23-Dec-2026 (V64150): GAP of DO vs Scanning - picking dashboard (SCM > RDC-OPS > REPORTS > MSA > DO VS SCANNING > DO VS SCAN DONE,
-- Gap side): "DO VS SCAN ARTICLE WISE LESS THAN 98%". Article-wise ACH = sum(SCAN QTY) / sum(NET DO QTY) of an ARTICLE on a
-- DO START DATE at a DC (the dashboard's own Scan ACH % and date, per day like the bin-wise gap). Gap = article-days below 98%.
-- Source V_BI_MSA_DO_PICK_V11_SEG is DATA_PLATFORM_ADMIN's view (dataset msa_do_pick): only read here.

-- Detailed report: one row per gap article-day
create or replace view V2RETAIL.PULSE.V_BI_MSA_DO_PICK_ART_DAY_GAP copy grants
  COMMENT='DO vs Scanning picking GAP: article-days (DC x DO start date x article) whose scan ACH (scan / net DO qty) is below 98%'
as
select DC, DO_START_DATE, ART, max(MC_DESC) as MC_DESC, max(DIVISION) as DIVISION, max(SEGMENT) as SEGMENT,
       count(distinct DO_NO) as DOS, count(distinct SITE) as STORES, count(distinct CARD_NO) as PICKERS,
       count(distinct BIN) as BINS, count(*) as LINES,
       sum(NET_DO_QTY) as NET_DO_QTY, sum(SCAN_QTY) as SCAN_QTY, sum(NOT_SCAN_QTY) as NOT_SCAN_QTY,
       sum(V11_QTY) as V11_QTY, sum(OPEN_QTY) as OPEN_QTY, sum(PARTIAL_QTY) as PARTIAL_QTY,
       round(sum(SCAN_QTY) / sum(NET_DO_QTY) * 100, 2) as ACH_PCT,
       case when sum(SCAN_QTY) / sum(NET_DO_QTY) < 0.5 then '1. Below 50%'
            when sum(SCAN_QTY) / sum(NET_DO_QTY) < 0.8 then '2. 50% - 80%'
            when sum(SCAN_QTY) / sum(NET_DO_QTY) < 0.9 then '3. 80% - 90%'
            when sum(SCAN_QTY) / sum(NET_DO_QTY) < 0.95 then '4. 90% - 95%'
            else '5. 95% - 98%' end as ACH_BAND,
       max(REFRESHED_AT) as REFRESHED_AT
  from V2RETAIL.PULSE.V_BI_MSA_DO_PICK_V11_SEG
 group by DC, DO_START_DATE, ART
having sum(NET_DO_QTY) > 0 and sum(SCAN_QTY) / sum(NET_DO_QTY) < 0.98;

-- One-liner (copy of the picking dashboard on dataset msa_do_pick_art_gap): the source lines of those article-days, same columns
create or replace view V2RETAIL.PULSE.V_BI_MSA_DO_PICK_ART_GAP copy grants
  COMMENT='DO vs Scanning picking GAP: picking lines of article-days whose scan ACH (scan / net DO qty) is below 98%'
as
select s.*
  from V2RETAIL.PULSE.V_BI_MSA_DO_PICK_V11_SEG s
  join V2RETAIL.PULSE.V_BI_MSA_DO_PICK_ART_DAY_GAP g
    on equal_null(g.DC, s.DC) and g.DO_START_DATE = s.DO_START_DATE and equal_null(g.ART, s.ART);

grant select on view V2RETAIL.PULSE.V_BI_MSA_DO_PICK_ART_DAY_GAP to role PULSE_SVC_ROLE;
grant select on view V2RETAIL.PULSE.V_BI_MSA_DO_PICK_ART_GAP to role PULSE_SVC_ROLE
