-- VENDOR GAP REPORT (Finance, Dhyanu, 30-Dec-2026): ten vendor gaps in one table, one V2Pulse report with a tab per gap.
-- User: "WE WILL MAKE ONE GAP REPORT IN WHICH THESE ALL WILL BE THE TABS"; "grc is migo, exclude financiers".
-- Run as DHYANU_SVC / PROGRAMMER_DEV_ROLE:  python run_sql.py fin_vendor_gap.sql [--call]
-- Statements are separated by a double semicolon (the procedure body uses single ones). Idempotent: safe to re-run.
--
-- One row per gap item; GAP_NO / GAP_TYPE say which tab it belongs to, GAP_VALUE is the amount of the gap.
-- Financier (bill discounting) vendors are left out of every tab: M1 203083, Kredx 203374 / 203954, ABCL 203907,
-- Ujjivan 204030, SMFG 204172. Vendor PO types: ZMNB merchandise, ZMNT trading, ZSER service, ZSUB subcontract, ZSFB.
-- GRC = the SAP goods receipt (MIGO, EKBE VGABE 1); PI = the SAP invoice (MIRO, EKBE VGABE 2).
-- PI_NO (30-Dec-2026): the MIRO invoice no (51...). RE bills: creditors MIRO_NO (tabs 04 / 06 / 07 / 10), BKPF.AWKEY
-- (tab 08); a KA tagged to one RE: that RE's PI (CREDITORS_KA_SOURCE.SRC_MIRO); tab 02 PART PI and tab 05: the PI
-- documents on the GRC / PO (EKBE); tab 03 as before. Tabs 01 and 09 have none.
--  01 PO VS GRC PENDING          open PO lines (not deleted, delivery not completed) with PO qty above the net GRC qty,
--                                one row per PO (item numbers compared without leading zeros: EKPO 00010, EKET /
--                                EKBE 10); DELIVERY_DATE = latest schedule date of the pending lines (EKET),
--                                AGE = days past it (negative = not due yet). GAP = pending qty x PO net price.
--  02 GRC VS PI PENDING          GOLD.FIN_GRC_PI_PENDING (the GRC DONE BUT PI PENDING report), one row per GRC line.
--  03 GRC VS PI VALUE MISMATCH   GRCs since 01-Apr-2025, per PO + GRC, invoiced qty equal to or above the GRC qty and
--                                PI value off the GRC value by more than Rs 10 and more than 1 pct.
--  04 VENDOR ADVANCE OUTSTANDING open advances in the creditors report (ADVANCE above 0); AGE = days since posting.
--  05 ADVANCE VS GRC ADJUSTMENT  open advance whose PO (creditors PO_NO) already has a GRC: the advance is not adjusted.
--  06 PAYMENT TAGGED VS UNTAGGED open advances with the creditors tag status; GAP = untagged advance.
--  07 TDS PENDING / MISMATCH     open RE / KR bills: TDS on the bill (BSIK QBSHB on base QSSHB) against the vendor TDS set-up (BRONZE.LFBW subject
--                                types + TDS_CODE_SNAPSHOT rates). Open bills only (no per-invoice TDS history in
--                                Snowflake). Bills whose rate matches a set-up rate are not listed.
--  08 DUPLICATE PI / INVOICE     bills in the creditors report (open, unpaid) that have another copy: vendor bills
--                                (RE / KR / RF, credit side) since 01-Apr-2025 with the same vendor, reference and
--                                amount in one fiscal year, after reversals of the same amount (RE / KR / RF / XK / KG /
--                                SA debit side). Only the creditors report copies are listed (user, 30-Dec-2026); the
--                                other copies are counted in DUP_COUNT / REMARKS. GAP = amount, except the first open
--                                copy when no other copy is paid yet (one of the copies is due).
--                                Also: same vendor, reference and FY with amounts within Rs 10 (bills of Rs 500 and above),
--                                status LIKELY DUPLICATE (SAME REF, AMOUNT WITHIN RS 10).
--  09 VENDOR LEDGER VS CREDITORS SAP vendor balance on the creditors snapshot date (BSIK + BSAK cleared after it)
--                                against the creditors report net, per vendor, numeric vendor codes, difference > Rs 1.
--  10 OVERDUE VENDOR PAYMENT     payable bills past the due date in the creditors report (holds left out);
--                                GAP_STATUS = creditors OD group, AGE = days overdue.

create table if not exists V2RETAIL.GOLD.FIN_VENDOR_GAP (
  SNAP_DATE DATE, GAP_NO NUMBER(2,0), GAP_TYPE VARCHAR, GAP_STATUS VARCHAR,
  VENDOR_CODE VARCHAR, VENDOR_NAME VARCHAR, DIVISION VARCHAR, SUB_DIVISION VARCHAR, MAJ_CAT VARCHAR,
  PO_NO VARCHAR, PO_TYPE VARCHAR, PO_DATE DATE, DELIVERY_DATE DATE,
  GRC_NO VARCHAR, GRC_DATE DATE, PI_NO VARCHAR, PI_DATE DATE,
  DOC_TYPE VARCHAR, DOC_NO VARCHAR, FISC_YEAR VARCHAR, POSTING_DATE DATE, DUE_DATE DATE, VENDOR_INV_NO VARCHAR,
  AGE_DAYS NUMBER(9,0), AGE_GROUP VARCHAR,
  PO_QTY NUMBER(20,3), GRC_QTY NUMBER(20,3), PI_QTY NUMBER(20,3), PENDING_QTY NUMBER(20,3),
  PO_VALUE NUMBER(20,2), GRC_VALUE NUMBER(20,2), PI_VALUE NUMBER(20,2),
  ADVANCE NUMBER(20,2), TAGGED_ADV NUMBER(20,2), UNTAGGED_ADV NUMBER(20,2), PAYABLE NUMBER(20,2),
  TDS_BASE NUMBER(20,2), TDS_BOOKED NUMBER(20,2), TDS_PCT NUMBER(9,3), TDS_SETUP VARCHAR, TDS_EXPECTED NUMBER(20,2),
  SAP_BALANCE NUMBER(20,2), REPORT_BALANCE NUMBER(20,2), SAP_SPECIAL_GL NUMBER(20,2),
  DUP_REF VARCHAR, DUP_COUNT NUMBER(9,0), DUP_SEQ NUMBER(9,0), CLEARED_BY VARCHAR,
  GAP_VALUE NUMBER(20,2), REMARKS VARCHAR, LAST_REFRESHED VARCHAR,
  ADV_AGE_0_30 NUMBER(20,2), ADV_AGE_31_60 NUMBER(20,2), ADV_AGE_61_120 NUMBER(20,2), ADV_AGE_121_180 NUMBER(20,2),
  ADV_AGE_181_365 NUMBER(20,2), ADV_AGE_366_730 NUMBER(20,2), ADV_AGE_OVER_730 NUMBER(20,2),
  VND_PAYABLE NUMBER(20,2), VND_NET_CREDITORS NUMBER(20,2));;
