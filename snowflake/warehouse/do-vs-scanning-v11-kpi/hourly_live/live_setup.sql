-- DO vs Scanning / DO Pending hourly live layer (user 26-11-2026). Run as DATA_PLATFORM_ADMIN.
-- Live SAP rows newer than the nightly BRONZE copy are kept in PULSE.LIVE_MSA_*; the V_MSA_X_* views = BRONZE + those rows
-- (only rows past the BRONZE cutoff, so no double counting after the nightly load).
create table if not exists V2RETAIL.PULSE.LIVE_MSA_HU_BIN (VBELN varchar, MATNR varchar, LGPLA varchar, HHT_USER varchar, MENGE varchar, ERDAT varchar, UZEIT varchar,
  STDATE varchar, STTIME varchar, WERKS varchar, EXIDV varchar, POSNR varchar, PULLED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.LIVE_MSA_LTAP (LGNUM varchar, TANUM varchar, TAPOS varchar, WERKS varchar, MATNR varchar, VLTYP varchar, VLPLA varchar,
  NLTYP varchar, NLPLA varchar, VSOLM varchar, VBELN varchar, QDATU varchar, QZEIT varchar, PULLED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.LIVE_MSA_LIKP (VBELN varchar, VSTEL varchar, KUNNR varchar, LFART varchar, ERDAT varchar, ERZET varchar, WBSTK varchar, PULLED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.LIVE_MSA_LIPS (VBELN varchar, POSNR varchar, MATNR varchar, MATKL varchar, VGBEL varchar, WERKS varchar, LGORT varchar, LFIMG varchar, PULLED_AT timestamp_ntz);
create table if not exists V2RETAIL.PULSE.LIVE_MSA_META (RUN_AT timestamp_ntz, PULL_TO timestamp_ntz, HB_ROWS number, LTAP_ROWS number, LIKP_ROWS number, LIPS_ROWS number,
  SAP_SECS number(10,1), SF_SECS number(10,1), NOTE varchar);

create or replace view V2RETAIL.PULSE.V_MSA_X_HU_BIN comment = 'BRONZE.ZWM_HU_BIN + live SAP scans after its last scan time (PULSE.LIVE_MSA_HU_BIN, hourly 07-22 IST)' as
select VBELN, MATNR, LGPLA, HHT_USER, MENGE, ERDAT, UZEIT, STDATE, STTIME from V2RETAIL.BRONZE.ZWM_HU_BIN
union all
select VBELN, MATNR, LGPLA, HHT_USER, MENGE, ERDAT, UZEIT, STDATE, STTIME from V2RETAIL.PULSE.LIVE_MSA_HU_BIN
where ERDAT || UZEIT > (select max(ERDAT || UZEIT) from V2RETAIL.BRONZE.ZWM_HU_BIN where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD'));

create or replace view V2RETAIL.PULSE.V_MSA_X_LTAP comment = 'BRONZE.LTAP + live SAP TOs (LGNUM V2R, DH24/DW01) numbered after its last TO (PULSE.LIVE_MSA_LTAP)' as
select LGNUM, TANUM, TAPOS, WERKS, MATNR, VLTYP, VLPLA, NLTYP, VSOLM, VBELN, QDATU from V2RETAIL.BRONZE.LTAP
union all
select LGNUM, TANUM, TAPOS, WERKS, MATNR, VLTYP, VLPLA, NLTYP, VSOLM, VBELN, QDATU from V2RETAIL.PULSE.LIVE_MSA_LTAP
where try_to_number(TANUM) > (select max(try_to_number(TANUM)) from V2RETAIL.BRONZE.LTAP where LGNUM = 'V2R');

create or replace view V2RETAIL.PULSE.V_MSA_X_LIKP comment = 'BRONZE.LIKP + live SAP DH24/DW01 DOs created after its last DO (PULSE.LIVE_MSA_LIKP)' as
select VBELN, VSTEL, KUNNR, LFART, ERDAT, ERZET, WBSTK from V2RETAIL.BRONZE.LIKP
union all
select VBELN, VSTEL, KUNNR, LFART, ERDAT, ERZET, WBSTK from V2RETAIL.PULSE.LIVE_MSA_LIKP
where ERDAT || ERZET > (select max(ERDAT || ERZET) from V2RETAIL.BRONZE.LIKP where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD'));

create or replace view V2RETAIL.PULSE.V_MSA_X_LIPS comment = 'BRONZE.LIPS + lines of the live SAP DOs in V_MSA_X_LIKP (PULSE.LIVE_MSA_LIPS)' as
select VBELN, MATNR, MATKL, VGBEL, WERKS from V2RETAIL.BRONZE.LIPS
union all
select VBELN, MATNR, MATKL, VGBEL, WERKS from V2RETAIL.PULSE.LIVE_MSA_LIPS
where VBELN in (select VBELN from V2RETAIL.PULSE.LIVE_MSA_LIKP
                where ERDAT || ERZET > (select max(ERDAT || ERZET) from V2RETAIL.BRONZE.LIKP where ERDAT >= to_char(dateadd(day, -10, current_date()), 'YYYYMMDD')));

-- DOs whose TO was created after the BRONZE copy and that are not in the latest SAP pending snapshot: new DOs since the closing
create or replace view V2RETAIL.PULSE.V_MSA_X_NEW_DO comment = 'DH24/DW01 DOs with live SAP TO lines (after BRONZE.LTAP) not in the latest ZWM_PICKING_PEN_PRD_RFC snapshot' as
select max(WERKS) DC, VBELN from V2RETAIL.PULSE.LIVE_MSA_LTAP
where try_to_number(TANUM) > (select max(try_to_number(TANUM)) from V2RETAIL.BRONZE.LTAP where LGNUM = 'V2R')
  and WERKS in ('DH24', 'DW01') and coalesce(VBELN, '') <> '' and coalesce(VLTYP, '') <> 'V04'
  and VBELN not in (select DEST_BIN from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC
                    where PUR_DATE = (select max(PUR_DATE) from V2RETAIL.BRONZE.ZWM_PICKING_PEN_PRD_RFC where PLANT in ('DH24', 'DW01') and PUR_DATE <= current_date())
                      and DEST_BIN is not null)
group by VBELN;
