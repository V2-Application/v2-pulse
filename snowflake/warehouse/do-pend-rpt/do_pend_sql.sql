-- DO PEND RPT (V2Pulse WAREHOUSE > DO PEND RPT), 11-Nov-2026, user definition:
--   DO pending = (1) DOs where no scan has started yet  +  (2) DOs partially picked and not closed in SAP.
-- (1) PULSE.MSA_DO_SCAN_PENDING  (DOs SAP shows pending at the closing, no picker scan in ZWM_HU_BIN)
-- (2) PULSE.MSA_DO_PICK where PICK_STATUS = 'OPEN - WAITING FOR V11' (some scans, SAP still shows the DO pending)
-- Both built by PULSE.SP_REFRESH_MSA_DO_SCAN (task 06:30/08:30/13:30/17:30/21:30 IST); this runs 25 min later.
-- DOs already PGI'd (LIKP.WBSTK = 'C') are dropped.
create or replace procedure V2RETAIL.PULSE.SP_REFRESH_DO_PEND()
returns varchar language sql execute as owner as
$$
begin
create or replace table V2RETAIL.PULSE.DO_PEND_LINES comment = 'DO PEND RPT: DH24/DW01 DO lines pending = picking not started + partially picked & DO not closed in SAP. Built by PULSE.SP_REFRESH_DO_PEND from PULSE.MSA_DO_SCAN_PENDING / MSA_DO_PICK.' as
with cd as (select max(CLOSING_DATE) CD from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING),
ns as (
  select DC, 'PICKING NOT STARTED' PEND_TYPE, DO_NO::varchar DO_NO, DO_DATE, null::date DO_START_DATE, null::date LAST_SCAN_DATE, SITE, STORE_NM,
         STO_NO::varchar STO_NO, '-' PICKER, ART::varchar ART, DIV, MC_DESC, SECTION, FLOOR, SECTION_FLOOR, BIN, coalesce(CRATE_NO, '-') CRATE_NO,
         case when coalesce(CRATE_NO, '-') = '-' then 'FLOOR BIN' when left(CRATE_NO, 2) in ('51', '80', '70', '50', '60') then 'VENDOR HU'
              when left(CRATE_NO, 2) in ('10', '20', '00') then 'RDC HU' else 'NORMAL HU' end MSA_HU_TYPE,
         NET_DO_QTY DO_QTY, SCAN SCAN_QTY, greatest(DIFF_QTY, 0) PEND_QTY
  from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING),
pp as (
  select p.DC, 'PARTIALLY PICKED - DO OPEN' PEND_TYPE, p.DO_NO::varchar DO_NO, p.DO_DATE, p.DO_START_DATE, p.DO_END_DATE LAST_SCAN_DATE, p.SITE,
         ltrim(substr(p.STORE, length(p.SITE) + 1)) STORE_NM, null::varchar STO_NO, p.PICKER, p.ART, p.DIVISION as DIV, p.MC_DESC, p.SECTION, p.FLOOR, p.SECTION_FLOOR,
         p.BIN, '-' CRATE_NO, p.MSA_HU_TYPE, p.NET_DO_QTY DO_QTY, p.SCAN_QTY, greatest(coalesce(p.OPEN_QTY, 0), 0) PEND_QTY
  from V2RETAIL.PULSE.MSA_DO_PICK p where p.PICK_STATUS = 'OPEN - WAITING FOR V11'),
