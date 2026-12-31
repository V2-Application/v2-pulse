CREATE OR REPLACE PROCEDURE V2RETAIL.PULSE.SP_REFRESH_MSA_DO_SCAN()
RETURNS VARCHAR
LANGUAGE SQL
COMMENT='DO vs scanning report (MSA): rebuilds PULSE.MSA_DO_SCAN_DONE, MSA_DO_SCAN_PENDING and MSA_DO_SCAN_DASH (with calendar MONTH) for the latest SAP closing (28-Oct-2026)'
EXECUTE AS CALLER
AS '
begin
alter session set timezone = ''Asia/Kolkata'';
-- DO vs scanning report (MSA), DH24 + DW01, live: closing day CD = latest SAP pending snapshot (ZWM_PICKING_PEN_PRD_RFC), cycle from the 26th (CS).
create or replace transient table V2RETAIL.PULSE.MSA_W_P as
select CD, PD, iff(day(CD) >= 26, date_from_parts(year(CD), month(CD), 26), dateadd(month, -1, date_from_parts(year(CD), month(CD), 26))) CS
from (select greatest(PD, coalesce((select try_to_date(max(ERDAT), ''YYYYMMDD'') from V2RETAIL.PULSE.V_MSA_X_HU_BIN where ERDAT >= to_char(dateadd(day, -10, current_date()), ''YYYYMMDD'') and ERDAT <= to_char(current_date(), ''YYYYMMDD'')), PD)) CD, PD from (select max(PUR_DATE) PD from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in (''DH24'', ''DW01'') and PUR_DATE <= current_date()))
;
-- picker scans (SAP ZWM_HU_BIN): RFC copy up to 21-Oct-2026, ZWM_HU_BIN from 22-Oct
create or replace transient table V2RETAIL.PULSE.MSA_W_SC as
select VBELN, ltrim(MATNR, ''0'') ART, LGPLA BIN, upper(trim(HHT_USER)) CARD, try_to_number(MENGE, 18, 3) Q, ERDAT, UZEIT, STDATE, STTIME
from (select VBELN, MATNR, LGPLA, HHT_USER, MENGE, ERDAT, UZEIT, STDATE, STTIME from V2RETAIL.BRONZE.ZWM_HU_BIN_RFC where ERDAT < ''20261022''
      union all select VBELN, MATNR, LGPLA, HHT_USER, MENGE, ERDAT, UZEIT, STDATE, STTIME from V2RETAIL.PULSE.V_MSA_X_HU_BIN where ERDAT >= ''20261022'')
where ERDAT between (select to_char(least(dateadd(day, -70, CS), ''2026-09-01''::date), ''YYYYMMDD'') from V2RETAIL.PULSE.MSA_W_P) and (select to_char(CD, ''YYYYMMDD'') from V2RETAIL.PULSE.MSA_W_P)
;
-- DOs SAP still shows pending at the closing (any line PEN_QTY > 0)
create or replace transient table V2RETAIL.PULSE.MSA_W_PEND as
select PLANT DC, DEST_BIN VBELN, ltrim(MATERIAL, ''0'') ART, SOURCE_BIN BIN, sum(DO_QTY) DO_QTY, sum(SCAN_QTY) SCAN, sum(PEN_QTY) PEN
from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PUR_DATE = (select PD from V2RETAIL.PULSE.MSA_W_P) and PLANT in (''DH24'', ''DW01'') group by 1,2,3,4
;
-- DONE: DH24 / DW01 DOs whose picking started (any scan) with last scan in the cycle; partial scans allowed, short qty shown as DIFF (MSA Excel rule, user 29-Oct-2026)
create or replace transient table V2RETAIL.PULSE.MSA_W_DL as
with dc as (select VBELN, max(LIFNR) DC from V2RETAIL.BRONZE.ZSTODO_DATA where LIFNR in (''DH24'', ''DW01'') and VBELN in (select VBELN from V2RETAIL.PULSE.MSA_W_SC) group by 1
            union all
            select VBELN, max(WERKS) from V2RETAIL.PULSE.V_MSA_X_LIPS where WERKS in (''DH24'', ''DW01'') and VBELN in (select VBELN from V2RETAIL.PULSE.MSA_W_SC)
              and VBELN not in (select VBELN from V2RETAIL.BRONZE.ZSTODO_DATA where LIFNR in (''DH24'', ''DW01'') and VBELN is not null) group by 1)
