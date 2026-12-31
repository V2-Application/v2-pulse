-- 23-Dec-2026 (Dhyanu): SP_REFRESH_MIS_GAP as live after appending AX_LOYALTY_MTD, SAP_LOYALTY_MTD, DIFF_LOYALTY_MTD
-- (last columns of GOLD.MIS_GAP_AXAPTA_VS_SAP), then PULSE.V_MIS_AXAPTA_VS_SAP re-created with them. Run as PROGRAMMER_DEV_ROLE.
-- Applied 23-Dec-2026 about 11:40 IST; the procedure ran (197,387 rows) and the view kept its grants.
-- 30-Dec-2026 (Dhyanu, user: "fix the pulse"): 01 AXAPTA VS SAP takes the SAP billing copy instead of the hourly audit for a
-- store-day whose billing has documents created after the audit last measured that day. HX10 27-Nov-2026 showed MATCHED
-- (audit of 04-Dec) while the legacy SALE_POST feed billed the day again on 24-Dec (Rs 2,10,936.68, 32 docs).
-- MIS_SAP_BILL_TMP gains LAST_CREATED (VBRK ERDAT + ERZET, IST like MEASURED_AT). No output column changes.
-- 31-Dec-2026 (Dhyanu, Finance mail from Ram Kishan, user: "fix it"): 01 AXAPTA VS SAP SAP column = SAP billing (FP + CFP) for
-- every store-day older than yesterday (IST) whose billing copy is complete; the hourly audit is used only for yesterday.
-- The audit compares quantities, so on its days SAP was the till value less its open gap and a value-only difference
-- showed as matched (1-27 Dec: SAP column 4,05,86,18,663.32 vs T-code / VBRK FP+CFP 4,05,85,91,964.21; HB15 daily,
-- HR26 / HM42 / HM52 Rs 2,000). New basis CLOSED shares the billing branch; no output column changes.

CREATE OR REPLACE PROCEDURE V2RETAIL.GOLD.SP_REFRESH_MIS_GAP()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS OWNER
AS '
declare
  n1 integer; n2 integer; n3 integer; n4 integer; n5 integer; n6 integer; n7 integer; ax_new integer; ax_old integer;
  mirror_incomplete exception (-20005, ''MIS GAP refresh refused: the Axapta mirror has fewer days than the live report (a reload in progress?), so the live tables were kept'');
  empty_result exception (-20001, ''MIS GAP refresh refused: a stage table came out empty, so the live tables were left as they were'');