-- 30-Dec-2026: advance ageing buckets (as the creditors ADVANCE AGEING page), for tabs 04 / 05 / 06; added to the end.
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_0_30 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_31_60 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_61_120 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_121_180 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_181_365 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_366_730 NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists ADV_AGE_OVER_730 NUMBER(20,2);;
-- 30-Dec-2026: the vendor's creditors report PAYABLE and NET_CREDITORS (= ADVANCE - PAYABLE) on tabs 04 / 05 / 06, on the
-- first row of each vendor in the tab only (0 on the others), so the totals add up once per vendor.
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists VND_PAYABLE NUMBER(20,2);;
alter table V2RETAIL.GOLD.FIN_VENDOR_GAP add column if not exists VND_NET_CREDITORS NUMBER(20,2);;

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_FIN_VENDOR_GAP()
returns varchar
language sql
execute as owner
as
$$
declare
  ts varchar;
  snap date;
  sap_on date;
  res varchar;
begin
  ts := to_char(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-Mon-YYYY HH24:MI') || ' IST';
  -- creditors report snapshot (open items as of this date) and the SAP bronze date (loaded nightly up to yesterday)
  select max(SNAP_DATE) into :snap from V2RETAIL.GOLD.CREDITORS_OPEN_ITEM;
  sap_on := dateadd(day, -1, convert_timezone('Asia/Kolkata', current_timestamp())::date);

  create or replace temporary table TMP_VG like V2RETAIL.GOLD.FIN_VENDOR_GAP;
  create or replace temporary table TMP_VG_FIN (V varchar) as
    select column1 from values ('203083'), ('203374'), ('203954'), ('203907'), ('204030'), ('204172');
  create or replace temporary table TMP_VG_LF as
    select ltrim(LIFNR, '0') as VND, max(NAME1) as NAME1 from V2RETAIL.BRONZE.LFA1 group by 1;
  -- PI_X = the PI (MIRO invoice no, 51...) of an RE bill; for a KA tagged to one RE, that RE's PI (CREDITORS_KA_SOURCE).
  -- Other documents (KR, SA, ZP, ...) have no PI: the creditors MIRO_NO is their own document number.
  create or replace temporary table TMP_VG_CR as
    select c.*, iff(c.DOC_TYPE = 'RE', nullif(trim(c.MIRO_NO), ''), ks.SRC_MIRO) as PI_X
    from V2RETAIL.PULSE.V_FIN_CREDITORS c
    left join (select ltrim(VENDOR, '0') as VND, KA_DOC, KA_YEAR, SRC_MIRO from V2RETAIL.GOLD.CREDITORS_KA_SOURCE
               where RE_COUNT = 1 and nullif(trim(SRC_MIRO), '') is not null) ks
      on c.DOC_TYPE = 'KA' and ks.VND = ltrim(c.VENDOR, '0') and ks.KA_DOC = c.DOC_NO and ks.KA_YEAR = c.FISC_YEAR
    where c.SNAP_DATE = :snap and ltrim(c.VENDOR, '0') not in (select V from TMP_VG_FIN);
  create or replace temporary table TMP_VG_VSUM as   -- whole vendor in the creditors report
    select ltrim(VENDOR, '0') as VND, round(sum(PAYABLE), 2) as VP, round(sum(NET_CREDITORS), 2) as VNC
    from TMP_VG_CR group by 1;
  create or replace temporary table TMP_VG_VDIV as
    select ltrim(VENDOR, '0') as VND, mode(DIVISION) as DIVISION, mode(SUB_DIVISION) as SUB_DIVISION
    from TMP_VG_CR group by 1;
  create or replace temporary table TMP_VG_ART as
    select VAR_ARTICLE, max(DIV) as DIV, max(SUB_DIV) as SUB_DIV, max(MAJ_CAT) as MAJ_CAT
    from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER group by 1;

  -- 01 PO VS GRC PENDING ------------------------------------------------------------------------------------------
  create or replace temporary table TMP_VG_PO as
    select EBELN, BSART, ltrim(LIFNR, '0') as VND, coalesce(try_to_date(left(BEDAT, 10), 'YYYY-MM-DD'), try_to_date(BEDAT, 'YYYYMMDD')) as PODT
    from V2RETAIL.BRONZE.EKKO
    where BSART in ('ZMNB', 'ZMNT', 'ZSER', 'ZSUB', 'ZSFB') and coalesce(LOEKZ, '') = ''
      and ltrim(LIFNR, '0') not in (select V from TMP_VG_FIN);
  create or replace temporary table TMP_VG_POI as
    with i as (
      select EBELN, ltrim(to_varchar(EBELP), '0') as EBELP, max(MATNR) as MATNR, max(MENGE) as MENGE, max(NETPR) as NETPR,
             max(PEINH) as PEINH, max(coalesce(LOEKZ, '')) as LOEKZ, max(coalesce(ELIKZ, '')) as ELIKZ
      from V2RETAIL.BRONZE.EKPO where EBELN in (select EBELN from TMP_VG_PO) group by 1, 2),
    g as (
      select EBELN, ltrim(to_varchar(EBELP), '0') as EBELP, sum(iff(SHKZG = 'S', 1, -1) * MENGE) as GRQ,
             sum(iff(SHKZG = 'S', 1, -1) * DMBTR) as GRV
      from V2RETAIL.BRONZE.EKBE where VGABE = '1' and EBELN in (select EBELN from TMP_VG_PO) group by 1, 2),
    s as (
      select EBELN, ltrim(to_varchar(EBELP), '0') as EBELP,
             max(coalesce(try_to_date(left(EINDT, 10), 'YYYY-MM-DD'), try_to_date(EINDT, 'YYYYMMDD'))) as EINDT
      from V2RETAIL.BRONZE.EKET where EBELN in (select EBELN from TMP_VG_PO) group by 1, 2)
    select i.EBELN, i.EBELP, nullif(trim(i.MATNR), '') as MATNR, i.MENGE, coalesce(g.GRQ, 0) as GRQ, coalesce(g.GRV, 0) as GRV,
           i.MENGE - coalesce(g.GRQ, 0) as PENQ, i.NETPR / nullif(i.PEINH, 0) as PRICE, s.EINDT
    from i left join g on g.EBELN = i.EBELN and g.EBELP = i.EBELP left join s on s.EBELN = i.EBELN and s.EBELP = i.EBELP
    where i.LOEKZ = '' and i.ELIKZ <> 'X' and i.MENGE - coalesce(g.GRQ, 0) > 0.0005;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION, MAJ_CAT,
                      PO_NO, PO_TYPE, PO_DATE, DELIVERY_DATE, AGE_DAYS, PO_QTY, GRC_QTY, PENDING_QTY, PO_VALUE, GRC_VALUE,
                      GAP_VALUE, REMARKS)
    select :sap_on, 1, '01 PO VS GRC PENDING',
           iff(sum(i.GRQ) > 0.0005, 'PART GRC', 'NO GRC') ||
             case when max(i.EINDT) is null then ' - NO DELIVERY DATE'
                  when max(i.EINDT) < :sap_on then ' - DELIVERY DATE PASSED' else ' - NOT DUE YET' end,
           p.VND, lf.NAME1, coalesce(mode(a.DIV), 'NA'), coalesce(mode(a.SUB_DIV), 'NA'), coalesce(mode(a.MAJ_CAT), 'NA'),
           p.EBELN, p.BSART, p.PODT, max(i.EINDT), datediff(day, max(i.EINDT), :sap_on),
           round(sum(i.MENGE), 3), round(sum(i.GRQ), 3), round(sum(i.PENQ), 3),
           round(sum(i.MENGE * coalesce(i.PRICE, 0)), 2), round(sum(i.GRV), 2), round(sum(i.PENQ * coalesce(i.PRICE, 0)), 2),
           count(*) || ' pending line(s)'
    from TMP_VG_POI i join TMP_VG_PO p on p.EBELN = i.EBELN
    left join TMP_VG_ART a on a.VAR_ARTICLE = i.MATNR
    left join TMP_VG_LF lf on lf.VND = p.VND
    group by p.VND, lf.NAME1, p.EBELN, p.BSART, p.PODT;

  -- 02 GRC VS PI PENDING ------------------------------------------------------------------------------------------
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION, MAJ_CAT,
                      PO_NO, PO_TYPE, GRC_NO, GRC_DATE, PI_NO, VENDOR_INV_NO, AGE_DAYS, GRC_QTY, GRC_VALUE, PI_QTY, PI_VALUE,
                      PENDING_QTY, GAP_VALUE, REMARKS)
    with pi as (   -- PART PI: the PI documents and value already booked against the GRC line (EKBE invoice rows point
                   -- to it via LFBNR; item numbers compared without leading zeros)
      select EBELN, ltrim(to_varchar(EBELP), '0') as ITEM, LFBNR, LFGJA,
             left(listagg(distinct BELNR, ', ') within group (order by BELNR), 120) as PIS,
             round(sum(iff(SHKZG = 'S', 1, -1) * DMBTR), 2) as PIV
      from V2RETAIL.BRONZE.EKBE
      where VGABE = '2' and EBELN in (select PO_NO from V2RETAIL.GOLD.FIN_GRC_PI_PENDING where PI_STATUS = 'PART PI')
      group by 1, 2, 3, 4)
    select :sap_on, 2, '02 GRC VS PI PENDING', g.PI_STATUS, g.VENDOR_CODE, g.VENDOR_NAME, g.DIV, g.SUB_DIV, g.MAJ_CAT,
           g.PO_NO, left(g.PO_TYPE, 4), g.GRC_NO, g.GRC_DATE, pi.PIS, g.INV_NO, g.DAYS_PENDING, g.GRC_QTY, g.GRC_VAL,
           g.PI_QTY, coalesce(pi.PIV, 0), g.PENDING_QTY, g.PENDING_VAL,
           'GRC item ' || g.GRC_ITEM || ', site ' || coalesce(g.SITE, '')
    from V2RETAIL.GOLD.FIN_GRC_PI_PENDING g
    left join pi on g.PI_STATUS = 'PART PI' and pi.EBELN = g.PO_NO and pi.ITEM = ltrim(g.PO_ITEM, '0')
                and pi.LFBNR = g.GRC_NO and pi.LFGJA = g.GRC_YEAR
    where g.VENDOR_CODE not in (select V from TMP_VG_FIN);

  -- 03 GRC VS PI VALUE MISMATCH -----------------------------------------------------------------------------------
  create or replace temporary table TMP_VG_GI as
    with e as (
      select e.EBELN, e.LFGJA, e.LFBNR, e.VGABE, e.BELNR, iff(e.SHKZG = 'S', 1, -1) as SG, e.MENGE, e.DMBTR,
             try_to_date(left(e.BUDAT, 10)) as BUDAT, nullif(trim(e.MATNR), '') as MATNR, nullif(trim(e.XBLNR), '') as XBLNR,
             p.BSART, p.VND, p.PODT
      from V2RETAIL.BRONZE.EKBE e
      join (select EBELN, BSART, ltrim(LIFNR, '0') as VND, coalesce(try_to_date(left(BEDAT, 10), 'YYYY-MM-DD'), try_to_date(BEDAT, 'YYYYMMDD')) as PODT from V2RETAIL.BRONZE.EKKO
            where BSART in ('ZMNB', 'ZMNT', 'ZSER', 'ZSUB', 'ZSFB')
              and ltrim(LIFNR, '0') not in (select V from TMP_VG_FIN)) p on p.EBELN = e.EBELN
      where e.VGABE in ('1', '2'))
    select BSART, VND, PODT, EBELN, LFBNR as GRC_NO, LFGJA as GRC_YEAR,
           min(iff(VGABE = '1', BUDAT, null)) as GRC_DATE, max(iff(VGABE = '2', BUDAT, null)) as PI_DATE,
           max(iff(VGABE = '2', BELNR, null)) as PI_NO, count(distinct iff(VGABE = '2', BELNR, null)) as PI_DOCS,
           max(iff(VGABE = '1', XBLNR, null)) as INV_NO, max(MATNR) as MATNR,
           sum(iff(VGABE = '1', SG * MENGE, 0)) as GRQ, sum(iff(VGABE = '2', SG * MENGE, 0)) as PIQ,
           sum(iff(VGABE = '1', SG * DMBTR, 0)) as GRV, sum(iff(VGABE = '2', SG * DMBTR, 0)) as PIV
    from e group by 1, 2, 3, 4, 5, 6
    having min(iff(VGABE = '1', BUDAT, null)) >= '2025-04-01';
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION, MAJ_CAT,
                      PO_NO, PO_TYPE, PO_DATE, GRC_NO, GRC_DATE, PI_NO, PI_DATE, VENDOR_INV_NO, AGE_DAYS,
                      GRC_QTY, PI_QTY, GRC_VALUE, PI_VALUE, GAP_VALUE, REMARKS)
    select :sap_on, 3, '03 GRC VS PI VALUE MISMATCH',
           case when g.PIQ > g.GRQ + 0.0005 then 'PI QTY MORE THAN GRC QTY'
                when g.PIV > g.GRV then 'PI VALUE MORE THAN GRC VALUE' else 'PI VALUE LESS THAN GRC VALUE' end,
           g.VND, lf.NAME1, coalesce(a.DIV, 'NA'), coalesce(a.SUB_DIV, 'NA'), coalesce(a.MAJ_CAT, 'NA'), g.EBELN, g.BSART, g.PODT, g.GRC_NO, g.GRC_DATE, g.PI_NO, g.PI_DATE,
           g.INV_NO, datediff(day, g.PI_DATE, :sap_on), round(g.GRQ, 3), round(g.PIQ, 3), round(g.GRV, 2), round(g.PIV, 2),
           round(abs(g.PIV - g.GRV), 2), g.PI_DOCS || ' PI document(s); difference ' || to_varchar(round(g.PIV - g.GRV, 2))
    from TMP_VG_GI g
    left join TMP_VG_ART a on a.VAR_ARTICLE = g.MATNR
    left join TMP_VG_LF lf on lf.VND = g.VND
    where g.GRQ > 0.0005 and abs(g.PIV - g.GRV) > greatest(10, abs(g.GRV) * 0.01)
      and (g.PIQ > g.GRQ + 0.0005 or abs(g.PIQ - g.GRQ) <= 0.0005);

  -- 04 VENDOR ADVANCE OUTSTANDING ---------------------------------------------------------------------------------
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PO_NO, PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE, AGE_DAYS,
                      ADVANCE, TAGGED_ADV, UNTAGGED_ADV, GAP_VALUE, REMARKS, ADV_AGE_0_30, ADV_AGE_31_60, ADV_AGE_61_120, ADV_AGE_121_180, ADV_AGE_181_365, ADV_AGE_366_730, ADV_AGE_OVER_730, VND_PAYABLE, VND_NET_CREDITORS)
    select :snap, 4, '04 VENDOR ADVANCE OUTSTANDING', coalesce(nullif(ADV_TYPE, ''), 'UNCLASSIFIED'),
           ltrim(VENDOR, '0'), VENDOR_NAME, DIVISION, SUB_DIVISION, PO_NO, PI_X, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE,
           DAYS_SINCE_POSTING, ADVANCE, TAGGED_ADV, UNTAGGED_ADV, ADVANCE, LINE_TEXT, ADV_AGE_0_30, ADV_AGE_31_60, ADV_AGE_61_120, ADV_AGE_121_180, ADV_AGE_181_365, ADV_AGE_366_730, ADV_AGE_OVER_730,
           iff(row_number() over (partition by ltrim(VENDOR, '0') order by FISC_YEAR, DOC_NO) = 1, vs.VP, 0),
           iff(row_number() over (partition by ltrim(VENDOR, '0') order by FISC_YEAR, DOC_NO) = 1, vs.VNC, 0)
    from TMP_VG_CR left join TMP_VG_VSUM vs on vs.VND = ltrim(VENDOR, '0') where ADVANCE > 0;

  -- 05 ADVANCE VS GRC ADJUSTMENT PENDING --------------------------------------------------------------------------
  create or replace temporary table TMP_VG_PH as
    select EBELN, sum(iff(VGABE = '1', iff(SHKZG = 'S', 1, -1) * DMBTR, 0)) as GRV,
           sum(iff(VGABE = '2', iff(SHKZG = 'S', 1, -1) * DMBTR, 0)) as PIV,
           sum(iff(VGABE = '1', iff(SHKZG = 'S', 1, -1) * MENGE, 0)) as GRQ,
           max(iff(VGABE = '1', try_to_date(left(BUDAT, 10)), null)) as LAST_GR,
           max(iff(VGABE = '1', LFBNR, null)) as LAST_GRC,
           left(listagg(distinct iff(VGABE = '2', BELNR, null), ', ') within group (order by iff(VGABE = '2', BELNR, null)), 120) as PIS
    from V2RETAIL.BRONZE.EKBE
    where VGABE in ('1', '2') and EBELN in (select PO_NO from TMP_VG_CR where ADVANCE > 0 and PO_NO is not null)
    group by 1;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PO_NO, GRC_NO, GRC_DATE, PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, AGE_DAYS, GRC_QTY,
                      GRC_VALUE, PI_VALUE, ADVANCE, TAGGED_ADV, UNTAGGED_ADV, GAP_VALUE, REMARKS, ADV_AGE_0_30, ADV_AGE_31_60, ADV_AGE_61_120, ADV_AGE_121_180, ADV_AGE_181_365, ADV_AGE_366_730, ADV_AGE_OVER_730, VND_PAYABLE, VND_NET_CREDITORS)
    select :snap, 5, '05 ADVANCE VS GRC ADJUSTMENT PENDING',
           iff(h.PIV > 0, 'GRC + PI DONE, ADVANCE NOT ADJUSTED', 'GRC DONE, PI PENDING, ADVANCE NOT ADJUSTED'),
           ltrim(c.VENDOR, '0'), c.VENDOR_NAME, c.DIVISION, c.SUB_DIVISION, c.PO_NO, h.LAST_GRC, h.LAST_GR,
           nullif(h.PIS, ''), c.DOC_TYPE, c.DOC_NO, c.FISC_YEAR, c.POSTING_DATE, datediff(day, h.LAST_GR, :snap), round(h.GRQ, 3),
           round(h.GRV, 2), round(h.PIV, 2), c.ADVANCE, c.TAGGED_ADV, c.UNTAGGED_ADV, c.ADVANCE, c.LINE_TEXT,
           c.ADV_AGE_0_30, c.ADV_AGE_31_60, c.ADV_AGE_61_120, c.ADV_AGE_121_180, c.ADV_AGE_181_365, c.ADV_AGE_366_730, c.ADV_AGE_OVER_730,
           iff(row_number() over (partition by ltrim(c.VENDOR, '0') order by c.FISC_YEAR, c.DOC_NO) = 1, vs.VP, 0),
           iff(row_number() over (partition by ltrim(c.VENDOR, '0') order by c.FISC_YEAR, c.DOC_NO) = 1, vs.VNC, 0)
    from TMP_VG_CR c join TMP_VG_PH h on h.EBELN = c.PO_NO left join TMP_VG_VSUM vs on vs.VND = ltrim(c.VENDOR, '0')
    where c.ADVANCE > 0 and h.GRV > 0;

  -- 06 PAYMENT TAGGED VS UNTAGGED ---------------------------------------------------------------------------------
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PO_NO, PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, AGE_DAYS, ADVANCE, TAGGED_ADV, UNTAGGED_ADV,
                      GAP_VALUE, REMARKS, ADV_AGE_0_30, ADV_AGE_31_60, ADV_AGE_61_120, ADV_AGE_121_180, ADV_AGE_181_365, ADV_AGE_366_730, ADV_AGE_OVER_730, VND_PAYABLE, VND_NET_CREDITORS)
    select :snap, 6, '06 PAYMENT TAGGED VS UNTAGGED', TAG_STATUS, ltrim(VENDOR, '0'), VENDOR_NAME, DIVISION, SUB_DIVISION,
           PO_NO, PI_X, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DAYS_SINCE_POSTING, ADVANCE, TAGGED_ADV, UNTAGGED_ADV,
           UNTAGGED_ADV, 'Vendor payable ' || to_varchar(VENDOR_PAYABLE) || ', vendor advance ' || to_varchar(VENDOR_ADVANCE),
           ADV_AGE_0_30, ADV_AGE_31_60, ADV_AGE_61_120, ADV_AGE_121_180, ADV_AGE_181_365, ADV_AGE_366_730, ADV_AGE_OVER_730,
           iff(row_number() over (partition by ltrim(VENDOR, '0') order by FISC_YEAR, DOC_NO) = 1, vs.VP, 0),
           iff(row_number() over (partition by ltrim(VENDOR, '0') order by FISC_YEAR, DOC_NO) = 1, vs.VNC, 0)
    from TMP_VG_CR left join TMP_VG_VSUM vs on vs.VND = ltrim(VENDOR, '0') where ADVANCE > 0;

  -- 07 TDS PENDING / MISMATCH -------------------------------------------------------------------------------------
  create or replace temporary table TMP_VG_TS as
    select ltrim(b.LIFNR, '0') as VND, c.SECTION, c.RATE_PCT::number(9,4) as RATE
    from V2RETAIL.BRONZE.LFBW b
    join V2RETAIL.BRONZE.TDS_CODE_SNAPSHOT c on c.WITHT = b.WITHT and c.WT_WITHCD = b.WT_WITHCD
    where b.BUKRS = '1100' and b.WT_SUBJCT = 'X' and nullif(b.WT_WITHCD, '') is not null;
  -- TDS on the bill from BSIK: QBSHB = TDS amount, QSSHB = TDS base (checked on KR 1100212394 against ACDOCA: base
  -- 223,350, TDS 22,335 on GL 1431000090). The creditors TDS column is not used: it holds the base on some bills and
  -- the amount on others. No TDS base on the bill: base = taxable value (payable minus GST).
  create or replace temporary table TMP_VG_TB as
    with w as (
      select ltrim(LIFNR, '0') as VND, BELNR, GJAHR, sum(coalesce(QSSHB, 0)) as QS, sum(coalesce(QBSHB, 0)) as QB
      from V2RETAIL.BRONZE.BSIK
      where BUKRS = '1100' and coalesce(UMSKZ, '') = '' and BLART in ('RE', 'KR')
      group by 1, 2, 3),
    c as (
      select c.*, w.QB as TDSV, iff(w.QS > 0, w.QS, c.PAYABLE - coalesce(c.TAX_AMT, 0)) as TDS_BASE_AMT
      from TMP_VG_CR c join w on w.VND = ltrim(c.VENDOR, '0') and w.BELNR = c.DOC_NO and w.GJAHR = c.FISC_YEAR
      where c.DOC_TYPE in ('RE', 'KR') and c.PAYABLE > 0)
    select c.*, round(TDSV * 100 / TDS_BASE_AMT, 3) as AR from c where TDS_BASE_AMT > 0;
  create or replace temporary table TMP_VG_TM as
    select b.VENDOR, b.DOC_NO, b.FISC_YEAR,
           listagg(distinct t.SECTION || ' ' || to_varchar(t.RATE::number(9,2)) || '%', ', ') within group (order by t.SECTION || ' ' || to_varchar(t.RATE::number(9,2)) || '%') as SETUP,
           max(iff(abs(t.RATE - b.AR) <= 0.02, 1, 0)) as HIT,
           min_by(t.RATE, abs(t.RATE - b.AR)) as NEAR_RATE, min(t.RATE) as MIN_RATE,
           max(iff(t.SECTION = '194Q', t.RATE, null)) as Q_RATE
    from TMP_VG_TB b join TMP_VG_TS t on t.VND = ltrim(b.VENDOR, '0')
    group by 1, 2, 3;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PO_NO, PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE, VENDOR_INV_NO, AGE_DAYS, PAYABLE,
                      TDS_BASE, TDS_BOOKED, TDS_PCT, TDS_SETUP, TDS_EXPECTED, GAP_VALUE, REMARKS)
    with x as (
      select b.*, m.SETUP, m.HIT, m.NEAR_RATE,
             case when b.TDSV = 0 and m.SETUP is null then 'NO TDS AND NO TDS SET-UP (CHECK 194Q)'
                  when b.TDSV = 0 then 'TDS NOT DEDUCTED, VENDOR HAS TDS SET-UP'
                  when m.SETUP is null then 'TDS DEDUCTED, NO VENDOR TDS SET-UP'
                  when m.HIT = 1 then 'OK'
                  else 'TDS RATE NOT IN VENDOR SET-UP' end as ST,
             case when b.TDSV = 0 and m.SETUP is not null
                       then round(b.TDS_BASE_AMT * iff(b.DOC_TYPE = 'RE' and m.Q_RATE is not null, m.Q_RATE, m.MIN_RATE) / 100, 2)
                  when b.TDSV <> 0 and m.SETUP is not null and m.HIT = 0 then round(b.TDS_BASE_AMT * m.NEAR_RATE / 100, 2) end as EXP
      from TMP_VG_TB b left join TMP_VG_TM m on m.VENDOR = b.VENDOR and m.DOC_NO = b.DOC_NO and m.FISC_YEAR = b.FISC_YEAR)
    select :snap, 7, '07 TDS PENDING / MISMATCH', ST, ltrim(VENDOR, '0'), VENDOR_NAME, DIVISION, SUB_DIVISION,
           PO_NO, PI_X, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE, VENDOR_INV_NO, DAYS_SINCE_POSTING, PAYABLE,
           TDS_BASE_AMT, TDSV, AR, SETUP, EXP,
           case when ST = 'TDS NOT DEDUCTED, VENDOR HAS TDS SET-UP' then EXP
                when ST = 'TDS RATE NOT IN VENDOR SET-UP' then round(abs(TDSV - EXP), 2)
                when ST = 'TDS DEDUCTED, NO VENDOR TDS SET-UP' then TDSV end,
           iff(ST = 'TDS NOT DEDUCTED, VENDOR HAS TDS SET-UP',
               'Expected at ' || iff(DOC_TYPE = 'RE' and SETUP like '%194Q%', '194Q', 'the lowest set-up') || ' rate', null)
    from x where ST <> 'OK';

  -- 08 DUPLICATE PI / INVOICE -------------------------------------------------------------------------------------
  create or replace temporary table TMP_VG_DL as
    with l as (
      select 'OPEN' as SRC, ltrim(LIFNR, '0') as VND, upper(trim(XBLNR)) as REF, BELNR, GJAHR, BLART, SHKZG, DMBTR,
             coalesce(try_to_date(left(BUDAT, 10), 'YYYY-MM-DD'), try_to_date(BUDAT, 'YYYYMMDD')) as BUDAT,
             null as AUGBL, trim(SGTXT) as SGTXT
      from V2RETAIL.BRONZE.BSIK
      where BUKRS = '1100' and coalesce(UMSKZ, '') = '' and nullif(trim(XBLNR), '') is not null
        and ((SHKZG = 'H' and BLART in ('RE', 'KR', 'RF')) or (SHKZG = 'S' and BLART in ('RE', 'KR', 'RF', 'XK', 'KG', 'SA')))
      union all
      select 'CLEARED', ltrim(LIFNR, '0'), upper(trim(XBLNR)), BELNR, GJAHR, BLART, SHKZG, DMBTR,
             coalesce(try_to_date(left(BUDAT, 10), 'YYYY-MM-DD'), try_to_date(BUDAT, 'YYYYMMDD')),
             nullif(trim(AUGBL), ''), trim(SGTXT)
      from V2RETAIL.BRONZE.BSAK
      where BUKRS = '1100' and coalesce(UMSKZ, '') = '' and nullif(trim(XBLNR), '') is not null
        and ((SHKZG = 'H' and BLART in ('RE', 'KR', 'RF')) or (SHKZG = 'S' and BLART in ('RE', 'KR', 'RF', 'XK', 'KG', 'SA'))))
    select VND, REF, BELNR, GJAHR, SHKZG, max(BLART) as BLART, max(SRC) as SRC, round(sum(DMBTR), 2) as AMT,
           min(BUDAT) as BUDAT, iff(month(min(BUDAT)) >= 4, year(min(BUDAT)), year(min(BUDAT)) - 1) as FY,
           max(AUGBL) as AUGBL, max(SGTXT) as SGTXT
    from l
    where regexp_like(VND, '^[0-9]+$') and VND not in (select V from TMP_VG_FIN) and BUDAT >= '2025-04-01'
    group by VND, REF, BELNR, GJAHR, SHKZG;
  create or replace temporary table TMP_VG_DG as
    select i.VND, i.FY, i.REF, i.AMT, count(*) as NINV,
           coalesce(max(r.NREV), 0) as NREV, count(*) - coalesce(max(r.NREV), 0) as LIVE
    from TMP_VG_DL i
    left join (select VND, FY, REF, abs(AMT) as AMT, count(*) as NREV from TMP_VG_DL where SHKZG = 'S' group by 1, 2, 3, 4) r
      on r.VND = i.VND and r.FY = i.FY and r.REF = i.REF and r.AMT = abs(i.AMT)
    where i.SHKZG = 'H'
    group by 1, 2, 3, 4
    having count(*) - coalesce(max(r.NREV), 0) >= 2;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, VENDOR_INV_NO, AGE_DAYS, PI_VALUE,
                      DUP_REF, DUP_COUNT, DUP_SEQ, CLEARED_BY, GAP_VALUE, REMARKS)
    with d as (
      select i.*, g.LIVE, g.NREV,
             row_number() over (partition by i.VND, i.FY, i.REF, i.AMT order by i.BUDAT, i.BELNR) as RN,
             row_number() over (partition by i.VND, i.FY, i.REF, i.AMT, i.SRC order by i.BUDAT, i.BELNR) as SRN,
             greatest(sum(iff(i.SRC = 'OPEN', 0, 1)) over (partition by i.VND, i.FY, i.REF, i.AMT) - g.NREV, 0) as NPAID,
             count(distinct nullif(trim(regexp_replace(upper(coalesce(i.SGTXT, '')), 'GE-?[0-9]+|[0-9]{10}_|\\s+', ' ')), ''))
               over (partition by i.VND, i.FY, i.REF, i.AMT) as NNARR
      from TMP_VG_DL i join TMP_VG_DG g on g.VND = i.VND and g.FY = i.FY and g.REF = i.REF and g.AMT = i.AMT
      where i.SHKZG = 'H')
    select :sap_on, 8, '08 DUPLICATE PI / INVOICE',
           case when ltrim(d.REF, '0') = d.VND then 'LOW - REFERENCE IS THE VENDOR CODE'
                when NNARR >= LIVE + NREV then 'LOW - NARRATION DIFFERS (OTHER PERIOD / ITEM)'
                else 'LIKELY DUPLICATE (SAME REF + SAME AMOUNT)' end,
           d.VND, lf.NAME1, vd.DIVISION, vd.SUB_DIVISION, bk.PI, BLART, d.BELNR, d.GJAHR, BUDAT, REF, datediff(day, BUDAT, :sap_on), AMT,
           REF, LIVE, RN,
           case when SRC = 'OPEN' then 'OPEN (UNPAID)' when left(AUGBL, 2) = '18' then 'PAID BY BANK ' || AUGBL
                when left(AUGBL, 2) = '14' then 'BILL TAG ' || AUGBL when left(AUGBL, 2) = '71' then 'ADJUSTED ' || AUGBL
                else 'CLEARED ' || coalesce(AUGBL, '') end,
           iff(NPAID > 0 or SRN > 1, AMT, 0),
           'FY ' || FY || '-' || right(to_varchar(FY + 1), 2) || '; ' || LIVE || ' copies, ' || NPAID || ' already paid / cleared; '
             || NREV || ' reversal(s) of this amount; ' || coalesce(SGTXT, '')
    from d left join TMP_VG_LF lf on lf.VND = d.VND left join TMP_VG_VDIV vd on vd.VND = d.VND
    left join (select BELNR, GJAHR, max(left(AWKEY, 10)) as PI from V2RETAIL.BRONZE.BKPF   -- RE: AWKEY = MIRO no + year
               where BUKRS = '1100' and BLART = 'RE' and AWTYP = 'RMRP' group by 1, 2) bk
      on d.BLART = 'RE' and bk.BELNR = d.BELNR and bk.GJAHR = d.GJAHR
    where RN <= LIVE and d.SRC = 'OPEN'
      and exists (select 1 from TMP_VG_CR c   -- only bills in the creditors report
                  where ltrim(c.VENDOR, '0') = d.VND and c.DOC_NO = d.BELNR and c.FISC_YEAR = d.GJAHR);

  -- 08b near amount: same vendor, reference and FY, amounts differ by Rs 10 or less (e.g. 302249 ref 720: KR 10,601.12 and
  -- RE 10,600.02, both open, user 30-Dec-2026). Bills of Rs 500 and above; copies with a reversal of their amount are
  -- left out; bills already listed above are skipped. Same GAP rule and creditors-report-only listing as above.
  create or replace temporary table TMP_VG_DN as
    with h as (
      select h.* from TMP_VG_DL h
      where h.SHKZG = 'H' and h.AMT >= 500
        and not exists (select 1 from TMP_VG_DL r where r.SHKZG = 'S' and r.VND = h.VND and r.FY = h.FY and r.REF = h.REF
                          and abs(r.AMT) = h.AMT)),
    k as (select distinct a.VND, a.FY, a.REF from h a join h b
            on b.VND = a.VND and b.FY = a.FY and b.REF = a.REF and not (b.BELNR = a.BELNR and b.GJAHR = a.GJAHR)
           and abs(a.AMT - b.AMT) > 0 and abs(a.AMT - b.AMT) <= 10)
    select h.*, count(*) over (partition by h.VND, h.FY, h.REF) as NCOP,
           sum(iff(h.SRC = 'OPEN', 0, 1)) over (partition by h.VND, h.FY, h.REF) as NPAID,
           row_number() over (partition by h.VND, h.FY, h.REF order by h.BUDAT, h.BELNR) as RN,
           row_number() over (partition by h.VND, h.FY, h.REF, h.SRC order by h.BUDAT, h.BELNR) as SRN,
           min(h.AMT) over (partition by h.VND, h.FY, h.REF) as AMIN, max(h.AMT) over (partition by h.VND, h.FY, h.REF) as AMAX
    from h join k on k.VND = h.VND and k.FY = h.FY and k.REF = h.REF
    where ltrim(h.REF, '0') <> h.VND;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, VENDOR_INV_NO, AGE_DAYS, PI_VALUE,
                      DUP_REF, DUP_COUNT, DUP_SEQ, CLEARED_BY, GAP_VALUE, REMARKS)
    select :sap_on, 8, '08 DUPLICATE PI / INVOICE', 'LIKELY DUPLICATE (SAME REF, AMOUNT WITHIN RS 10)',
           d.VND, lf.NAME1, vd.DIVISION, vd.SUB_DIVISION, bk.PI, d.BLART, d.BELNR, d.GJAHR, d.BUDAT, d.REF,
           datediff(day, d.BUDAT, :sap_on), d.AMT, d.REF, d.NCOP, d.RN, 'OPEN (UNPAID)',
           iff(d.NPAID > 0 or d.SRN > 1, d.AMT, 0),
           'FY ' || d.FY || '-' || right(to_varchar(d.FY + 1), 2) || '; ' || d.NCOP || ' copies, amounts ' || to_varchar(d.AMIN)
             || ' to ' || to_varchar(d.AMAX) || ', ' || d.NPAID || ' already paid / cleared; ' || coalesce(d.SGTXT, '')
    from TMP_VG_DN d left join TMP_VG_LF lf on lf.VND = d.VND left join TMP_VG_VDIV vd on vd.VND = d.VND
    left join (select BELNR, GJAHR, max(left(AWKEY, 10)) as PI from V2RETAIL.BRONZE.BKPF
               where BUKRS = '1100' and BLART = 'RE' and AWTYP = 'RMRP' group by 1, 2) bk
      on d.BLART = 'RE' and bk.BELNR = d.BELNR and bk.GJAHR = d.GJAHR
    where d.SRC = 'OPEN'
      and exists (select 1 from TMP_VG_CR c where ltrim(c.VENDOR, '0') = d.VND and c.DOC_NO = d.BELNR and c.FISC_YEAR = d.GJAHR)
      and not exists (select 1 from TMP_VG t where t.GAP_NO = 8 and t.VENDOR_CODE = d.VND and t.DOC_NO = d.BELNR
                        and t.FISC_YEAR = d.GJAHR);

  -- 09 VENDOR LEDGER VS CREDITORS ---------------------------------------------------------------------------------
  create or replace temporary table TMP_VG_SB as
    with l as (
      select ltrim(LIFNR, '0') as VND, coalesce(UMSKZ, '') as UMSKZ, iff(SHKZG = 'S', 1, -1) * DMBTR as AMT
      from V2RETAIL.BRONZE.BSIK
      where BUKRS = '1100' and coalesce(try_to_date(left(BUDAT, 10), 'YYYY-MM-DD'), try_to_date(BUDAT, 'YYYYMMDD')) <= :snap
      union all
      select ltrim(LIFNR, '0'), coalesce(UMSKZ, ''), iff(SHKZG = 'S', 1, -1) * DMBTR
      from V2RETAIL.BRONZE.BSAK
      where BUKRS = '1100' and coalesce(try_to_date(left(BUDAT, 10), 'YYYY-MM-DD'), try_to_date(BUDAT, 'YYYYMMDD')) <= :snap
        and coalesce(try_to_date(left(AUGDT, 10), 'YYYY-MM-DD'), try_to_date(AUGDT, 'YYYYMMDD')) > :snap),
    u as (select VND, UMSKZ, sum(AMT) as AMT from l group by 1, 2)
    select VND, sum(AMT) as SAP_NET, sum(iff(UMSKZ <> '', AMT, 0)) as SAP_SPGL,
           listagg(iff(UMSKZ <> '' and abs(AMT) > 0.005, 'Sp.G/L ' || UMSKZ || ': ' || to_varchar(round(AMT, 2)), null), '; ') as SPGL_TXT
    from u where regexp_like(VND, '^[0-9]+$') and VND not in (select V from TMP_VG_FIN) group by 1;
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      SAP_BALANCE, REPORT_BALANCE, SAP_SPECIAL_GL, GAP_VALUE, REMARKS)
    with r as (select ltrim(VENDOR, '0') as VND, sum(NET_CREDITORS) as REP_NET from TMP_VG_CR group by 1),
    j as (
      select coalesce(s.VND, r.VND) as VND, s.SAP_NET, r.REP_NET, s.SAP_SPGL, s.SPGL_TXT,
             coalesce(s.SAP_NET, 0) - coalesce(r.REP_NET, 0) as DIFF, s.VND as IN_SAP, r.VND as IN_REP
      from TMP_VG_SB s full join r on r.VND = s.VND
      where regexp_like(coalesce(s.VND, r.VND), '^[0-9]+$'))
    select :snap, 9, '09 VENDOR LEDGER VS CREDITORS',
           case when IN_REP is null then 'IN SAP, NOT IN CREDITORS REPORT'
                when IN_SAP is null then 'IN CREDITORS REPORT, NOT IN SAP'
                when abs(DIFF - coalesce(SAP_SPGL, 0)) <= 1 then 'SAP SPECIAL G/L NOT IN REPORT'
                else 'AMOUNT DIFFERS' end,
           j.VND, lf.NAME1, vd.DIVISION, vd.SUB_DIVISION, round(SAP_NET, 2), round(REP_NET, 2), round(SAP_SPGL, 2),
           round(abs(DIFF), 2), 'SAP minus report ' || to_varchar(round(DIFF, 2)) || iff(SPGL_TXT is not null and SPGL_TXT <> '', '; ' || SPGL_TXT, '')
    from j left join TMP_VG_LF lf on lf.VND = j.VND left join TMP_VG_VDIV vd on vd.VND = j.VND
    where abs(DIFF) > 1;

  -- 10 OVERDUE VENDOR PAYMENT -------------------------------------------------------------------------------------
  insert into TMP_VG (SNAP_DATE, GAP_NO, GAP_TYPE, GAP_STATUS, VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION,
                      PO_NO, PI_NO, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE, VENDOR_INV_NO, AGE_DAYS,
                      PAYABLE, GAP_VALUE, REMARKS)
    select :snap, 10, '10 OVERDUE VENDOR PAYMENT', OD_AGE_GROUP, ltrim(VENDOR, '0'), VENDOR_NAME, DIVISION, SUB_DIVISION,
           PO_NO, PI_X, DOC_TYPE, DOC_NO, FISC_YEAR, POSTING_DATE, DUE_DATE, VENDOR_INV_NO, OD_DAYS,
           PAYABLE, PAYABLE, 'Due date from ' || coalesce(DUE_DATE_SOURCE, '')
    from TMP_VG_CR where PAYABLE > 0 and FIN_DUE_STATUS is null and OD_DAYS > 0;

  -- one age bucket set for every tab (tab 10 keeps the creditors OD group in GAP_STATUS) and the refresh stamp, then replace the table in one go
  update TMP_VG set
    AGE_GROUP = case when AGE_DAYS is null then 'NA' when AGE_DAYS < 0 then '0 NOT DUE YET'
                                         when AGE_DAYS <= 30 then '1 0-30' when AGE_DAYS <= 60 then '2 31-60'
                                         when AGE_DAYS <= 90 then '3 61-90' when AGE_DAYS <= 180 then '4 91-180'
                                         when AGE_DAYS <= 365 then '5 181-365' else '6 OVER 365' end,
    LAST_REFRESHED = :ts;
  insert overwrite into V2RETAIL.GOLD.FIN_VENDOR_GAP select * from TMP_VG;

  select listagg(GAP_NO || ':' || N || '/' || V, ' ') within group (order by GAP_NO) into :res
  from (select GAP_NO, count(*) as N, round(coalesce(sum(GAP_VALUE), 0)) as V from V2RETAIL.GOLD.FIN_VENDOR_GAP group by 1);
  return 'VENDOR GAP (snap ' || to_varchar(snap) || ', sap ' || to_varchar(sap_on) || ') ' || coalesce(res, 'empty');
end;
$$;;

-- V2Pulse reads this view (plain select).
create or replace view V2RETAIL.PULSE.V_FIN_VENDOR_GAP copy grants as
  select * from V2RETAIL.GOLD.FIN_VENDOR_GAP;;
grant select on view V2RETAIL.PULSE.V_FIN_VENDOR_GAP to role PULSE_SVC_ROLE;;

-- After the 05:50 creditors load + 06:30 creditors enrichment and the GRC PI PENDING refresh (08:30, 12:30 ...).
create or replace task V2RETAIL.GOLD.TASK_REFRESH_FIN_VENDOR_GAP
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 45 8-20/4 * * * Asia/Kolkata'
  comment = 'Dhyanu: V2Pulse VENDOR GAP REPORT (snowflake/fin-vendor-gap in v2-pulse)'
  as call V2RETAIL.GOLD.SP_REFRESH_FIN_VENDOR_GAP();;
alter task V2RETAIL.GOLD.TASK_REFRESH_FIN_VENDOR_GAP resume
