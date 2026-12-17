CREATE OR REPLACE PROCEDURE "SP_RDC_BLANK_BINTYPE"()
RETURNS VARCHAR
LANGUAGE SQL
EXECUTE AS CALLER
AS '
begin
create or replace temporary table T_BLANK_BIN as
select iff(LGTYP = ''E01'', ''DH24'', ''DW01'') as RDC_CD, LGTYP, LGPLA, coalesce(KOBER, '''') as KOBER, KZLER, UNAME, LAEDT, BDATU, BTANR
from V2RETAIL.BRONZE.LAGP
where LGNUM = ''V2R'' and LGTYP in (''E01'', ''E03'') and coalesce(trim(LPTYP), '''') = ''''
  and coalesce(KOBER, '''') not in (''BLK'', ''BLF'')
qualify row_number() over (partition by LGTYP, LGPLA order by LAEDT desc nulls last) = 1;

create or replace temporary table T_STK as
select b.RDC_CD, b.LGTYP, b.LGPLA, ltrim(q.MATNR, ''0'') as ART, max(q.LGORT) as LGORT,
       sum(try_to_number(q.GESME, 18, 3)) as QTY, max(q.WDATU) as WDATU
from V2RETAIL.BRONZE.LQUA q
join T_BLANK_BIN b on q.LGNUM = ''V2R'' and q.LGTYP = b.LGTYP and q.LGPLA = b.LGPLA
group by 1, 2, 3, 4 having sum(try_to_number(q.GESME, 18, 3)) > 0;

create or replace temporary table T_IN as
select p.NLTYP, p.NLPLA, p.TANUM, p.VLTYP, p.VLPLA, p.QDATU, p.QNAME
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = ''V2R'' and p.NLTYP = s.LGTYP and p.NLPLA = s.LGPLA
qualify row_number() over (partition by p.NLTYP, p.NLPLA order by p.QDATU desc nulls last, p.TANUM desc) = 1;

create or replace temporary table T_GRT as
select p.VLTYP, p.VLPLA, max(p.QDATU) as GRT_DATE
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = ''V2R'' and p.VLTYP = s.LGTYP and p.VLPLA = s.LGPLA
where p.NLTYP in (''V05'', ''V06'') and p.QDATU >= ''20260831''
group by 1, 2;

create or replace temporary table T_V11 as
select p.NLTYP, p.NLPLA, max(p.QDATU) as V11_DATE
from V2RETAIL.BRONZE.LTAP p
join (select distinct LGTYP, LGPLA from T_STK) s on p.LGNUM = ''V2R'' and p.NLTYP = s.LGTYP and p.NLPLA = s.LGPLA
where p.VLTYP = ''V11''
group by 1, 2;

create or replace temporary table T_TO as
select TANUM, BWLVS, BNAME from V2RETAIL.BRONZE.LTAK
where LGNUM = ''V2R'' and TANUM in (select BTANR from T_BLANK_BIN where LGPLA in (select LGPLA from T_STK) union select TANUM from T_IN)
qualify row_number() over (partition by TANUM order by _LOADED_AT desc) = 1;

create or replace table V2RETAIL.GOLD.RDC_BLANK_BINTYPE_STK as
with price as (
    select BWKEY, MATNR as ART, try_to_number(VERPR, 18, 3) / nullif(try_to_number(PEINH), 0) as MAP
    from V2RETAIL.BRONZE.MBEW where BWKEY in (''DH24'', ''DW01'') and coalesce(BWTAR, '''') = ''''
    qualify row_number() over (partition by BWKEY, MATNR order by TIMESTAMP desc) = 1
), art as (
    select VAR_ARTICLE_TXT as ART, SEG, DIV, SUB_DIV, MAJ_CAT, GEN_ART_NUMBER_TXT as GEN_ART, ARTICLE_DESC, MRP, SIZE_1
    from V2RETAIL.SILVER.V_VAR_ARTICLE_MASTER
    qualify row_number() over (partition by VAR_ARTICLE_TXT order by MODIFY_DATE desc nulls last) = 1
), bin_tot as (
    select LGTYP, LGPLA, sum(QTY) as BIN_QTY, count(*) as BIN_ARTS from T_STK group by 1, 2
), x as (
select s.RDC_CD, iff(s.RDC_CD = ''DH24'', ''FRK-RDC'', ''KOL-RDC'') as RDC, s.LGTYP as STORAGE_TYPE, s.LGORT as SLOC,
       iff(s.LGPLA rlike ''^[A-Z][0-9]-[0-9]{4}-.*'', substr(s.LGPLA, 2, 1), ''BLANK'') as FLOOR,
       iff(s.LGPLA rlike ''^[A-Z][0-9]-[0-9]{4}-.*'', left(s.LGPLA, 1), ''BLANK'') as SECTION,
       s.LGPLA as BIN, coalesce(nullif(b.KOBER, ''''), ''BLANK'') as PICK_AREA,
       case b.KOBER when ''F01'' then ''F1'' when ''G01'' then ''G1'' else ''NOT KNOWN'' end as EXPECTED_BIN_TYPE,
       coalesce(a.SEG, ''BLANK'') as SEGMENT, coalesce(a.DIV, ''BLANK'') as DIVISION, coalesce(a.SUB_DIV, ''BLANK'') as SUB_DIVISION,
       coalesce(a.MAJ_CAT, ''BLANK'') as MAJ_CATEGORY, a.GEN_ART as GEN_ARTICLE, s.ART as ARTICLE, a.ARTICLE_DESC, a.SIZE_1 as SIZE, a.MRP,
       s.QTY as STK_QTY, round(s.QTY * coalesce(p.MAP, 0), 2) as STK_VAL, bt.BIN_QTY as BIN_STK_QTY, bt.BIN_ARTS as BIN_ARTICLES,
       to_varchar(try_to_date(b.BDATU, ''YYYYMMDD''), ''YYYY-MM-DD'') as LAST_MOVEMENT_DATE,
       datediff(''day'', try_to_date(b.BDATU, ''YYYYMMDD''), current_date()) as DAYS_SINCE_LAST_MOVEMENT,
       ltrim(b.BTANR, ''0'') as LAST_TO, lt.BWLVS as LAST_TO_MVT, lt.BWLVS || '' '' || coalesce(lm.LBWAT, '''') as LAST_TO_MOVEMENT,
       lt.BNAME as LAST_TO_USER,
       to_varchar(try_to_date(i.QDATU, ''YYYYMMDD''), ''YYYY-MM-DD'') as LAST_PUTAWAY_DATE, ltrim(i.TANUM, ''0'') as LAST_PUTAWAY_TO,
       it.BWLVS || '' '' || coalesce(im.LBWAT, '''') as LAST_PUTAWAY_MOVEMENT, i.VLTYP || '' / '' || i.VLPLA as PUTAWAY_FROM,
       coalesce(nullif(i.QNAME, ''''), it.BNAME) as PUTAWAY_USER,
       case when i.VLTYP = ''V11'' then ''MSA -> pick bin putaway (HHT, V11 to '' || s.LGTYP || '')''
            when i.VLTYP = ''V04'' then ''Re-putaway from V04 (inventory / pick return, HHT)''
            when i.VLTYP in (''E01'', ''E03'', ''G01'', ''G03'') then ''Bin to bin transfer (HHT / LT01)''
            when i.VLTYP = ''V01'' then ''Putaway from V01 (GRC area)''
            when i.VLTYP is null then ''No putaway TO found''
            else ''Putaway from '' || i.VLTYP end as PUTAWAY_PROCESS,
       case when coalesce(nullif(i.QNAME, ''''), it.BNAME) = ''BATCHUSER'' then ''HHT / RFC (BATCHUSER)''
            when coalesce(nullif(i.QNAME, ''''), it.BNAME) ilike ''%SCAN%'' then ''HHT scanner user''
            when coalesce(nullif(i.QNAME, ''''), it.BNAME) ilike ''SCM_HO%'' or coalesce(nullif(i.QNAME, ''''), it.BNAME) = ''POWERBI'' then ''Portal RFC user''
            when coalesce(nullif(i.QNAME, ''''), it.BNAME) ilike ''%INV%'' then ''Inventory team''
            when i.TANUM is null then ''NA''
            else ''SAP dialog user'' end as PUTAWAY_CHANNEL,
       to_varchar(try_to_date(g.GRT_DATE, ''YYYYMMDD''), ''YYYY-MM-DD'') as LAST_BIN_GRT_PICK_DATE,
       b.UNAME as BIN_MASTER_CHANGED_BY, to_varchar(try_to_date(b.LAEDT, ''YYYYMMDD''), ''YYYY-MM-DD'') as BIN_MASTER_CHANGED_ON,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, ''0'') then ''MSA STOCK TAKE (V11) SAVE CLEARED BIN TYPE''
            when g.GRT_DATE is not null then ''BIN-GRT HHT PICK CLEARED BIN TYPE''
            else ''OTHER / NOT TRACED'' end as BLANK_REASON,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, ''0'')
            then ''HHT MSA stock-take save (RFC FM ZWM_RFC_STOCK_TAKE_SAVE_V11, user BATCHUSER) puts V11 stock into the bin with a 999 TO and overwrites the bin master with LPTYP = bin type sent by HHT; HHT sends none, so LPTYP becomes blank. Last V11 save into bin '' || to_varchar(try_to_date(v.V11_DATE, ''YYYYMMDD''), ''DD-MM-YYYY'') || ''.''
            when g.GRT_DATE is not null
            then ''HHT BIN-GRT pick save (RFC FM ZBIN_GRT_DATA_SAVE, live since 31-08-2026) blanks LPTYP of every picked bin; putaway does not set it back. Last BIN-GRT pick '' || to_varchar(try_to_date(g.GRT_DATE, ''YYYYMMDD''), ''DD-MM-YYYY'') || ''.''
            else ''No V11 stock-take save or BIN-GRT pick found on this bin. Bin master last changed by '' || coalesce(b.UNAME, ''?'') || '' on '' || coalesce(to_varchar(try_to_date(b.LAEDT, ''YYYYMMDD''), ''DD-MM-YYYY''), ''?'') || '' (bin created via ZLS01 without bin type, or type removed manually).'' end as REASON_DETAIL,
       case when v.V11_DATE is not null and v.V11_DATE >= coalesce(g.GRT_DATE, ''0'') then ''HHT MSA STOCK TAKE V11 (FM ZWM_RFC_STOCK_TAKE_SAVE_V11)''
            when g.GRT_DATE is not null then ''HHT BIN-GRT PICK (FM ZBIN_GRT_DATA_SAVE)''
            else ''NOT TRACED ('' || coalesce(b.UNAME, ''?'') || '')'' end as CLEARED_BY_PROCESS_TCODE,
       to_varchar(try_to_date(v.V11_DATE, ''YYYYMMDD''), ''YYYY-MM-DD'') as LAST_V11_SAVE_DATE,
       ''Set bin type '' || case b.KOBER when ''F01'' then ''F1'' when ''G01'' then ''G1'' else ''F1/G1'' end || '' via ZWM_LS02_UPD (Excel) or LS02N'' as FIX,
       s.RDC_CD || ''|'' || s.LGPLA as RDC_BIN,
       to_varchar(convert_timezone(''Asia/Kolkata'', current_timestamp()), ''DD-MM-YYYY HH24:MI'') as LAST_REFRESHED
from T_STK s
join T_BLANK_BIN b on b.LGTYP = s.LGTYP and b.LGPLA = s.LGPLA
join bin_tot bt on bt.LGTYP = s.LGTYP and bt.LGPLA = s.LGPLA
left join art a on a.ART = s.ART
left join price p on p.BWKEY = s.RDC_CD and p.ART = s.ART
left join T_TO lt on lt.TANUM = b.BTANR
left join V2RETAIL.GOLD.WM_MVT_TYPE_V2R lm on lm.BWLVS = lt.BWLVS
left join T_IN i on i.NLTYP = s.LGTYP and i.NLPLA = s.LGPLA
left join T_TO it on it.TANUM = i.TANUM
left join V2RETAIL.GOLD.WM_MVT_TYPE_V2R im on im.BWLVS = it.BWLVS
left join T_GRT g on g.VLTYP = s.LGTYP and g.VLPLA = s.LGPLA
left join T_V11 v on v.NLTYP = s.LGTYP and v.NLPLA = s.LGPLA
)
select * from x;
return ''ok'';
end;
';