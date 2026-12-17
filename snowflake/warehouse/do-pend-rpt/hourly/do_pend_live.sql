-- DO PEND RPT hourly top-up (26-Nov-2026). Owner DATA_PLATFORM_ADMIN. Deployed by deploy_live.py.
-- Base = PULSE.DO_PEND_LINES (nightly SAP closing CD, built by SP_REFRESH_DO_PEND, unchanged).
-- Hourly SAP reads (load_do_pend_live.py) land in PULSE.DOPL_LIVE_* and SP_REFRESH_DO_PEND_LIVE builds
-- PULSE.DO_PEND_LINES_LIVE = base + changes after CD:
--   new DO lines  = LTAP TO lines into V04 confirmed after CD (DH24/DW01, not V04 / IN-TRANSIT / GO-LIVE / BIN-PTL source)
--   new scans     = ZWM_HU_BIN rows with ERDAT after CD, given to the DO + article lines (own bin first, then bin order)
--   dropped       = DOs PGI'd (LIKP WBSTK C), DO + article moved V04 -> V11 after CD, HU-SWAPP bin, lines with 0 pending
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_SCAN (VBELN varchar, SAP_HU varchar, EXIDV varchar, POSNR varchar, HHT_USER varchar,
  MATNR varchar, LGPLA varchar, MENGE number(18,3), ERDAT varchar, UZEIT varchar, STDATE varchar, STTIME varchar, LOADED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_TO (TANUM varchar, TAPOS varchar, WERKS varchar, VLTYP varchar, VLPLA varchar, NLTYP varchar,
  MATNR varchar, VSOLM number(18,3), QDATU varchar, VBELN varchar, LOADED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_V11 (VLPLA varchar, MATNR varchar, VSOLM number(18,3), QDATU varchar, WERKS varchar, LOADED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_LIKP (VBELN varchar, VSTEL varchar, KUNNR varchar, ERDAT varchar, WBSTK varchar, WADAT_IST varchar, LOADED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_ZSTODO (VBELN varchar, EBELN varchar, ZPLANT varchar, LIFNR varchar, ERDAT varchar, LOADED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.DOPL_LIVE_RUN (RUN_AT timestamp_ntz, CD date, SAP_SECS number(10,1), SAP_ROWS number, NOTE varchar);

create or replace procedure V2RETAIL.PULSE.SP_REFRESH_DO_PEND_LIVE(SAP_AT varchar)
returns varchar
language sql
execute as owner
as
$$
begin
create or replace table V2RETAIL.PULSE.DO_PEND_LINES_LIVE comment = 'DO PEND RPT live: PULSE.DO_PEND_LINES (nightly SAP closing) + hourly SAP top-up (new DO lines, HHT scans, PGI / V11 closes) from PULSE.DOPL_LIVE_*. Built by PULSE.SP_REFRESH_DO_PEND_LIVE (26-Nov-2026).' as
with cdv as (select max(CLOSING_DATE) CD, to_char(max(CLOSING_DATE), 'YYYYMMDD') CDS from V2RETAIL.PULSE.DO_PEND_LINES),
-- new TO lines into V04 after the closing
nt as (select t.WERKS DC, t.VBELN DO_NO, ltrim(t.MATNR, '0') ART, t.VLPLA BIN, sum(t.VSOLM) Q
       from V2RETAIL.PULSE.DOPL_LIVE_TO t, cdv
       where t.QDATU > cdv.CDS and t.WERKS in ('DH24', 'DW01') and t.NLTYP = 'V04' and t.VLTYP <> 'V04'
         and coalesce(t.VLPLA, '') not in ('IN-TRANSIT', 'GO-LIVE', 'BIN-PTL') and t.VBELN like '8%'
       group by 1, 2, 3, 4),
b as (select l.*, row_number() over (partition by l.DO_NO, l.ART, l.BIN order by l.PEND_QTY desc) RN from V2RETAIL.PULSE.DO_PEND_LINES l),
-- DOs / lines already in the base
bk as (select distinct DO_NO, ART, BIN from b),
bdo as (select DO_NO, max(PEND_TYPE) PEND_TYPE, max(PICKER) PICKER, max(DO_START_DATE) DO_START_DATE, max(LAST_SCAN_DATE) LAST_SCAN_DATE from b group by 1),
-- new-DO header data
lk as (select VBELN, max(KUNNR) KUNNR, max(ERDAT) ERDAT, max(WBSTK) WBSTK from V2RETAIL.PULSE.DOPL_LIVE_LIKP group by 1),
zs as (select VBELN, max(EBELN) EBELN, max(nullif(trim(ZPLANT), '')) ZPLANT, max(ERDAT) ERDAT from V2RETAIL.PULSE.DOPL_LIVE_ZSTODO group by 1),
zb as (select VBELN, max(EBELN) EBELN, max(nullif(trim(ZPLANT), '')) ZPLANT, max(ERDAT) ERDAT from V2RETAIL.BRONZE.ZSTODO_DATA
       where VBELN in (select DO_NO from nt) group by 1),
ma as (select ltrim(MATNR, '0') ART, max(MATKL) MATKL from V2RETAIL.BRONZE.MARA where ltrim(MATNR, '0') in (select ART from nt) group by 1),
cr as (select LGPLA, max(nullif(trim(CRATE), '')) CRATE from V2RETAIL.BRONZE.ET_ZPBI_ZWM_BIN_MOC
       where PUR_DATE = (select max(PUR_DATE) from V2RETAIL.BRONZE.ET_ZPBI_ZWM_BIN_MOC) and LGPLA in (select BIN from nt) group by 1),
nh as (select nt.*, coalesce(try_to_date(zs.ERDAT, 'YYYYMMDD'), try_to_date(zb.ERDAT, 'YYYYMMDD'), try_to_date(lk.ERDAT, 'YYYYMMDD')) DO_DATE,
              coalesce(zs.ZPLANT, zb.ZPLANT, nullif(ltrim(trim(lk.KUNNR), '0'), '')) SITE, coalesce(zs.EBELN, zb.EBELN) STO_NO
       from nt left join zs on zs.VBELN = nt.DO_NO left join zb on zb.VBELN = nt.DO_NO left join lk on lk.VBELN = nt.DO_NO),
-- rows: base rows (+ extra TO qty on an existing line) and new lines
r0 as (
  select b.DC, b.PEND_TYPE, b.DO_NO, b.DO_DATE, b.DO_START_DATE, b.LAST_SCAN_DATE, b.SITE, b.STORE_NM, b.STO_NO, b.PICKER, b.ART, b.DIV, b.MC_DESC,
         b.SECTION, b.FLOOR, b.SECTION_FLOOR, b.BIN, b.CRATE_NO, b.MSA_HU_TYPE,
         b.DO_QTY + iff(b.RN = 1, coalesce(nt.Q, 0), 0) DO_QTY, b.SCAN_QTY, b.PEND_QTY + iff(b.RN = 1, coalesce(nt.Q, 0), 0) PEND_QTY, b.V11_QTY, 'BASE' SRC
  from b left join nt on nt.DO_NO = b.DO_NO and nt.ART = b.ART and nt.BIN = b.BIN
  union all
  select nt.DC, coalesce(bdo.PEND_TYPE, 'PICKING NOT STARTED'), nt.DO_NO, nt.DO_DATE,
         bdo.DO_START_DATE, bdo.LAST_SCAN_DATE,
         nt.SITE, coalesce(fs.STORE_NM, tw.NAME1), nt.STO_NO, coalesce(bdo.PICKER, '-'), nt.ART,
         coalesce(dv.DIV, mc.DIVISION, '-'), mc.MC_DESC, left(nt.BIN, 1), substr(nt.BIN, 2, 1), left(nt.BIN, 2), nt.BIN, coalesce(cr.CRATE, '-'),
         case when coalesce(cr.CRATE, '-') = '-' then 'FLOOR BIN' when left(cr.CRATE, 2) in ('51', '80', '70', '50', '60') then 'VENDOR HU'
              when left(cr.CRATE, 2) in ('10', '20', '00') then 'RDC HU' else 'NORMAL HU' end,
         nt.Q, 0, nt.Q, 0, 'LIVE'
  from nh nt left join bk on bk.DO_NO = nt.DO_NO and bk.ART = nt.ART and bk.BIN = nt.BIN
  left join bdo on bdo.DO_NO = nt.DO_NO
  left join V2RETAIL.PULSE.MSA_LKP_STORE fs on fs.SITE = nt.SITE left join V2RETAIL.BRONZE.T001W tw on tw.WERKS = nt.SITE
  left join ma on ma.ART = nt.ART left join V2RETAIL.BRONZE.ZMC_MASTER mc on mc.MATKL = ma.MATKL
  left join V2RETAIL.PULSE.MSA_LKP_DIV dv on dv.ART_TY = left(nt.ART, 4) left join cr on cr.LGPLA = nt.BIN
  where bk.DO_NO is null),
-- HHT scans after the closing (one row per ZWM_HU_BIN key)
sc as (select s.VBELN, ltrim(s.MATNR, '0') ART, s.LGPLA BIN, upper(trim(s.HHT_USER)) CARD, s.MENGE Q, s.ERDAT, s.STDATE
       from V2RETAIL.PULSE.DOPL_LIVE_SCAN s, cdv where s.ERDAT > cdv.CDS and s.VBELN in (select DO_NO from r0)),
sq as (select VBELN, ART, BIN, sum(Q) SCAN from sc group by 1, 2, 3),
-- give the scans to the lines: own bin first (up to its pending), the rest in bin order
g as (select r0.*, row_number() over (order by r0.DO_NO, r0.ART, r0.BIN, r0.PEND_QTY desc) LID,
             coalesce(sq.SCAN, 0) OWN_SCAN, row_number() over (partition by r0.DO_NO, r0.ART, r0.BIN order by r0.PEND_QTY desc) BRN
      from r0 left join sq on sq.VBELN = r0.DO_NO and sq.ART = r0.ART and sq.BIN = r0.BIN),
g1 as (select *, least(iff(BRN = 1, OWN_SCAN, 0), PEND_QTY) OWN from g),
tot as (select VBELN, ART, sum(SCAN) TSCAN from sq group by 1, 2),
g2 as (select g1.*, coalesce(tot.TSCAN, 0) - sum(g1.OWN) over (partition by g1.DO_NO, g1.ART) LEFT_Q, g1.PEND_QTY - g1.OWN CAP,
              sum(g1.PEND_QTY - g1.OWN) over (partition by g1.DO_NO, g1.ART order by g1.BIN, g1.LID rows between unbounded preceding and current row) - (g1.PEND_QTY - g1.OWN) CAP_BEFORE
       from g1 left join tot on tot.VBELN = g1.DO_NO and tot.ART = g1.ART),
g3 as (select *, OWN + least(CAP, greatest(LEFT_Q - CAP_BEFORE, 0)) NEW_SCAN from g2),
-- DO level: newly started, picker, scan dates
sd as (select VBELN, try_to_date(min(nullif(STDATE, '00000000')), 'YYYYMMDD') ST_D, try_to_date(max(ERDAT), 'YYYYMMDD') EN_D from sc group by 1),
cc as (select s.VBELN, iff(regexp_like(s.CARD, '^[0-9]+$'), coalesce(i.CARD, nullif(ltrim(s.CARD, '0'), ''), '0'), s.CARD) CARD, sum(s.Q) Q
       from sc s left join V2RETAIL.PULSE.MSA_LKP_ID_CARD i on i.ID = ltrim(s.CARD, '0') group by 1, 2),
c1 as (select VBELN, CARD from cc qualify row_number() over (partition by VBELN order by regexp_like(CARD, '^[A-Z].*') desc, Q desc, CARD) = 1),
hr as (select upper("Ecode") ECODE, max(trim("FULL NAME")) NAME from V2RETAIL.BRONZE.HRMS_EMP_MASTER group by 1),
pk as (select c1.VBELN, c1.CARD || ' ' || coalesce(nm.NAME, hr.NAME, '-') PICKER from c1
       left join V2RETAIL.PULSE.MSA_LKP_NAMES nm on nm.CARD = c1.CARD left join hr on hr.ECODE = c1.CARD),
dsc as (select DO_NO, sum(SCAN_QTY + NEW_SCAN) DO_SCAN from g3 group by 1),
-- closes after the closing
pgi as (select VBELN from V2RETAIL.PULSE.DOPL_LIVE_LIKP where WBSTK = 'C' group by 1),
v11 as (select v.VLPLA DO_NO, ltrim(v.MATNR, '0') ART from V2RETAIL.PULSE.DOPL_LIVE_V11 v, cdv where v.QDATU > cdv.CDS group by 1, 2),
u as (
  select g3.DC,
         iff(g3.PEND_TYPE = 'PICKING NOT STARTED' and dsc.DO_SCAN > 0, 'PARTIALLY PICKED - DO OPEN', g3.PEND_TYPE) PEND_TYPE,
         g3.DO_NO, g3.DO_DATE,
         iff(g3.PEND_TYPE = 'PICKING NOT STARTED' and dsc.DO_SCAN > 0, coalesce(g3.DO_START_DATE, sd.ST_D, sd.EN_D), g3.DO_START_DATE) DO_START_DATE,
         greatest(coalesce(g3.LAST_SCAN_DATE, sd.EN_D), coalesce(sd.EN_D, g3.LAST_SCAN_DATE)) LAST_SCAN_DATE,
         g3.SITE, g3.STORE_NM, g3.STO_NO,
         iff(coalesce(g3.PICKER, '-') = '-' and pk.PICKER is not null, pk.PICKER, g3.PICKER) PICKER,
         g3.ART, g3.DIV, g3.MC_DESC, g3.SECTION, g3.FLOOR, g3.SECTION_FLOOR, g3.BIN, g3.CRATE_NO, g3.MSA_HU_TYPE,
         g3.DO_QTY, g3.SCAN_QTY + g3.NEW_SCAN SCAN_QTY, greatest(g3.PEND_QTY - g3.NEW_SCAN, 0) PEND_QTY, g3.V11_QTY, g3.SRC, g3.NEW_SCAN
  from g3 left join dsc on dsc.DO_NO = g3.DO_NO left join sd on sd.VBELN = g3.DO_NO left join pk on pk.VBELN = g3.DO_NO
  where g3.DO_NO not in (select VBELN from pgi)
    and not exists (select 1 from v11 where v11.DO_NO = g3.DO_NO and v11.ART = g3.ART))
select u.DC, u.PEND_TYPE, u.DO_NO, u.DO_DATE, u.DO_START_DATE, u.LAST_SCAN_DATE, u.SITE, coalesce(u.SITE || ' ' || u.STORE_NM, u.SITE, '-') STORE, u.STORE_NM,
       u.STO_NO, coalesce(u.PICKER, '-') PICKER, u.ART, coalesce(nullif(sm.ST_STAT, ''), 'UPC') STORE_STATUS, coalesce(pr.SEG, 'NA') SEG, coalesce(u.DIV, '-') as DIV, u.MC_DESC,
       coalesce(nullif(u.SECTION, ''), 'BLANK') SECTION, coalesce(nullif(u.FLOOR, ''), 'BLANK') FLOOR, coalesce(nullif(u.SECTION_FLOOR, ''), 'BLANK') SECTION_FLOOR,
       u.BIN, u.CRATE_NO, u.MSA_HU_TYPE, u.DO_QTY, u.SCAN_QTY, u.PEND_QTY,
       datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) AGE_DAYS,
       case when u.DO_DATE is null then 'NO DATE' when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 3 then '1. 0-3 DAYS'
            when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 7 then '2. 4-7 DAYS'
            when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 15 then '3. 8-15 DAYS'
            when datediff(day, u.DO_DATE, convert_timezone('Asia/Kolkata', current_timestamp())::date) <= 30 then '4. 16-30 DAYS' else '5. ABOVE 30 DAYS' end AGEING,
       iff(u.DO_DATE is null, 'NO DATE', to_char(u.DO_DATE, 'YYYY-MM (MON)')) DO_MONTH,
       u.DO_NO PEND_DO, iff(u.PEND_TYPE = 'PICKING NOT STARTED', u.DO_NO, null) NOTSTART_DO, iff(u.PEND_TYPE = 'PICKING NOT STARTED', u.PEND_QTY, 0) NOTSTART_QTY,
       iff(u.PEND_TYPE = 'PARTIALLY PICKED - DO OPEN', u.DO_NO, null) PARTIAL_DO, iff(u.PEND_TYPE = 'PARTIALLY PICKED - DO OPEN', u.PEND_QTY, 0) PARTIAL_PEND_QTY,
       u.DC || '|' || u.DO_NO || '|' || u.ART || '|' || coalesce(u.BIN, '') || '|' || row_number() over (partition by u.DC, u.DO_NO, u.ART, u.BIN order by u.PEND_QTY desc) LINE_KEY,
       (select CD from cdv) CLOSING_DATE,
       to_char(convert_timezone('Asia/Kolkata', current_timestamp()), 'DD-MM-YYYY HH24:MI') || ' IST | SAP live ' || :SAP_AT
         || ' (closing ' || to_char((select CD from cdv), 'DD-MM') || ' + hourly)' LAST_REFRESHED,
       convert_timezone('Asia/Kolkata', current_timestamp())::timestamp_ntz REFRESHED_AT,
       u.V11_QTY, u.SRC LIVE_SRC, u.NEW_SCAN LIVE_NEW_SCAN
from u
left join (select ARTICLE_NUMBER_TXT, max(SEG) SEG from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 group by 1) pr on pr.ARTICLE_NUMBER_TXT = u.ART
left join (select trim(ST_CD) ST_CD, max(trim(ST_STAT)) ST_STAT from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER group by 1) sm on sm.ST_CD = u.SITE
where coalesce(u.BIN, '') <> 'HU-SWAPP'
  and coalesce(u.V11_QTY, 0) = 0
  and coalesce(u.PEND_QTY, 0) > 0;
grant select on table V2RETAIL.PULSE.DO_PEND_LINES_LIVE to role PULSE_SVC_ROLE;
return 'DO_PEND_LINES_LIVE ' || (select count(*) from V2RETAIL.PULSE.DO_PEND_LINES_LIVE) || ' lines, '
       || (select count(distinct DO_NO) from V2RETAIL.PULSE.DO_PEND_LINES_LIVE) || ' DOs (base '
       || (select count(*) from V2RETAIL.PULSE.DO_PEND_LINES) || ' lines, ' || (select count(distinct DO_NO) from V2RETAIL.PULSE.DO_PEND_LINES) || ' DOs)';
end;
$$;
