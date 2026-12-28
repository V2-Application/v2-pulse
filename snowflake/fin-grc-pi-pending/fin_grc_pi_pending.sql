-- GRC DONE BUT PI PENDING (Finance, Dhyanu, 28-Dec-2026): every vendor goods receipt (GRC) whose quantity is not yet
-- fully invoiced (PI / MIRO) in SAP, from the user's template GRC DONE, PI PENDING REPORTS.xlsx.
-- Run as DHYANU_SVC / PROGRAMMER_DEV_ROLE:  python run_sql.py fin_grc_pi_pending.sql [--call]
-- Statements are separated by a double semicolon (the procedure body uses single ones).
--
-- Source: BRONZE.EKBE (PO history; loaded nightly up to the previous day) for vendor POs (EKKO.BSART ZMNB merchandise,
-- ZMNT trading, ZSER service, ZSUB subcontract, ZSFB). Stock transfers (ZSTO / ZUB1 / ZSTA) are not vendor purchases.
-- One row per GRC line = PO + item + the GR it belongs to: GR rows (VGABE 1) carry LFBNR = their own document and
-- invoice rows (VGABE 2) carry LFBNR / LFGJA / LFPOS = the GR they pay (ZSER: both point to the service entry sheet).
-- Pending = net GR qty (101 +, 102 -) above 0 and above the invoiced qty (invoice +, credit memo -), capped at the GR qty
-- (a GR reversed to 0 with only a credit memo left is not pending). A PO item whose final-invoice
-- flag (EKPO.EREKZ) is set expects no more PI and is left out.
-- DIV / SUB DIV / MAJ CAT: SILVER.V_VAR_ARTICLE_MASTER by article, else by the PO item's MC; NA when neither is known
-- (service lines). Vendor name: BRONZE.LFA1. INV NO = the vendor's bill number entered on the GRC (EKBE.XBLNR).
-- Idempotent: safe to re-run.

create table if not exists V2RETAIL.GOLD.FIN_GRC_PI_PENDING (
  GRC_NO VARCHAR, GRC_YEAR VARCHAR, GRC_ITEM VARCHAR, GRC_DATE DATE,
  DIV VARCHAR, SUB_DIV VARCHAR, MAJ_CAT VARCHAR,
  PO_NO VARCHAR, PO_ITEM VARCHAR, PO_TYPE VARCHAR, INV_NO VARCHAR,
  VENDOR_CODE VARCHAR, VENDOR_NAME VARCHAR, VENDOR_CITY VARCHAR, SITE VARCHAR, ARTICLE VARCHAR,
  PI_STATUS VARCHAR, DAYS_PENDING NUMBER(9,0),
  GRC_QTY NUMBER(20,3), GRC_VAL NUMBER(20,2), PI_QTY NUMBER(20,3), PENDING_QTY NUMBER(20,3), PENDING_VAL NUMBER(20,2),
  LAST_REFRESHED VARCHAR);;

create or replace procedure V2RETAIL.GOLD.SP_REFRESH_FIN_GRC_PI_PENDING()
returns varchar
language sql
execute as owner
as
$$
declare
  n integer;
  v number(20,2);
  ts varchar;