u as (select * from ns union all select * from pp)
select u.DC, u.PEND_TYPE, u.DO_NO, u.DO_DATE, u.DO_START_DATE, u.LAST_SCAN_DATE, u.SITE, coalesce(u.SITE || ' ' || u.STORE_NM, u.SITE, '-') STORE, u.STORE_NM,
       u.STO_NO, coalesce(u.PICKER, '-') PICKER, u.ART, coalesce(nullif(sm.ST_STAT, ''), 'UPC') STORE_STATUS, coalesce(pr.SEG, 'NA') SEG, coalesce(u.DIV, '-') as DIV, u.MC_DESC,
       coalesce(nullif(u.SECTION, ''), 'BLANK') SECTION, coalesce(nullif(u.FLOOR, ''), 'BLANK') FLOOR, coalesce(nullif(u.SECTION_FLOOR, ''), 'BLANK') SECTION_FLOOR,
       u.BIN, u.CRATE_NO, u.MSA_HU_TYPE, u.DO_QTY, u.SCAN_QTY, u.PEND_QTY,
       datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) AGE_DAYS,
       case when u.DO_DATE is null then 'NO DATE' when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 3 then '1. 0-3 DAYS'
            when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 7 then '2. 4-7 DAYS' when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 15 then '3. 8-15 DAYS'
            when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 30 then '4. 16-30 DAYS' else '5. ABOVE 30 DAYS' end AGEING,
       iff(u.DO_DATE is null, 'NO DATE', to_char(u.DO_DATE, 'YYYY-MM (MON)')) DO_MONTH,
       u.DO_NO PEND_DO, iff(u.PEND_TYPE = 'PICKING NOT STARTED', u.DO_NO, null) NOTSTART_DO, iff(u.PEND_TYPE = 'PICKING NOT STARTED', u.PEND_QTY, 0) NOTSTART_QTY,
       iff(u.PEND_TYPE = 'PARTIALLY PICKED - DO OPEN', u.DO_NO, null) PARTIAL_DO, iff(u.PEND_TYPE = 'PARTIALLY PICKED - DO OPEN', u.PEND_QTY, 0) PARTIAL_PEND_QTY,
       u.DC || '|' || u.DO_NO || '|' || u.ART || '|' || coalesce(u.BIN, '') || '|' || row_number() over (partition by u.DC, u.DO_NO, u.ART, u.BIN order by u.PEND_QTY desc) LINE_KEY,
       (select CD from cd) CLOSING_DATE,
       to_char(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-MM-YYYY HH24:MI') || ' IST | SAP closing ' || to_char((select CD from cd), 'DD-MM-YYYY') LAST_REFRESHED,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz REFRESHED_AT
from u left join V2RETAIL.BRONZE.LIKP l on l.VBELN = u.DO_NO
left join (select ARTICLE_NUMBER_TXT, max(SEG) SEG from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1) pr on pr.ARTICLE_NUMBER_TXT = u.ART
left join (select trim(ST_CD) ST_CD, max(trim(ST_STAT)) ST_STAT from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1) sm on sm.ST_CD = u.SITE   -- store status ACT / UPC (missing in master = UPC)
where coalesce(l.WBSTK, '') <> 'C';
grant select on table V2RETAIL.PULSE.DO_PEND_LINES to role PULSE_SVC_ROLE;
return 'DO_PEND_LINES ' || (select count(*) from V2RETAIL.PULSE.DO_PEND_LINES) || ' lines, ' || (select count(distinct DO_NO) from V2RETAIL.PULSE.DO_PEND_LINES) || ' DOs';
end;
$$;
call V2RETAIL.PULSE.SP_REFRESH_DO_PEND();
create or replace view V2RETAIL.PULSE.V_WM_DO_PEND_LINES comment = 'V2Pulse DO PEND RPT dataset wm_do_pend: PULSE.DO_PEND_LINES (DH24/DW01 DO pending = picking not started + partially picked & DO open)' as select * from V2RETAIL.PULSE.DO_PEND_LINES;
grant select on view V2RETAIL.PULSE.V_WM_DO_PEND_LINES to role PULSE_SVC_ROLE;
create or replace task V2RETAIL.PULSE.TASK_REFRESH_DO_PEND warehouse = COMPUTE_WH schedule = 'USING CRON 55 6,8,13,17,21 * * * Asia/Kolkata' comment = 'DO PEND RPT refresh, 25 min after PULSE.TASK_REFRESH_MSA_DO_SCAN' as call V2RETAIL.PULSE.SP_REFRESH_DO_PEND();
alter task V2RETAIL.PULSE.TASK_REFRESH_DO_PEND resume;