select s.VBELN, dc.DC, to_date(max(s.ERDAT), ''YYYYMMDD'') LAST_D, min(s.STDATE || s.STTIME) ST, max(s.ERDAT || s.UZEIT) EN
from V2RETAIL.PULSE.MSA_W_SC s join dc on dc.VBELN = s.VBELN group by 1, 2
having to_date(max(s.ERDAT), ''YYYYMMDD'') >= (select least(dateadd(month, -1, CS), ''2026-10-01''::date) from V2RETAIL.PULSE.MSA_W_P)   -- from 1-Oct-2026 (month-wise history) and at least the previous cycle
;
-- card of each DO (DONE candidates and pending DOs) = picker with most pcs; numeric HHT IDs mapped to cards; card-holders first
create or replace transient table V2RETAIL.PULSE.MSA_W_CARD as
with c as (select s.VBELN, iff(regexp_like(s.CARD, ''^[0-9]+$''), coalesce(i.CARD, nullif(ltrim(s.CARD, ''0''), ''''), ''0''), s.CARD) CARD, sum(s.Q) Q
           from V2RETAIL.PULSE.MSA_W_SC s left join V2RETAIL.PULSE.MSA_LKP_ID_CARD i on i.ID = ltrim(s.CARD, ''0'') group by 1, 2)
select VBELN, CARD, regexp_like(CARD, ''^[A-Z].*'') IS_CARD from c
qualify row_number() over (partition by VBELN order by regexp_like(CARD, ''^[A-Z].*'') desc, Q desc, CARD) = 1
;
-- DONE lines: LTAP pick lines + scans, scans given to the pick lines of the same DO + article (own bin first, then bin order, surplus on the last line)
create or replace transient table V2RETAIL.PULSE.MSA_W_LN as
with d as (select dl.* from V2RETAIL.PULSE.MSA_W_DL dl join V2RETAIL.PULSE.MSA_W_CARD c on c.VBELN = dl.VBELN),   -- all DOs; DH24 DOs scanned only by device IDs (bulk) are kept with remark BULK - DEVICE ID (user 28-Oct-2026)
lt as (select VBELN, ltrim(MATNR, ''0'') ART, VLPLA BIN, sum(VSOLM) QTY from V2RETAIL.PULSE.V_MSA_X_LTAP
       where VBELN in (select VBELN from d) and VLTYP <> ''V04'' and coalesce(VLPLA, '''') <> ''IN-TRANSIT'' group by 1,2,3),
sq as (select VBELN, ART, BIN, sum(Q) SCAN from V2RETAIL.PULSE.MSA_W_SC where VBELN in (select VBELN from d) group by 1,2,3),
l0 as (select coalesce(lt.VBELN, sq.VBELN) VBELN, coalesce(lt.ART, sq.ART) ART, coalesce(lt.BIN, sq.BIN) BIN, coalesce(lt.QTY, 0) QTY, coalesce(sq.SCAN, 0) SCAN
       from lt full join sq on sq.VBELN = lt.VBELN and sq.ART = lt.ART and sq.BIN = lt.BIN),
g as (select *, count_if(QTY > 0) over (partition by VBELN, ART) NPICK, sum(SCAN) over (partition by VBELN, ART) TSCAN from l0),
k as (select *, iff(NPICK > 0, least(SCAN, QTY), SCAN) OWN from g where NPICK = 0 or QTY > 0),
a as (select *, TSCAN - sum(OWN) over (partition by VBELN, ART) LEFT_Q, QTY - OWN CAP,
             sum(QTY - OWN) over (partition by VBELN, ART order by BIN rows between unbounded preceding and current row) - (QTY - OWN) CAP_BEFORE,
             row_number() over (partition by VBELN, ART order by BIN desc) RN_LAST, sum(QTY - OWN) over (partition by VBELN, ART) TCAP from k)
select VBELN, ART, BIN, QTY,
       iff(NPICK = 0, SCAN, OWN + least(CAP, greatest(LEFT_Q - CAP_BEFORE, 0)) + iff(RN_LAST = 1, greatest(LEFT_Q - TCAP, 0), 0)) SCAN
from a
;
-- DOs with a line nobody scanned (0 scan here and SAP never showed a scan for it) go to PENDING (user rule 27-Oct-2026)
create or replace transient table V2RETAIL.PULSE.MSA_W_MV as
with z as (select VBELN, ART, BIN from V2RETAIL.PULSE.MSA_W_LN where SCAN = 0 and QTY > 0),
sp as (select DEST_BIN VBELN, ltrim(MATERIAL, ''0'') ART, SOURCE_BIN BIN, max(try_to_number(SCAN_QTY::varchar, 18, 3)) SC
       from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where DEST_BIN in (select VBELN from z) group by 1,2,3)
select distinct z.VBELN from z left join sp on sp.VBELN = z.VBELN and sp.ART = z.ART and sp.BIN = z.BIN where coalesce(sp.SC, 0) <= 0
;
create or replace transient table V2RETAIL.PULSE.MSA_W_DONE as
with z0 as (select VBELN, max(EBELN) EBELN, max(ERDAT) DO_DT, max(ZPLANT) SITE from V2RETAIL.BRONZE.ZSTODO_DATA where VBELN in (select VBELN from V2RETAIL.PULSE.MSA_W_LN) group by 1),
li as (select VBELN, ltrim(MATNR, ''0'') ART, max(MATKL) MATKL, max(VGBEL) VGBEL from V2RETAIL.PULSE.V_MSA_X_LIPS where VBELN in (select VBELN from V2RETAIL.PULSE.MSA_W_LN) group by 1, 2),
lv as (select VBELN, max(VGBEL) VGBEL from li group by 1),
z as (select d.VBELN, coalesce(z0.EBELN, lv.VGBEL) EBELN, coalesce(z0.DO_DT, lk.ERDAT::varchar) DO_DT, coalesce(nullif(trim(z0.SITE), ''''), nullif(trim(e.SUBMI), ''''), nullif(ltrim(trim(lk.KUNNR), ''0''), '''')) SITE
      from (select distinct VBELN from V2RETAIL.PULSE.MSA_W_LN) d left join z0 on z0.VBELN = d.VBELN left join lv on lv.VBELN = d.VBELN
      left join V2RETAIL.PULSE.V_MSA_X_LIKP lk on lk.VBELN = d.VBELN left join V2RETAIL.BRONZE.EKKO e on e.EBELN = coalesce(z0.EBELN, lv.VGBEL)),
ma as (select ltrim(MATNR, ''0'') ART, max(MATKL) MATKL from V2RETAIL.BRONZE.MARA where ltrim(MATNR, ''0'') in (select ART from V2RETAIL.PULSE.MSA_W_LN) group by 1),
cr as (select PUR_DATE, LGPLA, decode(LGTYP, ''E01'', ''DH24'', ''E03'', ''DW01'', ''E04'', ''DK04'') DC, max(nullif(trim(CRATE), '''')) CRATE from V2RETAIL.BRONZE.ET_ZPBI_ZWM_BIN_MOC
       where PUR_DATE >= (select least(dateadd(month, -1, CS), ''2026-10-01''::date) from V2RETAIL.PULSE.MSA_W_P) and LGTYP in (''E01'', ''E03'', ''E04'') group by 1, 2, 3),   -- 30-12-2026: a bin number exists in more than one DC, the crate is taken from the DC of the DO
vh as (select left(CRATE, 10) C10, ltrim(MATNR, ''0'') ART, max(CRATE) CRATE from V2RETAIL.BRONZE.ZWM_ITEM_PUTWAY where length(CRATE) = 14 and CRATE rlike ''[0-9]+'' group by 1, 2),
hr as (select upper("Ecode") ECODE, max(trim("FULL NAME")) NAME from V2RETAIL.BRONZE.HRMS_EMP_MASTER group by 1),
r as (select n.VBELN, dl.DC, try_to_date(z.DO_DT, ''YYYYMMDD'') DO_DATE, try_to_date(substr(dl.ST, 1, 8), ''YYYYMMDD'') DO_START_DATE, dl.LAST_D DO_END_DATE,
             substr(dl.ST, 9, 2) || '':'' || substr(dl.ST, 11, 2) || '':'' || substr(dl.ST, 13, 2) DO_START_TIME,
             substr(dl.EN, 9, 2) || '':'' || substr(dl.EN, 11, 2) || '':'' || substr(dl.EN, 13, 2) DO_END_TIME,
             z.SITE, coalesce(fs.STORE_NM, t.NAME1) STORE_NM, c.CARD CARD_NO, c.IS_CARD, coalesce(nm.NAME, hr.NAME, ''-'') NAME, n.ART, coalesce(dv.DIV, mc.DIVISION, ''-'') as DIV, z.EBELN STO_NO,
             n.BIN, coalesce(vh.CRATE, cr.CRATE, ''-'') CRATE_NO, coalesce(li.MATKL, ma.MATKL) MC_NO, mc.MC_DESC, n.QTY, n.SCAN
      from V2RETAIL.PULSE.MSA_W_LN n join V2RETAIL.PULSE.MSA_W_DL dl on dl.VBELN = n.VBELN join V2RETAIL.PULSE.MSA_W_CARD c on c.VBELN = n.VBELN
      left join z on z.VBELN = n.VBELN left join V2RETAIL.BRONZE.T001W t on t.WERKS = z.SITE left join V2RETAIL.PULSE.MSA_LKP_STORE fs on fs.SITE = z.SITE
      left join V2RETAIL.PULSE.MSA_LKP_NAMES nm on nm.CARD = c.CARD left join hr on hr.ECODE = c.CARD
      left join li on li.VBELN = n.VBELN and li.ART = n.ART left join ma on ma.ART = n.ART
      left join V2RETAIL.BRONZE.ZMC_MASTER mc on mc.MATKL = coalesce(li.MATKL, ma.MATKL) left join V2RETAIL.PULSE.MSA_LKP_DIV dv on dv.ART_TY = left(n.ART, 4)
      left join cr on cr.PUR_DATE = least(dl.LAST_D, (select PD from V2RETAIL.PULSE.MSA_W_P)) and cr.LGPLA = n.BIN and cr.DC = dl.DC left join vh on vh.C10 = cr.CRATE and vh.ART = n.ART)
select * from r
;
create or replace table V2RETAIL.PULSE.MSA_DO_SCAN_DONE comment = ''DO vs scanning DONE (MSA format): DH24 / DW01 DOs picked from 1-Oct-2026 (and at least the previous cycle) up to the closing (CYCLE) whose picking started (partial scans allowed); one row per pick line. Rebuilt by SP_REFRESH_MSA_DO_SCAN.'' as
select VBELN::number DO_NO, DO_DATE, DO_START_DATE, DO_END_DATE, DO_START_TIME, DO_END_TIME, SITE, STORE_NM, CARD_NO, NAME, try_to_number(ART) ART, DIV, try_to_number(STO_NO) STO_NO,
       left(BIN, 2) SECTION_FLOOR, left(BIN, 1) SECTION, substr(BIN, 2, 1) FLOOR, BIN, CRATE_NO, iff(CRATE_NO = ''-'', ''-'', left(CRATE_NO, 2)) VENDOR_SITE,
       case when CRATE_NO = ''-'' then ''FLOOR BIN'' when left(CRATE_NO, 2) in (''51'', ''80'', ''70'', ''50'', ''60'') then ''VENDOR HU'' when left(CRATE_NO, 2) in (''10'', ''20'', ''00'') then ''RDC HU'' else ''NORMAL HU'' end MSA_HU_TYPE,
       try_to_number(MC_NO) MC_NO, MC_DESC, QTY DO_QTY, QTY NET_DO_QTY, SCAN, QTY - SCAN DIFF_QTY, iff(QTY > 0, round((QTY - SCAN) / QTY * 100, 1), 0) DIFF_PCT,
       iff(QTY > 0, round(SCAN / QTY * 100, 1), 0) ACH_PCT, iff(DC = ''DH24'' and not IS_CARD, ''BULK - DEVICE ID'', ''PICKING DONE'') REMARKS_MSA, DC,
       to_char(iff(day(DO_END_DATE) >= 26, date_from_parts(year(DO_END_DATE), month(DO_END_DATE), 26), dateadd(month, -1, date_from_parts(year(DO_END_DATE), month(DO_END_DATE), 26))), ''DD.MM'') || ''-'' ||
       to_char(dateadd(day, -1, dateadd(month, 1, iff(day(DO_END_DATE) >= 26, date_from_parts(year(DO_END_DATE), month(DO_END_DATE), 26), dateadd(month, -1, date_from_parts(year(DO_END_DATE), month(DO_END_DATE), 26))))), ''DD.MM.YYYY'') CYCLE, (select CD from V2RETAIL.PULSE.MSA_W_P) CLOSING_DATE,
       convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz REFRESHED_AT
from V2RETAIL.PULSE.MSA_W_DONE
order by DC, DO_END_DATE, DO_NO, BIN
;
-- PENDING: every line of the DOs SAP shows pending at the closing (LTAP lines + snapshot; scan / pending from SAP), plus the DOs moved out of DONE
create or replace transient table V2RETAIL.PULSE.MSA_W_PD as
with d as (select DC, VBELN from V2RETAIL.PULSE.MSA_W_PEND where VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_DL) group by 1, 2 having sum(PEN) > 0
            union all select DC, VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO where VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_DL) and VBELN not in (select VBELN from V2RETAIL.PULSE.MSA_W_PEND)),   -- live 26-11-2026: DOs created after the SAP snapshot
nd as (select VBELN from V2RETAIL.PULSE.V_MSA_X_NEW_DO),   -- picking not started yet (started DOs are in DONE)
lt as (select VBELN, ltrim(MATNR, ''0'') ART, VLPLA BIN, sum(VSOLM) QTY from V2RETAIL.PULSE.V_MSA_X_LTAP
       where VBELN in (select VBELN from d) and VLTYP <> ''V04'' and coalesce(VLPLA, '''') <> ''IN-TRANSIT'' group by 1, 2, 3),
sp as (select p.* from V2RETAIL.PULSE.MSA_W_PEND p join d on d.VBELN = p.VBELN and d.DC = p.DC),
p as (select coalesce(sp.VBELN, lt.VBELN) VBELN, coalesce(sp.ART, lt.ART) ART, coalesce(sp.BIN, lt.BIN) BIN, coalesce(sp.DO_QTY, lt.QTY) DO_QTY,
             coalesce(sp.SCAN, iff(nd.VBELN is null, lt.QTY, 0)) SCAN, greatest(coalesce(sp.PEN, iff(nd.VBELN is null, 0, lt.QTY)), 0) PEN, ''PICKING PEND'' REMARK   -- SAP shows a few negative pendings (over-scan): pending can''t be below 0
      from sp full join lt on lt.VBELN = sp.VBELN and lt.ART = sp.ART and lt.BIN = sp.BIN left join nd on nd.VBELN = coalesce(sp.VBELN, lt.VBELN)),
hd as (select VBELN, to_date(max(ERDAT), ''YYYYMMDD'') LAST_SCAN, min(STDATE || STTIME) ST, max(ERDAT || UZEIT) EN from V2RETAIL.PULSE.MSA_W_SC where VBELN in (select VBELN from d) group by 1),
z0 as (select VBELN, max(EBELN) EBELN, max(ERDAT) DO_DT, max(ZPLANT) SITE from V2RETAIL.BRONZE.ZSTODO_DATA where VBELN in (select VBELN from d) group by 1),
li as (select VBELN, ltrim(MATNR, ''0'') ART, max(MATKL) MATKL, max(VGBEL) VGBEL from V2RETAIL.PULSE.V_MSA_X_LIPS where VBELN in (select VBELN from d) group by 1, 2),
lv as (select VBELN, max(VGBEL) VGBEL from li group by 1),
z as (select d.VBELN, d.DC, coalesce(z0.EBELN, lv.VGBEL) EBELN, coalesce(z0.DO_DT, lk.ERDAT::varchar) DO_DT, coalesce(nullif(trim(z0.SITE), ''''), nullif(trim(e.SUBMI), ''''), nullif(ltrim(trim(lk.KUNNR), ''0''), '''')) SITE
      from d left join z0 on z0.VBELN = d.VBELN left join lv on lv.VBELN = d.VBELN left join V2RETAIL.PULSE.V_MSA_X_LIKP lk on lk.VBELN = d.VBELN
      left join V2RETAIL.BRONZE.EKKO e on e.EBELN = coalesce(z0.EBELN, lv.VGBEL)),
ma as (select ltrim(MATNR, ''0'') ART, max(MATKL) MATKL from V2RETAIL.BRONZE.MARA where ltrim(MATNR, ''0'') in (select ART from p) group by 1),
cr as (select LGPLA, decode(LGTYP, ''E01'', ''DH24'', ''E03'', ''DW01'', ''E04'', ''DK04'') DC, max(nullif(trim(CRATE), '''')) CRATE from V2RETAIL.BRONZE.ET_ZPBI_ZWM_BIN_MOC where PUR_DATE = (select PD from V2RETAIL.PULSE.MSA_W_P) and LGTYP in (''E01'', ''E03'', ''E04'') group by 1, 2),   -- 30-12-2026: as in DONE
vh as (select left(CRATE, 10) C10, ltrim(MATNR, ''0'') ART, max(CRATE) CRATE from V2RETAIL.BRONZE.ZWM_ITEM_PUTWAY where length(CRATE) = 14 and CRATE rlike ''[0-9]+'' group by 1, 2)
select p.VBELN, z.DC, try_to_date(z.DO_DT, ''YYYYMMDD'') DO_DATE, hd.LAST_SCAN SCAN_DATE, try_to_date(substr(hd.EN, 1, 8), ''YYYYMMDD'') DO_END_DATE,
       iff(hd.ST is null, null, substr(hd.ST, 9, 2) || '':'' || substr(hd.ST, 11, 2) || '':'' || substr(hd.ST, 13, 2)) DO_START_TIME,
       iff(hd.EN is null, null, substr(hd.EN, 9, 2) || '':'' || substr(hd.EN, 11, 2) || '':'' || substr(hd.EN, 13, 2)) DO_END_TIME,
       z.SITE, z.EBELN STO_NO, p.ART, p.BIN, coalesce(vh.CRATE, cr.CRATE) CRATE_NO, coalesce(li.MATKL, ma.MATKL) MC_NO, p.DO_QTY, p.SCAN, p.PEN, p.REMARK
from p join z on z.VBELN = p.VBELN left join hd on hd.VBELN = p.VBELN left join li on li.VBELN = p.VBELN and li.ART = p.ART left join ma on ma.ART = p.ART
left join cr on cr.LGPLA = p.BIN and cr.DC = z.DC left join vh on vh.C10 = cr.CRATE and vh.ART = p.ART
;
create or replace table V2RETAIL.PULSE.MSA_DO_SCAN_PENDING comment = ''DO vs scanning PENDING (MSA PEND format): every line of the DH24 / DW01 DOs SAP shows pending at the closing, picking not started (started DOs are in DONE); PERIOD = MTD (DO date from the 26th) or OLD. Rebuilt by SP_REFRESH_MSA_DO_SCAN.'' as
with hr as (select upper("Ecode") ECODE, max(trim("FULL NAME")) NAME from V2RETAIL.BRONZE.HRMS_EMP_MASTER group by 1),
pk as (select ltrim(MATNR, ''0'') ART, max(UMREZ) UMREZ from (select MATNR, UMREZ from V2RETAIL.BRONZE.MARM_PAK where MEINH = ''PAK'' union all select MATNR, UMREZ from V2RETAIL.BRONZE.ET_ZMM_MARM where MEINH = ''PAK'') group by 1)
select x.VBELN::number DO_NO, x.DO_DATE, x.SCAN_DATE, x.DO_END_DATE, x.DO_START_TIME, x.DO_END_TIME, x.SITE, coalesce(fs.STORE_NM, t.NAME1) STORE_NM,
       c.CARD CARD_NO, iff(c.CARD is null, null, coalesce(nm.NAME, hr.NAME, ''-'')) NAME, try_to_number(x.ART) ART, coalesce(dv.DIV, mc.DIVISION, ''-'') as DIV, try_to_number(x.STO_NO) STO_NO,
       left(x.BIN, 2) SECTION_FLOOR, left(x.BIN, 1) SECTION, substr(x.BIN, 2, 1) FLOOR, x.BIN, x.VBELN || ''_'' || x.ART || ''_'' || coalesce(x.BIN, '''') COMBO, coalesce(x.CRATE_NO, ''-'') CRATE_NO,
       try_to_number(x.MC_NO) MC_NO, mc.MC_DESC, coalesce(pk.UMREZ, 0) PACK_SIZE, x.DO_QTY, x.DO_QTY NET_DO_QTY, x.SCAN, x.PEN DIFF_QTY,
       iff(x.DO_QTY > 0, round(x.PEN / x.DO_QTY * 100, 1), 0) DIFF_PCT, iff(x.DO_QTY > 0, round(x.SCAN / x.DO_QTY * 100, 1), 0) ACH_PCT, x.REMARK REMARKS_MSA, x.DC,
       iff(x.DO_DATE >= (select CS from V2RETAIL.PULSE.MSA_W_P), ''MTD'', ''OLD'') PERIOD, (select CD from V2RETAIL.PULSE.MSA_W_P) CLOSING_DATE,
       convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz REFRESHED_AT
from V2RETAIL.PULSE.MSA_W_PD x left join V2RETAIL.PULSE.MSA_W_CARD c on c.VBELN = x.VBELN
left join V2RETAIL.BRONZE.T001W t on t.WERKS = x.SITE left join V2RETAIL.PULSE.MSA_LKP_STORE fs on fs.SITE = x.SITE
left join V2RETAIL.PULSE.MSA_LKP_NAMES nm on nm.CARD = c.CARD left join hr on hr.ECODE = c.CARD
left join V2RETAIL.BRONZE.ZMC_MASTER mc on mc.MATKL = x.MC_NO left join V2RETAIL.PULSE.MSA_LKP_DIV dv on dv.ART_TY = left(x.ART, 4) left join pk on pk.ART = x.ART
order by x.DC, PERIOD, x.DO_DATE, DO_NO, x.BIN
;
create or replace table V2RETAIL.PULSE.MSA_DO_SCAN_DASH comment = ''DO vs scanning dashboard: DONE + PENDING per DO x DIV with 0/value columns per report (V2Pulse dataset msa_do_scan). Rebuilt by SP_REFRESH_MSA_DO_SCAN.'' as
with u as (
  select ''DONE'' REPORT, DC, CLOSING_DATE, DO_START_DATE RPT_DATE,   -- DONE dated by DO start date like the MSA Excel (user 29-Oct-2026)
  DO_NO, DO_DATE, SITE, STORE_NM, CARD_NO, NAME, DIV, REMARKS_MSA, NET_DO_QTY QTY, SCAN, DIFF_QTY PEND from V2RETAIL.PULSE.MSA_DO_SCAN_DONE
  union all
  select ''PENDING'', DC, CLOSING_DATE, DO_DATE, DO_NO, DO_DATE, SITE, STORE_NM, CARD_NO, NAME, DIV, REMARKS_MSA, NET_DO_QTY, SCAN, DIFF_QTY from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING),
c as (select *, iff(day(RPT_DATE) >= 26, date_from_parts(year(RPT_DATE), month(RPT_DATE), 26), dateadd(month, -1, date_from_parts(year(RPT_DATE), month(RPT_DATE), 26))) CS from u)
select REPORT::varchar(30) REPORT, DC, CLOSING_DATE, RPT_DATE, DO_NO, DO_DATE, iff(REPORT = ''DONE'', RPT_DATE, null) DONE_DATE, iff(REPORT = ''PENDING'', DO_DATE, null) PEND_DO_DATE,
       iff(CS is null, ''NO DATE'', to_char(CS, ''DD.MM'') || ''-'' || to_char(dateadd(day, -1, dateadd(month, 1, CS)), ''DD.MM.YYYY'')) CYCLE,
       iff(REPORT = ''PENDING'', case when datediff(day, DO_DATE, CLOSING_DATE) <= 3 then ''0-3 DAYS'' when datediff(day, DO_DATE, CLOSING_DATE) <= 7 then ''4-7 DAYS''
           when datediff(day, DO_DATE, CLOSING_DATE) <= 15 then ''8-15 DAYS'' when datediff(day, DO_DATE, CLOSING_DATE) <= 30 then ''16-30 DAYS'' else ''ABOVE 30 DAYS'' end, null) AGEING,
       SITE, coalesce(SITE || '' '' || STORE_NM, SITE, ''-'') STORE,
       coalesce(nullif(trim(SITE), ''''), ''-'') STORE_CODE, coalesce(nullif(trim(STORE_NM), ''''), ''-'') STORE_NAME,   -- separate store code / name for the DO-wise table (user 12-Nov-2026)
       coalesce(CARD_NO, ''-'') CARD_NO, iff(CARD_NO is null, ''NOT SCANNED'', CARD_NO || '' '' || coalesce(NAME, ''-'')) PICKER, DIV as DIV, REMARKS_MSA,
       count(*) LINES, sum(QTY) DO_QTY, sum(SCAN) SCAN_QTY, sum(PEND) DIFF_QTY,
       iff(REPORT = ''DONE'', DO_NO, null) DONE_DO, iff(REPORT = ''PENDING'', DO_NO, null) PEND_DO, iff(REMARKS_MSA like ''NOT SCANNED%'', DO_NO, null) NOTSCAN_DO,
       iff(REPORT = ''PENDING'' and sum(SCAN) = 0, DO_NO, null) PEND_ZERO_SCAN_DO,
       iff(REPORT = ''DONE'', count(*), 0) DONE_LINES, iff(REPORT = ''DONE'', sum(QTY), 0) DONE_QTY, iff(REPORT = ''DONE'', sum(SCAN), 0) DONE_SCAN, iff(REPORT = ''DONE'', sum(PEND), 0) DONE_SHORT,
       -- picked DOs = DOs with any scan (DONE, or pending with some scanned qty); Picking ACH % = their scanned qty / their DO qty
       iff(REPORT = ''DONE'' or sum(sum(SCAN)) over (partition by REPORT, DO_NO) > 0, sum(QTY), 0) PICKED_QTY,
       iff(REPORT = ''DONE'' or sum(sum(SCAN)) over (partition by REPORT, DO_NO) > 0, sum(SCAN), 0) PICKED_SCAN,
       iff(REPORT = ''DONE'' or sum(sum(SCAN)) over (partition by REPORT, DO_NO) > 0, DO_NO, null) PICKED_DO,
       iff(REPORT = ''DONE'' or REMARKS_MSA like ''NOT SCANNED%'', sum(QTY), 0) CLOSED_QTY, iff(REPORT = ''DONE'' or REMARKS_MSA like ''NOT SCANNED%'', sum(SCAN), 0) CLOSED_SCAN,   -- every DO SAP has closed (picking over)
       iff(REPORT = ''DONE'' or REMARKS_MSA like ''NOT SCANNED%'', DO_NO, null) CLOSED_DO,
       iff(REPORT = ''PENDING'', count(*), 0) PEND_LINES, iff(REPORT = ''PENDING'', sum(QTY), 0) PEND_DO_QTY, iff(REPORT = ''PENDING'', sum(SCAN), 0) PEND_SCAN, iff(REPORT = ''PENDING'', sum(PEND), 0) PEND_QTY,
       iff(RPT_DATE is null, ''NO DATE'', to_char(RPT_DATE, ''YYYY-MM Mon'')) MONTH,   -- calendar month (DONE: DO start date, PENDING: DO date)
       null::varchar ART, null::varchar A_DO, null::varchar ART_MC, null::varchar PEND_TYPE, null::number A_PEND_DOS, null::number A_LINES, null::number A_DO_QTY, null::number A_SCAN_QTY, null::number A_PEND_QTY,
       convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz REFRESHED_AT
from c group by REPORT, DC, CLOSING_DATE, RPT_DATE, DO_NO, DO_DATE, CS, SITE, STORE_NM, CARD_NO, NAME, DIV, REMARKS_MSA
;
-- article rows for the dashboard (REPORT = ''PENDING ART''): DC x article x DO x pending type; only the A_* measures are filled
insert into V2RETAIL.PULSE.MSA_DO_SCAN_DASH (REPORT, DC, CLOSING_DATE, RPT_DATE, DO_DATE, MONTH, DIV, ART, A_DO, ART_MC, PEND_TYPE, A_PEND_DOS, A_LINES, A_DO_QTY, A_SCAN_QTY, A_PEND_QTY, REFRESHED_AT)
select ''PENDING ART'', DC, max(CLOSING_DATE), DO_DATE, DO_DATE, iff(DO_DATE is null, ''NO DATE'', to_char(DO_DATE, ''YYYY-MM Mon'')), max(DIV), ART::varchar, DO_NO::varchar, max(MC_DESC),
       iff(REMARKS_MSA like ''NOT SCANNED%'', ''CLOSED IN SAP - LINES NOT SCANNED'', ''OPEN IN SAP''),
       count(distinct DO_NO), count(*), sum(DO_QTY), sum(SCAN), sum(DIFF_QTY), convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz
from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING where DIFF_QTY > 0
group by DC, DO_DATE, ART, DO_NO, iff(REMARKS_MSA like ''NOT SCANNED%'', ''CLOSED IN SAP - LINES NOT SCANNED'', ''OPEN IN SAP'')
;
-- article-wise pending (user 28-Oct-2026), one row per DC x article x DO (DO number added on request)
create or replace table V2RETAIL.PULSE.MSA_DO_SCAN_PEND_ART comment = ''DO vs scanning PENDING by article and DO (DC x article x DO), V2Pulse report scm-msa-do-scan-pend-art. Rebuilt by SP_REFRESH_MSA_DO_SCAN.'' as
select DC, ART, max(DIV) as DIV, max(MC_NO) MC_NO, max(MC_DESC) MC_DESC, max(PACK_SIZE) PACK_SIZE, DO_NO, max(DO_DATE) DO_DATE, max(SITE) SITE, max(STORE_NM) STORE_NM, max(STO_NO) STO_NO,
       iff(max(REMARKS_MSA) like ''NOT SCANNED%'', ''CLOSED IN SAP - LINES NOT SCANNED'', ''OPEN IN SAP'') PEND_TYPE,
       count(*) LINES, listagg(distinct BIN, '', '') within group (order by BIN) BINS, sum(DO_QTY) DO_QTY, sum(SCAN) SCAN_QTY, sum(DIFF_QTY) PEND_QTY,
       iff(sum(DO_QTY) > 0, round(sum(DIFF_QTY) / sum(DO_QTY) * 100, 1), 0) PEND_PCT, max(SCAN_DATE) LAST_SCAN_DATE,
       datediff(day, max(DO_DATE), max(CLOSING_DATE)) AGE_DAYS, max(CLOSING_DATE) CLOSING_DATE,
       convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz REFRESHED_AT
from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING where DIFF_QTY > 0
group by DC, ART, DO_NO
order by PEND_QTY desc;
drop table if exists V2RETAIL.PULSE.MSA_W_SC;
call V2RETAIL.PULSE.SP_MSAX_DH24_REFRESH();   -- V2Pulse page /do-vs-scanning (build_msax_sql.py)
return ''closing '' || (select CD::string from V2RETAIL.PULSE.MSA_W_P) || '': DONE '' || (select count(*) from V2RETAIL.PULSE.MSA_DO_SCAN_DONE) || '' lines, PENDING '' || (select count(*) from V2RETAIL.PULSE.MSA_DO_SCAN_PENDING) || '' lines'';
end;
';