begin
  ts := to_char(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-Mon-YYYY HH24:MI') || ' IST';
  create or replace temporary table TMP_GRC_PI as
    with po as (
      select EBELN, BSART, ltrim(LIFNR, '0') as VND from V2RETAIL.BRONZE.EKKO
      where BSART in ('ZMNB', 'ZMNT', 'ZSER', 'ZSUB', 'ZSFB')),
    e as (
      select e.EBELN, e.EBELP, e.LFGJA, e.LFBNR, e.LFPOS, e.VGABE, e.BELNR, e.GJAHR, e.SHKZG,
             iff(e.SHKZG = 'S', 1, -1) as SG, e.MENGE, e.DMBTR, try_to_date(left(e.BUDAT, 10)) as BUDAT,
             nullif(trim(e.XBLNR), '') as XBLNR, nullif(trim(e.MATNR), '') as MATNR, nullif(trim(e.WERKS), '') as WERKS,
             p.BSART, p.VND
      from V2RETAIL.BRONZE.EKBE e join po p on p.EBELN = e.EBELN
      where e.VGABE in ('1', '2'))
    select BSART, VND, EBELN, EBELP, LFGJA, LFBNR, LFPOS,
           coalesce(max(iff(VGABE = '1' and SHKZG = 'S', BELNR, null)), LFBNR) as GRC_NO,
           coalesce(nullif(LFGJA, '0000'), max(iff(VGABE = '1' and SHKZG = 'S', GJAHR, null))) as GRC_YEAR,
           min(iff(VGABE = '1', BUDAT, null)) as GRC_DATE,
           max(iff(VGABE = '1', XBLNR, null)) as INV_NO,
           max(MATNR) as MATNR, max(iff(VGABE = '1', WERKS, null)) as WERKS,
           sum(iff(VGABE = '1', SG * MENGE, 0)) as GR_Q, sum(iff(VGABE = '1', SG * DMBTR, 0)) as GR_V,
           sum(iff(VGABE = '2', SG * MENGE, 0)) as IR_Q
    from e
    group by BSART, VND, EBELN, EBELP, LFGJA, LFBNR, LFPOS
    -- received (net of reversals) and not fully invoiced; a GR reversed to 0 with only a credit memo left is not pending
    having sum(iff(VGABE = '1', SG * MENGE, 0)) > 0.0005
       and sum(iff(VGABE = '1', SG * MENGE, 0)) - sum(iff(VGABE = '2', SG * MENGE, 0)) > 0.0005;

  insert overwrite into V2RETAIL.GOLD.FIN_GRC_PI_PENDING
    with art as (
      select VAR_ARTICLE, max(DIV) as DIV, max(SUB_DIV) as SUB_DIV, max(MAJ_CAT) as MAJ_CAT
      from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER where VAR_ARTICLE in (select MATNR from TMP_GRC_PI) group by 1),
    mc as (
      select ltrim(MC_CODE, '0') as MC, mode(DIV) as DIV, mode(SUB_DIV) as SUB_DIV, mode(MAJ_CAT) as MAJ_CAT
      from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER where nullif(MC_CODE, '') is not null group by 1),
    ek as (
      select EBELN, EBELP, max(MATKL) as MATKL, max(EREKZ) as EREKZ from V2RETAIL.BRONZE.EKPO
      where EBELN in (select EBELN from TMP_GRC_PI) group by 1, 2),
    lf as (
      select ltrim(LIFNR, '0') as VND, max(NAME1) as NAME1, max(ORT01) as ORT01 from V2RETAIL.BRONZE.LFA1 group by 1)
    select t.GRC_NO, t.GRC_YEAR, to_varchar(t.LFPOS), t.GRC_DATE,
           coalesce(a.DIV, m.DIV, 'NA'), coalesce(a.SUB_DIV, m.SUB_DIV, 'NA'), coalesce(a.MAJ_CAT, m.MAJ_CAT, 'NA'),
           t.EBELN, to_varchar(t.EBELP),
           t.BSART || ' - ' || decode(t.BSART, 'ZMNB', 'MERCHANDISE', 'ZMNT', 'TRADING', 'ZSER', 'SERVICE',
                                      'ZSUB', 'SUBCONTRACT', 'ZSFB', 'ZSFB', t.BSART),
           t.INV_NO, t.VND, lf.NAME1, lf.ORT01, t.WERKS, t.MATNR,
           iff(t.IR_Q > 0, 'PART PI', 'NO PI'),
           datediff(day, t.GRC_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date),
           -- pending never exceeds what was received (a credit memo beyond the invoices does not add to it)
           round(t.GR_Q, 3), round(t.GR_V, 2), round(t.IR_Q, 3), round(least(t.GR_Q, t.GR_Q - t.IR_Q), 3),
           round(t.GR_V * least(t.GR_Q, t.GR_Q - t.IR_Q) / t.GR_Q, 2),
           :ts
    from TMP_GRC_PI t
    left join ek on ek.EBELN = t.EBELN and ek.EBELP = t.EBELP
    left join art a on a.VAR_ARTICLE = t.MATNR
    left join mc m on m.MC = ltrim(ek.MATKL, '0')
    left join lf on lf.VND = t.VND
    where coalesce(ek.EREKZ, '') <> 'X';

  select count(*), coalesce(sum(PENDING_VAL), 0) into :n, :v from V2RETAIL.GOLD.FIN_GRC_PI_PENDING;
  return 'GRC PI PENDING: ' || n || ' lines, Rs ' || v;
end;
$$;;

-- V2Pulse reads this view (plain select).
create or replace view V2RETAIL.PULSE.V_FIN_GRC_PI_PENDING copy grants as
  select * from V2RETAIL.GOLD.FIN_GRC_PI_PENDING;;
grant select on view V2RETAIL.PULSE.V_FIN_GRC_PI_PENDING to role PULSE_SVC_ROLE;;

create or replace task V2RETAIL.GOLD.TASK_REFRESH_FIN_GRC_PI_PENDING
  warehouse = COMPUTE_WH
  schedule = 'USING CRON 30 8-20/4 * * * Asia/Kolkata'
  comment = 'Dhyanu: V2Pulse GRC DONE BUT PI PENDING (snowflake/fin-grc-pi-pending in v2-pulse)'
  as call V2RETAIL.GOLD.SP_REFRESH_FIN_GRC_PI_PENDING();;
alter task V2RETAIL.GOLD.TASK_REFRESH_FIN_GRC_PI_PENDING resume