begin
  -- store attributes: GOLD.MIS_STORE_ATTR (user''s choice 16-Oct-2026), the hierarchy only for a store it lacks
  create or replace temporary table V2RETAIL.GOLD.MIS_HIER_TMP as
    with a as (
      select upper(trim(STORE_CODE)) as SC, ZONE_CODE as ZONE, REGION_CODE as REGION, CLUSTER_CODE as CLUSTER,
             upper(trim(STATE)) as STATE, STORE_NAME
      from V2RETAIL.GOLD.MIS_STORE_ATTR
      where nullif(trim(STORE_CODE), '''') is not null
      qualify row_number() over (partition by upper(trim(STORE_CODE)) order by REFRESHED_AT desc nulls last) = 1),
    h as (
      select upper(trim(STORE_CODE)) as SC, ZONE_CODE as ZONE, REGION_CODE as REGION,
             CLUSTER_CODE as CLUSTER, upper(nullif(trim(STORE_STATE), '''')) as STATE
      from V2RETAIL.RETAIL_HUB.STORE_HIERARCHY
      where nullif(trim(STORE_CODE), '''') is not null
      qualify row_number() over (partition by upper(trim(STORE_CODE)) order by SYNCED_AT desc) = 1),
    k as (select SC from a union select SC from h)
    select k.SC, coalesce(a.ZONE, h.ZONE) as ZONE, coalesce(a.REGION, h.REGION) as REGION,
           coalesce(a.CLUSTER, h.CLUSTER) as CLUSTER, coalesce(nullif(a.STATE, ''''), h.STATE) as STATE, a.STORE_NAME
    from k left join a on a.SC = k.SC left join h on h.SC = k.SC;

  -- days whose SAP side is loaded (the VM job reads SAP live and writes these)
  create or replace temporary table V2RETAIL.GOLD.MIS_DAYS_TMP as
    select distinct BIZ_DATE from V2RETAIL.GOLD.MIS_GAP_STORE_DAY where BIZ_DATE >= ''2025-04-01''::date;

  -- Axapta sale and loyalty-card sale per store per TRANSDATE, from the mirror
  create or replace temporary table V2RETAIL.GOLD.MIS_AX_TMP as
    with b as (
      select to_timestamp_ntz(TRANSDATE, 9)::date as D, upper(trim(STORE)) as ST, TRANSACTIONID, GROSSAMOUNT, NUMBEROFITEMS
      from V2RETAIL.CRM_BRONZE.AXAPTA_BILL_WISE_DATA
      where to_timestamp_ntz(TRANSDATE, 9)::date >= ''2025-04-01''::date
        and ENTRYSTATUS = 0 and nvl(trim(RECEIPTID), '''') <> ''''),
    sale as (select D, ST, -sum(GROSSAMOUNT) as AMT, sum(NUMBEROFITEMS) as QTY from b group by 1, 2),
    loy as (
      select b.D, b.ST, -sum(s.NETAMOUNTINCLTAX) as AMT
      from V2RETAIL.CRM_BRONZE.AXAPTA_SALESTRANS s
      join b on b.TRANSACTIONID = s.TRANSACTIONID
      where s.TRANSACTIONSTATUS = 0
        and ltrim(s.ITEMID, ''0'') in (''1730000003'', ''1730000004'', ''1730000018'')
      group by 1, 2)
    select sale.D, sale.ST, sale.AMT as AX_SALE, nvl(loy.AMT, 0) as AX_LOY, sale.QTY as AX_QTY
    from sale left join loy on loy.D = sale.D and loy.ST = sale.ST
    where sale.D in (select BIZ_DATE from V2RETAIL.GOLD.MIS_DAYS_TMP);

  -- Axapta tender per store per TRANSDATE per MOP (same tender map as the report job).
  -- Only days whose payment copy is COMPLETE: the one-time history load (before Jun-2026) dropped the
  -- negative change-given lines (0 of 1.1M cash lines a month, vs 38.6% after), so cash tender on those
  -- days is overstated by all change handed back plus un-netted keyed amounts (9,99,99,99,99,999...).
  -- A complete day has ~35k negative lines; a day with under 100 is left without an Axapta tender.
  create or replace temporary table V2RETAIL.GOLD.MIS_AX_MOP_TMP as
    with complete_days as (
      select to_timestamp_ntz(TRANSDATE, 9)::date as D
      from V2RETAIL.CRM_BRONZE.AXAPTA_PAYMENTTRANS
      where to_timestamp_ntz(TRANSDATE, 9)::date >= ''2025-04-01''::date and AMOUNTTENDERED < 0
        and TENDERTYPE in (1, 5)   -- CASH change lines only: UPI/card refunds are negative lines too and exist in every month
      group by 1 having count(*) >= 100),
    pr as (
      select to_timestamp_ntz(p.TRANSDATE, 9)::date as D, upper(trim(p.STORE)) as ST, p.RECEIPTID, p.TENDERTYPE,
             sum(p.AMOUNTTENDERED) as NET
      from V2RETAIL.CRM_BRONZE.AXAPTA_PAYMENTTRANS p
      join V2RETAIL.CRM_BRONZE.AXAPTA_BILL_WISE_DATA b on b.TRANSACTIONID = p.TRANSACTIONID
      where to_timestamp_ntz(p.TRANSDATE, 9)::date >= ''2025-04-01''::date
        and b.ENTRYSTATUS = 0 and p.TRANSACTIONSTATUS = 0
      group by 1, 2, 3, 4)
    select D, ST,
           case TENDERTYPE when 1 then ''CASH'' when 5 then ''CASH'' when 2 then ''CARD-HDFC'' when 4 then ''CN''
                           when 12 then ''UPI-PHONEPE-LINK'' when 14 then ''UPI-PHONEPE-QR'' when 16 then ''UPI-PAYTM''
                           when 17 then ''CARD-PAYTM'' when 18 then ''UPI-AMAZON'' end as MOP,
           sum(NET) as AX_AMT
    from pr
    where NET <> 0 and MOP is not null and D in (select BIZ_DATE from V2RETAIL.GOLD.MIS_DAYS_TMP)
      and D in (select D from complete_days)
    group by 1, 2, 3;

  -- never blank a day: if the mirror shows Axapta for fewer days than the live report already
  -- has (the 2-minute Axapta sync deletes and reloads store-days), keep the live tables. 17-Oct 09:00
  -- an hourly refresh read 16-Oct mid-reload and blanked AXAPTA for all 431 stores.
  select count(distinct D) into :ax_new from V2RETAIL.GOLD.MIS_AX_TMP;
  select count(distinct TRANSDATE) into :ax_old from V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP where AXAPTA is not null;
  if (ax_new < ax_old) then
    raise mirror_incomplete;
  end if;

  -- MPOS (new POS) till, kept apart from Axapta: any store present in CRM_BRONZE.MPOS_* (HD22 since
  -- 30-Sep-2026, 7 more stores from 16-Oct). Completed bills only (ENTRYSTATUS = 1); returns subtract.
  create or replace temporary table V2RETAIL.GOLD.MIS_MPOS_TMP as
    select TRANSDATE as D, upper(trim(STORE)) as ST,
           -- 2026-10-21: a "return" bill can be an exchange that nets positive (HO12 20-Oct: return bills from
           -- -1,599 to +5,450), so the bill''s own signed NETAMOUNT is the amount, not -abs(GROSS). HO12 20-Oct:
           -- sum(NETAMOUNT) 54,699 = SAP''s MPOS billing exactly; the old -abs() gave 27,024.
           sum(NETAMOUNT) as MPOS_SALE,
           sum(iff(NETAMOUNT < 0, -abs(NUMBEROFITEMS), NUMBEROFITEMS)) as MPOS_QTY
    from V2RETAIL.CRM_BRONZE.MPOS_BILL_WISE
    where ENTRYSTATUS = 1 and TRANSDATE >= ''2025-04-01''::date
      and TRANSDATE in (select BIZ_DATE from V2RETAIL.GOLD.MIS_DAYS_TMP)
    group by 1, 2;
  -- MPOS tender per MOP. UPI lands in SAP on UPI-PHONEPE-QR (proven to the rupee on HD22, 1-16 Oct).
  create or replace temporary table V2RETAIL.GOLD.MIS_MPOS_MOP_TMP as
    select TRANSDATE as D, upper(trim(STORE)) as ST,
           case upper(trim(MOP_TYPE)) when ''CASH'' then ''CASH'' when ''UPI'' then ''UPI-PHONEPE-QR''
                                      when ''CREDITMEMO'' then ''CN'' when ''CARD'' then ''CARD-HDFC''
                                      else ''MPOS-'' || upper(trim(MOP_TYPE)) end as MOP,
           -- (2026-10-21) AMOUNTCUR = amount applied to the bill; AMOUNTTENDERED is the cash handed over before
           -- change (HW25 17-Oct: tendered 2,000 + 1,000, applied 1,750 + 750 = the bills = SAP''s 2,500)
           sum(AMOUNTCUR) as MPOS_AMT
    from V2RETAIL.CRM_BRONZE.MPOS_PAYMENT_WISE
    where TRANSACTIONSTATUS = 1 and TRANSDATE >= ''2025-04-01''::date
      and TRANSDATE in (select BIZ_DATE from V2RETAIL.GOLD.MIS_DAYS_TMP)
    group by 1, 2, 3
    having sum(AMOUNTCUR) <> 0;

  -- SAP loyalty-card postings (Z_FI_LOY_INV_POST / FB70, BLART DR): revenue GLs 3101000021/22/23 net of GST,
  -- posting date = sale date, profit centre = store (receipt in ZUONR as fallback). Grossed up x1.18 so it
  -- compares with the till''s AX-LOYALTY (finance''s SAP-LOYALTY column). SAP posts the card''s face value;
  -- the till records the discounted amount paid, so SAP can run a few % above the till.
  create or replace temporary table V2RETAIL.GOLD.MIS_SAP_LOY_TMP as
    select D, ST, round(sum(NET) * 1.18, 2) as SAP_LOY
    from (select try_to_date(BUDAT, ''YYYYMMDD'') as D,
                 coalesce(nullif(upper(trim(PRCTR)), ''''), left(upper(trim(ZUONR)), 4)) as ST,
                 iff(SHKZG = ''H'', 1, -1) * try_to_double(DMBTR) as NET
          from V2RETAIL.BRONZE.BSIS where HKONT in (''3101000021'', ''3101000022'', ''3101000023'') and BUDAT >= ''20250401''
          union all
          select try_to_date(BUDAT, ''YYYYMMDD''), coalesce(nullif(upper(trim(PRCTR)), ''''), left(upper(trim(ZUONR)), 4)),
                 iff(SHKZG = ''H'', 1, -1) * try_to_double(DMBTR)
          from V2RETAIL.BRONZE.BSAS where HKONT in (''3101000021'', ''3101000022'', ''3101000023'') and BUDAT >= ''20250401'')
    group by 1, 2;

  -- SAP billed sale per store-day = finance''s SAP column (reconciled 2026-10-19 against every dated
  -- AXAPTA VS SAP file Feb-Oct 2026: FP + CFP billing, gross incl. tax, not cancelled, by KUNAG + FKDAT,
  -- matched 98-100% of store-days in every month). Only days whose overnight copy is complete
  -- (>= 1000 FP documents) count; BRONZE.VBRK is missing 19-22 Jun 2026, those days fall back to tender.
  create or replace temporary table V2RETAIL.GOLD.MIS_SAP_BILL_TMP as
    with v as (
      select try_to_date(FKDAT, ''YYYYMMDD'') as D, upper(trim(KUNAG)) as ST, FKART,
             try_to_timestamp_ntz(ERDAT || ERZET, ''YYYYMMDDHH24MISS'') as CREATED_AT,
             try_to_double(iff(right(trim(NETWR), 1) = ''-'', ''-'' || rtrim(trim(NETWR), ''-''), trim(NETWR)))
           + nvl(try_to_double(iff(right(trim(MWSBK), 1) = ''-'', ''-'' || rtrim(trim(MWSBK), ''-''), trim(MWSBK))), 0) as G
      from V2RETAIL.BRONZE.VBRK
      where FKART in (''FP'', ''CFP'') and nvl(FKSTO, '''') <> ''X'' and FKDAT >= ''20250401''),
    ok as (select D from v where FKART = ''FP'' group by 1 having count(*) >= 1000)
    select D, ST, round(sum(G), 2) as SAP_BILL, max(CREATED_AT) as LAST_CREATED
    from v where D in (select D from ok) group by 1, 2;

  -- 01 AXAPTA VS SAP = SALES: till sale against SAP billed sale.
  -- SAP side, best source first:
  --   1. LIVE SAP: the VM''s hourly four-stream audit (FinanceHUB pos_gap_audit, read live over RFC),
  --      copied to MIS_SALES_GAP_LIVE every hour. A store-day it marked fixed is 0; an open one is its
  --      signed est_value when the sale or return quantity is short (tender-only faults are a MOP issue).
  --      Store-days the audit did not flag on a day it covered are matched.
  --   2. OVERNIGHT SAP copy (BRONZE VBRK/VBRP via CRM_SILVER.V_ARTICLE_WISE_AX_VS_SAP): MIS_SALES_GAP_LINE.
  create or replace table V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP__STG as
    with ax_days as (select distinct D from V2RETAIL.GOLD.MIS_AX_TMP),
    sg_days as (select BIZ_DATE, max(LOADED_AT) as COPY_AT from V2RETAIL.GOLD.MIS_SALES_GAP_DAYS group by 1),
    sg as (select BIZ_DATE, STORE, sum(GAP_VALUE) as GAP, count(*) as LINES,
                  sum(iff(SIDE = ''S'', QTY_DIFF, 0)) as S_QTY,
                  sum(iff(SIDE = ''RET'', QTY_DIFF, 0)) as R_QTY
           from V2RETAIL.GOLD.MIS_SALES_GAP_LINE group by 1, 2),
    -- per day: the hourly live audit re-measures only YESTERDAY, so an older open row can be stale (HS10 02-Oct
    -- Rs 3.31 L, HW21 04-Oct -Rs 11.7 L were posted after their last measurement). The newer source wins:
    -- live when the audit measured the day after the copy''s data time, else the overnight copy.
    lv_days as (select l.BIZ_DATE, max(l.MEASURED_AT) as AS_OF,
                       iff(max(l.MEASURED_AT) >= nvl(max(c.COPY_AT), ''1900-01-01''::timestamp_ntz), ''LIVE'', ''COPY'') as BASIS
                from V2RETAIL.GOLD.MIS_SALES_GAP_LIVE l left join sg_days c on c.BIZ_DATE = l.BIZ_DATE group by 1),
    lv as (select BIZ_DATE, STORE,
                  max(iff(FIXED_AT is null and (abs(nvl(S_QTY_SHORT, 0)) > 0.001 or abs(nvl(RC_QTY_SHORT, 0)) > 0.001), 1, 0)) as IS_OPEN,
                  sum(iff(FIXED_AT is null, nvl(S_QTY_SHORT, 0), 0)) as S_QTY,
                  sum(iff(FIXED_AT is null, nvl(RC_QTY_SHORT, 0), 0)) as RC_QTY,
                  sum(iff(FIXED_AT is null and (abs(nvl(S_QTY_SHORT, 0)) > 0.001 or abs(nvl(RC_QTY_SHORT, 0)) > 0.001),
                          nvl(EST_VALUE, 0), 0)) as EST,
                  max(GAP_TYPE) as GAP_TYPE
           from V2RETAIL.GOLD.MIS_SALES_GAP_LIVE group by 1, 2),
    mlv as (select BIZ_DATE, STORE,
                   sum(iff(FIXED_AT is null and (abs(nvl(S_QTY_SHORT, 0)) + abs(nvl(R_QTY_SHORT, 0)) + abs(nvl(C_QTY_SHORT, 0))) > 0.001,
                           nvl(EST_VALUE, 0), 0)) as GAP
            from V2RETAIL.GOLD.MIS_SALES_GAP_LIVE_MPOS group by 1, 2),
    -- live decides WHETHER a store-day is still open; the amount is the article lines at till price
    -- (tax included, as the till is) when their sale qty agrees with the audit''s, else the audit''s estimate.
    -- (2026-12-14) the return qty must agree too: HB65 16-Nov showed -5,325 because 9 returns SAP billed as CFP
    -- were in the copy as unbilled (-5,495) while the audit had 0 returns short; real gap 170.
    lvg as (select lv.BIZ_DATE, lv.STORE, lv.GAP_TYPE,
                   iff(lv.IS_OPEN = 1 and sg.GAP is not null and abs(nvl(sg.S_QTY, 0) - lv.S_QTY) < 0.001
                           and abs(nvl(sg.R_QTY, 0) - lv.RC_QTY) < 0.001, 1, 0) as USED_SG,
                   iff(lv.IS_OPEN = 0, 0, iff(USED_SG = 1, sg.GAP, lv.EST)) as GAP
            from lv left join sg on sg.BIZ_DATE = lv.BIZ_DATE and sg.STORE = lv.STORE),
    -- (2026-10-21, user) every store-day from ANY source: the SAP tender copy, the Axapta till, SAP billing
    -- and the MPOS till - a sale SAP billed that our tills do not hold must still show (HU83 Oct-2026, 1.19 L)
    k as (select BIZ_DATE as D, STORE as ST from V2RETAIL.GOLD.MIS_GAP_STORE_DAY
          union select D, ST from V2RETAIL.GOLD.MIS_AX_TMP
          union select D, ST from V2RETAIL.GOLD.MIS_SAP_BILL_TMP where abs(SAP_BILL) >= 1
          union select D, ST from V2RETAIL.GOLD.MIS_MPOS_TMP),
    j as (
      select k.D as TRANSDATE, k.ST as STORE, s.ST_NAME,
             a.AX_SALE, nvl(a.AX_LOY, 0) as AX_LOY, s.LOADED_AT, s.SAP_SALE
      from k
      left join V2RETAIL.GOLD.MIS_GAP_STORE_DAY s on s.BIZ_DATE = k.D and s.STORE = k.ST
      left join V2RETAIL.GOLD.MIS_AX_TMP a on a.D = k.D and a.ST = k.ST
      where k.D >= ''2025-04-01''::date)
    select j.TRANSDATE, j.STORE, coalesce(nullif(j.ST_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE,
           iff(j.TRANSDATE in (select D from ax_days), round(nvl(j.AX_SALE, 0) - j.AX_LOY, 2), null) as AXAPTA,
           round(nvl(mp.MPOS_SALE, 0), 2) as MPOS,
           round(AXAPTA + MPOS, 2) as TILL_TOTAL,
           -- the hourly audit measures Axapta + MPOS together against SAP, so its gap applies to the total
           round(nvl(mlv.GAP, 0), 2) as MPOS_GAP,
           -- copy basis: the article view compares the Axapta till with ALL SAP billing (MPOS''s included), so
           -- an MPOS store''s true gap on that basis is the copy gap plus its MPOS till
           -- (2026-12-30) a store-day billed after the audit measured it uses the billing copy (BILL), not the audit
           round(case when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end = ''LIVE'' then TILL_TOTAL - nvl(lv.GAP, 0) - MPOS_GAP
                      -- (2026-10-19) otherwise SAP''s billed sale itself, finance''s own SAP column (see MIS_SAP_BILL_TMP)
                      when bd.D is not null then nvl(sb.SAP_BILL, 0)
                      when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end = ''COPY'' or sd.BIZ_DATE is not null then TILL_TOTAL - nvl(sg.GAP, 0) - MPOS
                      -- a day with no billing copy (19-22 Jun 2026): SAP''s FI tender posting for the store-day
                      when j.SAP_SALE is not null then j.SAP_SALE - j.AX_LOY end, 2) as SAP,
           round(TILL_TOTAL - SAP, 2) as AX_VS_SAP,
           j.AX_LOY as AX_LOYALTY,
           round(nvl(sl.SAP_LOY, 0), 2) as SAP_LOYALTY,
           round(j.AX_LOY - nvl(sl.SAP_LOY, 0), 2) as DIFF_LOYALTY,
           -- month-to-date running totals per store, for finance''s 01-SUMMARY (TD | MTD) layout
           round(sum(AXAPTA) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                   rows between unbounded preceding and current row), 2) as AXAPTA_MTD,
           round(sum(SAP) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                rows between unbounded preceding and current row), 2) as SAP_MTD,
           round(sum(AX_VS_SAP) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                      rows between unbounded preceding and current row), 2) as AX_VS_SAP_MTD,
           -- (2026-10-21) MPOS and till MTD so the summary adds up (AXAPTA-MTD + MPOS-MTD = TILL-MTD vs SAP-MTD),
           -- and a month-to-date gap flag: a store matched today can still carry an open gap from earlier in the month
           round(sum(MPOS) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                 rows between unbounded preceding and current row), 2) as MPOS_MTD,
           round(sum(TILL_TOTAL) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                       rows between unbounded preceding and current row), 2) as TILL_TOTAL_MTD,
           iff(abs(AX_VS_SAP_MTD) >= 1, ''GAP'', ''MATCHED'') as GAP_FLAG_MTD,
           round(abs(AX_VS_SAP), 2) as ABS_GAP,
           iff(abs(AX_VS_SAP) >= 1, 1, 0) as GAP_STORE_DAY,
           -- one-word selector for the dashboards'' GAP filter
           case when SAP is null then ''NO SAP BASIS'' when abs(AX_VS_SAP) >= 1 then ''GAP'' else ''MATCHED'' end as GAP_FLAG,
           -- line count only when the overnight lines are the basis; the overnight copy can lag SAP by a day
           case when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end = ''LIVE'' then iff(lv.USED_SG = 1, sg.LINES, null)
                else iff(abs(AX_VS_SAP) >= 1, nvl(sg.LINES, 0), 0) end as GAP_LINES,
           case when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end = ''LIVE'' then ''Live SAP (hourly audit '' || to_char(ld.AS_OF, ''DD-Mon HH24:MI'') || '')''
                -- (2026-12-30) billed after the audit measured the day: the billing copy is newer
                when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end = ''BILL''
                then ''SAP billing (FP + CFP), billed after the hourly audit of '' || to_char(ld.AS_OF, ''DD-Mon HH24:MI'')
                when bd.D is not null then ''SAP billing (FP + CFP, overnight copy)''
                when sd.BIZ_DATE is not null then ''SAP copy as of '' || to_char(sd.COPY_AT, ''DD-Mon HH24:MI'')
                when j.SAP_SALE is not null then ''SAP FI tender posting (billing copy missing)'' end as SAP_SOURCE,
           case when nvl(case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end, '''') <> ''LIVE'' and (bd.D is not null or sd.BIZ_DATE is null)
                then iff(abs(AX_VS_SAP) >= 1, ''STORE-DAY TOTAL'', null)
                when case when bd.D is not null and j.TRANSDATE < convert_timezone(''Asia/Kolkata'', current_timestamp())::date - 1 then ''CLOSED'' when ld.BASIS = ''LIVE'' and sb.LAST_CREATED > ld.AS_OF then ''BILL'' else ld.BASIS end <> ''LIVE'' then iff(abs(AX_VS_SAP) >= 1, nvl(lv.GAP_TYPE, ''ARTICLE LINES''), null)
                when MPOS_GAP <> 0 and abs(nvl(lv.GAP, 0)) < 0.01 then ''MPOS_NOT_BILLED''
                when MPOS_GAP <> 0 then lv.GAP_TYPE || '' + MPOS_NOT_BILLED'' else lv.GAP_TYPE end as GAP_TYPE,
           to_char(max(j.LOADED_AT) over (), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED,
           -- (2026-12-23) loyalty month-to-date per store, for finance''s 3.2-AX-LOYALTY VS SAP 01-SUMMARY (TD | MTD);
           -- appended last so every earlier column keeps its position
           round(sum(j.AX_LOY) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                     rows between unbounded preceding and current row), 2) as AX_LOYALTY_MTD,
           round(sum(nvl(sl.SAP_LOY, 0)) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                               rows between unbounded preceding and current row), 2) as SAP_LOYALTY_MTD,
           round(sum(j.AX_LOY - nvl(sl.SAP_LOY, 0)) over (partition by j.STORE, date_trunc(''month'', j.TRANSDATE) order by j.TRANSDATE
                                                          rows between unbounded preceding and current row), 2) as DIFF_LOYALTY_MTD
    from j
    left join lv_days ld on ld.BIZ_DATE = j.TRANSDATE
    left join sg_days sd on sd.BIZ_DATE = j.TRANSDATE
    left join lvg lv on lv.BIZ_DATE = j.TRANSDATE and lv.STORE = j.STORE
    left join sg on sg.BIZ_DATE = j.TRANSDATE and sg.STORE = j.STORE
    left join V2RETAIL.GOLD.MIS_MPOS_TMP mp on mp.D = j.TRANSDATE and mp.ST = j.STORE
    left join V2RETAIL.GOLD.MIS_SAP_LOY_TMP sl on sl.D = j.TRANSDATE and sl.ST = j.STORE
    left join (select distinct D from V2RETAIL.GOLD.MIS_SAP_BILL_TMP) bd on bd.D = j.TRANSDATE
    left join V2RETAIL.GOLD.MIS_SAP_BILL_TMP sb on sb.D = j.TRANSDATE and sb.ST = j.STORE
    left join mlv on mlv.BIZ_DATE = j.TRANSDATE and mlv.STORE = j.STORE
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = j.STORE
    order by TRANSDATE, STORE;

  -- 02 MOP VS SAP (store-day): SAP only, loyalty out of both sides
  create or replace table V2RETAIL.GOLD.MIS_GAP_MOP_VS_SAP__STG as
    select t.BIZ_DATE as TRANSDATE, t.STORE, coalesce(nullif(t.ST_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE,
           -- finance''s rules, reconciled 2026-10-19 against every dated MOP VS SAP file (Aug-Oct 2026):
           -- SAP-MOP  = SAP FI tender posting less SAP''s loyalty-card postings (GL x 1.18)  -> 99.9% Oct
           -- SAP-SALE = SAP billing FP + CFP gross, no loyalty deduction                    -> 99.9% Sep/Oct
           round(t.SAP_MOP - nvl(sl.SAP_LOY, 0), 2) as SAP_MOP,
           round(iff(bd.D is not null, nvl(sb.SAP_BILL, 0), t.SAP_SALE - nvl(a.AX_LOY, 0)), 2) as SAP_SALE,
           -- (2026-12-07) spelled out, not via the SAP_MOP / SAP_SALE aliases: Snowflake resolves those names to
           -- t.SAP_MOP / t.SAP_SALE (equal in MIS_GAP_STORE_DAY since Oct-2025), so DIFF, ABS_DIFF and
           -- GAP_STORE_DAY were 0 on every row from Oct-2025 (6-Dec-2026: t.* both 21,83,93,170.52)
           round(round(t.SAP_MOP - nvl(sl.SAP_LOY, 0), 2)
                 - round(iff(bd.D is not null, nvl(sb.SAP_BILL, 0), t.SAP_SALE - nvl(a.AX_LOY, 0)), 2), 2) as DIFF,
           abs(DIFF) as ABS_DIFF,
           iff(abs(DIFF) >= 10, 1, 0) as GAP_STORE_DAY,
           to_char(max(t.LOADED_AT) over (), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED
    from V2RETAIL.GOLD.MIS_GAP_STORE_DAY t
    left join V2RETAIL.GOLD.MIS_AX_TMP a on a.D = t.BIZ_DATE and a.ST = t.STORE
    left join V2RETAIL.GOLD.MIS_SAP_LOY_TMP sl on sl.D = t.BIZ_DATE and sl.ST = t.STORE
    left join (select distinct D from V2RETAIL.GOLD.MIS_SAP_BILL_TMP) bd on bd.D = t.BIZ_DATE
    left join V2RETAIL.GOLD.MIS_SAP_BILL_TMP sb on sb.D = t.BIZ_DATE and sb.ST = t.STORE
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = t.STORE
    where t.BIZ_DATE >= ''2025-04-01''::date
    order by TRANSDATE, STORE;

  -- 02 MOP-WISE (store-day-MOP): Axapta tender (mirror) + MPOS tender against SAP tender. Gross of loyalty.
  create or replace table V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG as
    with ax_days as (select distinct D from V2RETAIL.GOLD.MIS_AX_MOP_TMP),
    j as (
      select coalesce(s.BIZ_DATE, a.D, m.D) as TRANSDATE, coalesce(s.STORE, a.ST, m.ST) as STORE,
             coalesce(s.MOP, a.MOP, m.MOP) as MOP,
             a.AX_AMT, nvl(m.MPOS_AMT, 0) as MPOS_AMT, nvl(s.SAP_AMT, 0) as SAP_AMT, s.LOADED_AT
      from V2RETAIL.GOLD.MIS_GAP_STORE_DAY_MOP s
      full outer join V2RETAIL.GOLD.MIS_AX_MOP_TMP a on a.D = s.BIZ_DATE and a.ST = s.STORE and a.MOP = s.MOP
      full outer join V2RETAIL.GOLD.MIS_MPOS_MOP_TMP m
        on m.D = coalesce(s.BIZ_DATE, a.D) and m.ST = coalesce(s.STORE, a.ST) and m.MOP = coalesce(s.MOP, a.MOP)
      where coalesce(s.BIZ_DATE, a.D, m.D) >= ''2025-04-01''::date)
    select j.TRANSDATE, j.STORE, coalesce(nullif(d.ST_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE, j.MOP,
           iff(j.TRANSDATE in (select D from ax_days), round(nvl(j.AX_AMT, 0), 2), null) as AX_AMT,
           round(j.MPOS_AMT, 2) as MPOS_AMT,
           -- spelled out, not via the AX_AMT alias: Snowflake resolves that name to j.AX_AMT (NULL on an
           -- MPOS-only MOP row), which blanked HW13''s Rs 21,922 of MPOS UPI on 16-Oct
           iff(j.TRANSDATE in (select D from ax_days), round(nvl(j.AX_AMT, 0) + j.MPOS_AMT, 2), null) as TILL_AMT,
           round(j.SAP_AMT, 2) as SAP_AMT,
           round(TILL_AMT - j.SAP_AMT, 2) as AX_VS_SAP,
           round(abs(AX_VS_SAP), 2) as ABS_GAP,
           case when TILL_AMT is null then ''NO TILL BASIS'' when abs(AX_VS_SAP) >= 10 then ''GAP'' else ''MATCHED'' end as GAP_FLAG,
           to_char(max(j.LOADED_AT) over (), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED
    from j
    left join V2RETAIL.GOLD.MIS_GAP_STORE_DAY d on d.BIZ_DATE = j.TRANSDATE and d.STORE = j.STORE
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = j.STORE
    order by TRANSDATE, STORE, MOP;

  -- ST-WISE MOP-WISE (finance''s 1.5 report, "FINAL FORMAT"): every store-day x CASH / CARD / UPI / CN,
  -- AX-MOP (Axapta + MPOS tender) against SAP-MOP, with SALES AMT (gross, loyalty included) and NO OF QTY
  -- once per store-day, on the CASH line, so a total over many rows never double-counts them.
  create or replace table V2RETAIL.GOLD.MIS_GAP_ST_MOP__STG as
    with g as (select column1 as MOP_GROUP, column2 as MOP_SEQ from values (''CASH'', 1), (''CARD'', 2), (''UPI'', 3), (''CN'', 4)),
    sd as (select x.TRANSDATE, x.STORE, x.ST_NAME, x.ZONE, x.REGION, x.CLUSTER, x.STATE,
                  x.TILL_TOTAL + x.AX_LOYALTY as SALES_AMT, nvl(a.AX_QTY, 0) + nvl(mp.MPOS_QTY, 0) as NO_OF_QTY, x.LAST_REFRESHED
           from V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP__STG x
           left join V2RETAIL.GOLD.MIS_AX_TMP a on a.D = x.TRANSDATE and a.ST = x.STORE
           left join V2RETAIL.GOLD.MIS_MPOS_TMP mp on mp.D = x.TRANSDATE and mp.ST = x.STORE),
    mw as (select TRANSDATE, STORE,
                  case when MOP = ''CASH'' then ''CASH'' when MOP = ''CN'' then ''CN'' when MOP like ''%CARD%'' then ''CARD''
                       when MOP like ''%UPI%'' then ''UPI'' else ''CASH'' end as MOP_GROUP,
                  sum(TILL_AMT) as AX_MOP, sum(SAP_AMT) as SAP_MOP, count(TILL_AMT) as AX_ROWS
           from V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG group by 1, 2, 3),
    axd as (select distinct TRANSDATE from V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG where TILL_AMT is not null)
    select sd.TRANSDATE, sd.STORE, sd.ST_NAME, sd.ZONE, sd.REGION, sd.CLUSTER, sd.STATE, g.MOP_GROUP as MOP, g.MOP_SEQ,
           iff(sd.TRANSDATE in (select TRANSDATE from axd), round(nvl(mw.AX_MOP, 0), 2), null) as AX_MOP,
           round(nvl(mw.SAP_MOP, 0), 2) as SAP_MOP,
           round(AX_MOP - SAP_MOP, 2) as DIFF,
           round(abs(DIFF), 2) as ABS_DIFF,
           case when AX_MOP is null then ''NO TILL BASIS'' when abs(DIFF) >= 10 then ''GAP'' else ''MATCHED'' end as GAP_FLAG,
           iff(g.MOP_SEQ = 1, round(sd.SALES_AMT, 2), null) as SALES_AMT,
           iff(g.MOP_SEQ = 1, sd.NO_OF_QTY, null) as NO_OF_QTY,
           sd.LAST_REFRESHED
    from sd cross join g
    left join mw on mw.TRANSDATE = sd.TRANSDATE and mw.STORE = sd.STORE and mw.MOP_GROUP = g.MOP_GROUP
    order by TRANSDATE, STORE, MOP_SEQ;

  -- CASHIER-WISE CASH (finance''s 1.2 report): read-only copy of Amit Mishra''s MIS_REPORTS.CASHIER_CASH_RPT
  -- (his 00:55 IST job: SAP cash journal FBCJ / TCJ_DOCUMENTS per counter -> float H_PAYMENTS, paid H_RECEIPTS;
  -- cash sale from the Axapta copy). Not our table, so it is only read. We add the cashier name (HRMS),
  -- finance''s short store name, the hierarchy and a GAP flag. SH_EX = PAYABLE - PAID (> 0 = cashier short).
  create or replace table V2RETAIL.GOLD.MIS_GAP_CASHIER__STG as
    with emp as (
      select upper(trim("Ecode")) as EC, "FULL NAME" as NM
      from V2RETAIL.BRONZE.HRMS_EMP_MASTER where nvl(trim("Ecode"), '''') <> ''''
      qualify row_number() over (partition by upper(trim("Ecode"))
        order by iff(nvl("IsDeleted", false), 1, 0), iff(nvl("IsActive", false), 0, 1),
                 "UpdatedOn" desc nulls last, "EmployeeId" desc) = 1),
    nm as (select STORE as SC, ST_NAME from V2RETAIL.GOLD.MIS_GAP_STORE_DAY where nullif(ST_NAME, '''') is not null
           qualify row_number() over (partition by STORE order by BIZ_DATE desc) = 1),
    -- his procedure starts from cash SALES, so a till that got a float and returned cash but sold nothing
    -- for cash never appears (186 tills on 30-Sep, e.g. HB2603 1,517 out / 1,500 back). Add those from his
    -- counter-float table. Till codes upper-cased (hk0410 / ho2704 arrive in lower case).
    -- bills per till from the Axapta copy (2026-10-21): his table only lists tills with a cash sale, so a till
    -- that billed only UPI / card had no row or 0 bills; finance''s "CASH SALES NOT POSTED" report lists them
    tb as (
      select to_timestamp_ntz(p.TRANSDATE, 9)::date as D, upper(trim(p.STORE)) as ST, upper(trim(p.TERMINAL)) as TLT,
             count(distinct p.TRANSACTIONID) as BILLS
      from V2RETAIL.CRM_BRONZE.AXAPTA_PAYMENTTRANS p
      join V2RETAIL.CRM_BRONZE.AXAPTA_BILL_WISE_DATA b on b.TRANSACTIONID = p.TRANSACTIONID
      where to_timestamp_ntz(p.TRANSDATE, 9)::date >= ''2026-07-01''::date
        and b.ENTRYSTATUS = 0 and p.TRANSACTIONSTATUS = 0 and nullif(trim(p.TERMINAL), '''') is not null
      group by 1, 2, 3),
    c as (
      -- float / paid re-read from his counter table case-insensitively: his own join is case-sensitive, so a
      -- till stored in lower case (hk0410, ho2704) gets float 0 and no paid
      select x.BIZ_DATE, upper(trim(x.STORE)) as STORE, x.STORE_NAME, upper(trim(x.TLT_NO)) as TLT_NO, x.C_CD, x.C_NM,
             x.NO_OF_BILLS, coalesce(fx.FLOAT_AMT, x.FLOAT_REC) as FLOAT_REC, x.CASH_SALE,
             coalesce(fx.FLOAT_AMT, x.FLOAT_REC, 0) + nvl(x.CASH_SALE, 0) as PAYABLE,
             coalesce(fx.PAID_AMT, x.PAID) as PAID,
             iff(coalesce(fx.PAID_AMT, x.PAID) is null, null,
                 coalesce(fx.FLOAT_AMT, x.FLOAT_REC, 0) + nvl(x.CASH_SALE, 0) - coalesce(fx.PAID_AMT, x.PAID)) as SH_EX,
             x.GENERATED_AT
      from V2RETAIL.MIS_REPORTS.CASHIER_CASH_RPT x
      left join (select BIZ_DATE, upper(trim(COUNTER)) as CTR, sum(FLOAT_AMT) as FLOAT_AMT, sum(PAID_AMT) as PAID_AMT
                 from V2RETAIL.MIS_REPORTS.FBCJ_COUNTER_FLOAT group by 1, 2) fx
        on fx.BIZ_DATE = x.BIZ_DATE and fx.CTR = upper(trim(x.TLT_NO))
      union all
      select f.BIZ_DATE, upper(trim(f.PLANT)), null, upper(trim(f.COUNTER)), f.CASHIER_CODE, null,
             nvl(tb.BILLS, 0), nvl(f.FLOAT_AMT, 0), 0, nvl(f.FLOAT_AMT, 0), f.PAID_AMT, nvl(f.FLOAT_AMT, 0) - f.PAID_AMT, f.LOADED_AT
      from V2RETAIL.MIS_REPORTS.FBCJ_COUNTER_FLOAT f
      left join tb on tb.D = f.BIZ_DATE and tb.TLT = upper(trim(f.COUNTER))
      where not exists (select 1 from V2RETAIL.MIS_REPORTS.CASHIER_CASH_RPT x
                        where x.BIZ_DATE = f.BIZ_DATE and upper(trim(x.TLT_NO)) = upper(trim(f.COUNTER)))
      -- (tills that billed only UPI / card and never had a float are left out: ~700/day, not cashiers)
      )
    select c.BIZ_DATE as TRANSDATE, upper(trim(c.STORE)) as STORE,
           coalesce(nm.ST_NAME, nullif(c.STORE_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE,
           c.TLT_NO, c.C_CD, trim(coalesce(nullif(c.C_NM, ''''), e.NM)) as C_NM,
           c.NO_OF_BILLS, c.FLOAT_REC, c.CASH_SALE, c.PAYABLE, c.PAID, c.SH_EX,
           abs(c.SH_EX) as ABS_SH_EX,
           case when c.PAID is null then ''NOT DECLARED'' when c.SH_EX >= 1 then ''SHORT''
                when c.SH_EX <= -1 then ''EXCESS'' else ''MATCHED'' end as GAP_FLAG,
           iff(c.PAID is null or abs(c.SH_EX) >= 1, ''GAP'', ''MATCHED'') as GAP,
           to_char(convert_timezone(''America/Los_Angeles'', ''Asia/Kolkata'', max(c.GENERATED_AT) over ()), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED
    from c
    left join emp e on e.EC = upper(trim(c.C_CD))
    left join nm on nm.SC = upper(trim(c.STORE))
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = upper(trim(c.STORE))
    where c.BIZ_DATE >= ''2025-04-01''::date
    order by TRANSDATE, STORE, TLT_NO;

  -- 04 ARTICLE-WISE (its Axapta side already comes from the Snowflake view)
  create or replace table V2RETAIL.GOLD.MIS_GAP_ARTICLE_WISE__STG as
    select t.BIZ_DATE as TRANSDATE, t.STORE, coalesce(nullif(t.ST_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE,
           t.AX_QTY, t.AX_VALUE, t.SAP_QTY, t.SAP_VALUE,
           t.AX_QTY - t.SAP_QTY as QTY_DIFF, t.AX_VALUE - t.SAP_VALUE as VALUE_DIFF_INCL_REPRICING,
           t.ARTICLE_LINES, t.LOYALTY_QTY, t.LOYALTY_VALUE,
           to_char(max(t.LOADED_AT) over (), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED
    from V2RETAIL.GOLD.MIS_ARTICLE_STORE_DAY t
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = t.STORE
    where t.BIZ_DATE >= ''2025-04-01''::date
    order by TRANSDATE, STORE;

  create or replace table V2RETAIL.GOLD.MIS_GAP_ARTICLE_DIFF__STG as
    select t.BIZ_DATE as TRANSDATE, t.STORE, coalesce(nullif(s.ST_NAME, ''''), h.STORE_NAME) as ST_NAME,
           h.ZONE, h.REGION, h.CLUSTER, h.STATE,
           t.MATNR, t.BARCODE, t.STREAM, t.AX_QTY, t.SAP_QTY, t.QTY_DIFF, t.AX_VALUE, t.SAP_VALUE,
           t.VALUE_DIFF as VALUE_DIFF_INCL_REPRICING, t.STATUS,
           to_char(max(t.LOADED_AT) over (), ''DD-Mon-YYYY HH24:MI'') || '' IST'' as LAST_REFRESHED
    from V2RETAIL.GOLD.MIS_ARTICLE_GAP t
    left join V2RETAIL.GOLD.MIS_ARTICLE_STORE_DAY s on s.BIZ_DATE = t.BIZ_DATE and s.STORE = t.STORE
    left join V2RETAIL.GOLD.MIS_HIER_TMP h on h.SC = t.STORE
    where t.BIZ_DATE >= ''2025-04-01''::date
    order by TRANSDATE, STORE, MATNR;

  select count(*) into :n1 from V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP__STG;
  select count(*) into :n2 from V2RETAIL.GOLD.MIS_GAP_MOP_VS_SAP__STG;
  select count(*) into :n3 from V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG;
  select count(*) into :n4 from V2RETAIL.GOLD.MIS_GAP_ARTICLE_WISE__STG;
  select count(*) into :n5 from V2RETAIL.GOLD.MIS_GAP_ARTICLE_DIFF__STG;
  select count(*) into :n6 from V2RETAIL.GOLD.MIS_GAP_ST_MOP__STG;
  select count(*) into :n7 from V2RETAIL.GOLD.MIS_GAP_CASHIER__STG;
  if (n1 = 0 or n2 = 0 or n3 = 0 or n4 = 0 or n5 = 0 or n6 = 0) then
    raise empty_result;
  end if;

  alter table V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP swap with V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP__STG;
  alter table V2RETAIL.GOLD.MIS_GAP_MOP_VS_SAP    swap with V2RETAIL.GOLD.MIS_GAP_MOP_VS_SAP__STG;
  alter table V2RETAIL.GOLD.MIS_GAP_MOP_WISE      swap with V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG;
  alter table V2RETAIL.GOLD.MIS_GAP_ARTICLE_WISE  swap with V2RETAIL.GOLD.MIS_GAP_ARTICLE_WISE__STG;
  alter table V2RETAIL.GOLD.MIS_GAP_ARTICLE_DIFF  swap with V2RETAIL.GOLD.MIS_GAP_ARTICLE_DIFF__STG;
  create table if not exists V2RETAIL.GOLD.MIS_GAP_ST_MOP like V2RETAIL.GOLD.MIS_GAP_ST_MOP__STG;
  alter table V2RETAIL.GOLD.MIS_GAP_ST_MOP swap with V2RETAIL.GOLD.MIS_GAP_ST_MOP__STG;
  -- the cashier copy depends on someone else''s table: an empty read keeps yesterday''s copy and never blocks the rest
  if (n7 > 0) then
    create table if not exists V2RETAIL.GOLD.MIS_GAP_CASHIER like V2RETAIL.GOLD.MIS_GAP_CASHIER__STG;
    alter table V2RETAIL.GOLD.MIS_GAP_CASHIER swap with V2RETAIL.GOLD.MIS_GAP_CASHIER__STG;
  end if;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_MOP_VS_SAP__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_MOP_WISE__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_ARTICLE_WISE__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_ARTICLE_DIFF__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_ST_MOP__STG;
  drop table if exists V2RETAIL.GOLD.MIS_GAP_CASHIER__STG;

  delete from V2RETAIL.GOLD.MIS_GAP_STORE_DAY     where BIZ_DATE < ''2025-04-01''::date;
  delete from V2RETAIL.GOLD.MIS_GAP_STORE_DAY_MOP where BIZ_DATE < ''2025-04-01''::date;
  delete from V2RETAIL.GOLD.MIS_ARTICLE_STORE_DAY where BIZ_DATE < ''2025-04-01''::date;
  delete from V2RETAIL.GOLD.MIS_ARTICLE_GAP       where BIZ_DATE < ''2025-04-01''::date;

  return ''MIS GAP: '' || n1 || '' / '' || n2 || '' / '' || n3 || '' / '' || n4 || '' / '' || n5 || '' / '' || n6 || '' / cashier '' || n7 || '' rows'';
end;
';;

create or replace view V2RETAIL.PULSE.V_MIS_AXAPTA_VS_SAP(
	TRANSDATE,
	STORE,
	ST_NAME,
	ZONE,
	REGION,
	CLUSTER,
	STATE,
	AXAPTA,
	MPOS,
	TILL_TOTAL,
	MPOS_GAP,
	SAP,
	AX_VS_SAP,
	AX_LOYALTY,
	SAP_LOYALTY,
	DIFF_LOYALTY,
	AXAPTA_MTD,
	SAP_MTD,
	AX_VS_SAP_MTD,
	MPOS_MTD,
	TILL_TOTAL_MTD,
	GAP_FLAG_MTD,
	ABS_GAP,
	GAP_STORE_DAY,
	GAP_FLAG,
	GAP_LINES,
	SAP_SOURCE,
	GAP_TYPE,
	LAST_REFRESHED,
	CLUSTER_HEAD,
	POS_GAP,
	NEG_GAP,
	GAP_100,
	AX_LOYALTY_MTD,
	SAP_LOYALTY_MTD,
	DIFF_LOYALTY_MTD
) copy grants as
  select g.* exclude (AX_LOYALTY_MTD, SAP_LOYALTY_MTD, DIFF_LOYALTY_MTD), h.CLUSTER_HEAD, round(greatest(nvl(g.AX_VS_SAP, 0), 0), 2) as POS_GAP, round(least(nvl(g.AX_VS_SAP, 0), 0), 2) as NEG_GAP,
         case when nvl(g.AX_VS_SAP, 0) >= 100 then 'POSITIVE GAP (>= 100)' when nvl(g.AX_VS_SAP, 0) <= -100 then 'NEGATIVE GAP (<= -100)'
              when abs(nvl(g.AX_VS_SAP, 0)) >= 1 then 'SMALL GAP (< 100)' else 'MATCHED' end as GAP_100,
         g.AX_LOYALTY_MTD, g.SAP_LOYALTY_MTD, g.DIFF_LOYALTY_MTD
  from V2RETAIL.GOLD.MIS_GAP_AXAPTA_VS_SAP g left join V2RETAIL.PULSE.V_MIS_STORE_HIER h on h.SC = g.STORE;
