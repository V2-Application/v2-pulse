CREATE OR REPLACE PROCEDURE "SP_REFRESH_INV_MRST_MIS"("DAYS_BACK" NUMBER(38,0))
RETURNS VARCHAR
LANGUAGE SQL
COMMENT='V2Pulse Company inventory (PULSE.INV_MRST_MIS_DAY), rebuilt for every SNAP_DATE of INV_MRST_VERT_DAY in the last DAYS_BACK days from BRONZE.DAY_WISE_ST_VAR_STOCK (latest DT <= date per store x KPI). Basis = MIS MR-DC-MJ TTL-CO STK-V (same as the Inventory Summary CO-TTL), since 18-Nov-2026 (was MR-ST-MJ). STORE side: stores ST_TYP STORE with status ACT or UPC, store-report article types, division not null, APP+GM (no MKT), SLoc 0001/0002/0004/0005/0006/0009/0017 + store 0099 in-transit + hub PRD fresh (F_HUBPRD); no hub PRD GRT, no DH24/DW01 PRD. DC side = MIS MR-DC-MJ: DH24/DW01/DK04, APP+GM, MSA F1/G1 bins + GRT G01/G03/G04 (DH24, DW01 only) + WM types V01/V04-V11/V15/V16 + 0032 + DC 0099 in-transit. Month plan (from INV_MRST_VERT_DAY) on the store 0001 row. Backup of the old DDL: PULSE.BAK_PROC_DDL.'
EXECUTE AS OWNER
AS '
declare
    n number; src_max date; now_ist timestamp_ntz; dl varchar;
begin
    now_ist := convert_timezone(''Asia/Kolkata'', current_timestamp())::timestamp_ntz;
    select max(DT) into :src_max from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK;

    create or replace temporary table MIS_DATES as
    select distinct SNAP_DATE D from V2RETAIL.PULSE.INV_MRST_VERT_DAY
    where SNAP_DATE >= dateadd(day, -1 * coalesce(:DAYS_BACK, 3), current_date()) and SNAP_DATE <= :src_max;

    select count(*), listagg(to_varchar(D), '','') within group (order by D) into :n, :dl from MIS_DATES;
    if (n = 0) then return ''SKIP: no snapshot date with source stock (source max '' || to_varchar(src_max) || '')''; end if;

    create or replace temporary table MIS_PT as
    select trim(ST_CD) ST_CD, trim(nvl(ST_TYP, '''')) ST_TYP, trim(nvl(ST_STAT, '''')) ST_STAT
    from V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER qualify row_number() over (partition by trim(ST_CD) order by UPDATED_AT desc nulls last) = 1;

    create or replace temporary table MIS_STG as
    with kp as (
        select distinct ST_CD, KPI, DT from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK
        where KPI in (''0001'',''0002'',''0004'',''0005'',''0006'',''0009'',''0017'',''0099'',''F_HUBPRD'',''LQB_F1'',''LQB_G1'',
                      ''V2R_G01'',''V2R_G03'',''V2R_G04'',''V2R_V01'',''V2R_V04'',''V2R_V05'',''V2R_V06'',''V2R_V07'',''V2R_V08'',''V2R_V09'',
                      ''V2R_V10'',''V2R_V11'',''V2R_V15'',''V2R_V16'',''0032'')
          and DT <= (select max(D) from MIS_DATES)),
    lat as (select d.D, k.ST_CD, k.KPI, max(k.DT) DT from kp k join MIS_DATES d on k.DT <= d.D group by 1, 2, 3),
    pv as (select try_to_number(ARTICLE_NUMBER) AN, ARTICLE_TYPE, DIVISION, MAJOR_CATEGORY_DESCRIPTION, SEGMENT, SUB_DIVISION
           from V2RETAIL.AKS_SILVER.SLV_PRODUCT_MASTER_SNAP qualify row_number() over (partition by try_to_number(ARTICLE_NUMBER) order by ARTICLE_CREATION_DATE desc nulls last) = 1),
    r0 as (
        select lat.D, trim(f.ST_CD) SC, f.KPI, pt.ST_TYP, pt.ST_STAT,
               pv.DIVISION DIVN, pv.SUB_DIVISION SUBDIVN, coalesce(pv.MAJOR_CATEGORY_DESCRIPTION, f.MAJ_CAT) MJN, coalesce(pv.SEGMENT, f.SEG) SEGN,
               upper(trim(to_varchar(pv.ARTICLE_TYPE))) ATYP, upper(trim(to_varchar(sm.ST_STAT))) SMSTAT, upper(trim(to_varchar(sm.RDC_CD))) RDC,
               f.STOCK_Q, f.STOCK_V
        from V2RETAIL.BRONZE.DAY_WISE_ST_VAR_STOCK f
        join lat on lat.ST_CD = f.ST_CD and lat.KPI = f.KPI and lat.DT = f.DT
        left join V2RETAIL.AKS_SILVER.SLV_MIS_STORE_MASTER sm on trim(sm.ST_CD) = trim(f.ST_CD)
        left join MIS_PT pt on pt.ST_CD = trim(f.ST_CD)
        left join pv on pv.AN = f.ARTICLE_NUMBER
        where (SMSTAT <> ''IN-ACT'' or sm.ST_STAT is null)),
    r as (
        select r0.*,
          (ST_TYP = ''STORE'' and ST_STAT in (''ACT'',''UPC'') and DIVN is not null and SEGN in (''APP'',''GM'')
           and ATYP in (''1110'',''1111'',''1112'',''1113'',''1114'',''1115'',''1116'',''1120'',''1121'',''1122'',''1123'',''1124'',''1125'',''1130'',''1131'',''1132'',''1133'',''1134'',''1135'',''1210'',''1211'',''1212'',''1213'',''1215'',''1220'',''1230'',''1231'',''1232'',''1233'',''1240'',''1241'',''1242'',''1243'',''1250'',''1251'',''1260'',''1264'',''1265'',''1510'',''1511'',''1512'',''1513'',''1516'',''1518'')) OK_ST,
          (SC in (''DH24'',''DW01'',''DK04'') and RDC in (''DH24'',''DW01'',''DK04'') and SEGN in (''APP'',''GM'')
           and ATYP in (''1110'',''1111'',''1112'',''1113'',''1114'',''1115'',''1116'',''1120'',''1121'',''1122'',''1123'',''1124'',''1125'',''1130'',''1131'',''1132'',''1133'',''1134'',''1135'',''1210'',''1211'',''1212'',''1213'',''1215'',''1220'',''1230'',''1240'',''1232'',''1231'',''1260'',''1251'',''1250'',''1243'',''1242'',''1241'',''1264'',''1265'',''1310'',''1311'',''1313'',''1510'',''1511'',''1512'',''1513'',''1516'',''1518'',''1233'')) OK_DC
        from r0),
    b as (
        select r.*,
          case when OK_ST and KPI in (''0001'',''0002'',''0004'',''0005'',''0006'',''0009'',''0017'') then KPI
               when OK_ST and KPI = ''0099'' then ''ST-INT''
               when OK_ST and KPI = ''F_HUBPRD'' then ''HUB-PRD''
               when OK_ST and KPI = ''G_HUBPRD'' then ''HUB-PRD-GRT''
               when OK_ST and KPI in (''DH24_PRD'',''DW01_PRD'') then replace(KPI, ''_'', ''-'')
               when OK_DC and KPI = ''LQB_F1'' then ''MSA-V02''
               when OK_DC and KPI = ''LQB_G1'' then ''PRO-GRT''
               when OK_DC and SC in (''DH24'',''DW01'') and KPI in (''V2R_G01'',''V2R_G03'',''V2R_G04'') then ''GRT-'' || right(KPI, 3)
               when OK_DC and KPI like ''V2R_V%'' then right(KPI, 3)
               when OK_DC and KPI = ''0032'' then ''0032''
               when OK_DC and ST_TYP = ''DC'' and KPI = ''0099'' then ''DC-ST-INT'' end BKT,
          iff(OK_ST and ST_STAT = ''UPC'', ''Upcoming'', ''Active'') STLBL
        from r where OK_ST or OK_DC)
    select D SNAP_DATE, SC STORE_CODE, SEGN, DIVN, SUBDIVN, MJN, BKT,
           iff(BKT in (''MSA-V02'',''PRO-GRT'',''0032'',''DC-ST-INT'') or BKT like ''GRT-%'' or BKT like ''V%'', ''DC'', ''STORE'') MIS_SIDE, STLBL,
           sum(STOCK_Q) MIS_CL_Q, sum(STOCK_V) MIS_CL_V,
           sum(iff(STOCK_Q < 0, STOCK_Q, 0)) MIS_NEG_Q, sum(iff(STOCK_V < 0, STOCK_V, 0)) MIS_NEG_V
    from b where BKT is not null
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9;

    create or replace temporary table MIS_PLAN as
    select v.SNAP_DATE, v.STORE_CODE, v.MJ, any_value(v.SEG) SEGN, any_value(v."DIV") DIVN, any_value(v.SUB_DIV) SUBDIVN,
           any_value(iff(a.ST_STAT = ''UPC'', ''Upcoming'', ''Active'')) STLBL,
           sum(v.PL_SALE_Q) PSQ, sum(v.PL_SALE_V) PSV, sum(v.PL_DISP_Q) PDQ, sum(v.PL_DISP_V) PDV
    from V2RETAIL.PULSE.INV_MRST_VERT_DAY v
    join MIS_PT a on a.ST_CD = v.STORE_CODE and a.ST_TYP = ''STORE'' and a.ST_STAT in (''ACT'',''UPC'')
    where v.SNAP_DATE in (select D from MIS_DATES) and (v.PL_DISP_Q is not null or v.PL_SALE_Q is not null)
    group by 1, 2, 3;

    create or replace temporary table MIS_FIN as
    select SNAP_DATE, STORE_CODE, SEGN, DIVN, SUBDIVN, MJN, BKT, MIS_SIDE, STLBL, MIS_CL_Q, MIS_CL_V, MIS_NEG_Q, MIS_NEG_V,
           null::float PSQ, null::float PSV, null::float PDQ, null::float PDV, null::number(38,3) PCQ, null::float PSH, null::float PEX
    from MIS_STG where BKT <> ''0001''
    union all
    select coalesce(s.SNAP_DATE, p.SNAP_DATE), coalesce(s.STORE_CODE, p.STORE_CODE), coalesce(s.SEGN, p.SEGN), coalesce(s.DIVN, p.DIVN),
           coalesce(s.SUBDIVN, p.SUBDIVN), coalesce(s.MJN, p.MJ), ''0001'', ''STORE'', coalesce(s.STLBL, p.STLBL),
           nvl(s.Q, 0), nvl(s.V, 0), nvl(s.NQ, 0), nvl(s.NV, 0),
           p.PSQ, p.PSV, p.PDQ, p.PDV,
           iff(p.PDQ is not null, nvl(s.Q, 0), null),
           iff(p.PDQ is not null, greatest(p.PDQ - nvl(s.Q, 0), 0), null),
           iff(p.PDQ is not null, greatest(nvl(s.Q, 0) - p.PDQ, 0), null)
    from (select SNAP_DATE, STORE_CODE, MJN, any_value(SEGN) SEGN, any_value(DIVN) DIVN, any_value(SUBDIVN) SUBDIVN, any_value(STLBL) STLBL,
                 sum(MIS_CL_Q) Q, sum(MIS_CL_V) V, sum(MIS_NEG_Q) NQ, sum(MIS_NEG_V) NV
          from MIS_STG where BKT = ''0001'' group by 1, 2, 3) s
    full outer join MIS_PLAN p on p.SNAP_DATE = s.SNAP_DATE and p.STORE_CODE = s.STORE_CODE and p.MJ = s.MJN;

    create or replace temporary table MIS_ATTR as
    select STORE_CODE, STORE_NAME, STORE_FULL_NAME, PLANT_TYPE, STATE, ZONE_CODE, REGION_CODE, CLUSTER_CODE, CLUSTER_HEAD_NAME, SM_REGION
    from V2RETAIL.PULSE.INV_MRST_VERT_DAY
    where SNAP_DATE >= dateadd(day, -45, current_date())
    qualify row_number() over (partition by STORE_CODE order by SNAP_DATE desc, STORE_NAME nulls last) = 1;

    select count(*) into :n from MIS_FIN;
    begin transaction;
    delete from V2RETAIL.PULSE.INV_MRST_MIS_DAY where SNAP_DATE in (select D from MIS_DATES);
    insert into V2RETAIL.PULSE.INV_MRST_MIS_DAY
        (SNAP_DATE, STORE_CODE, STORE_NAME, STORE_FULL_NAME, STORE_STATUS, PLANT_TYPE, STATE, ZONE_CODE, REGION_CODE, CLUSTER_CODE,
         CLUSTER_HEAD_NAME, SM_REGION, SEG, "DIV", SUB_DIV, MJ, SRC, LEG, SLOC, SLOC_DESC,
         MIS_CL_Q, MIS_CL_V, MIS_NEG_Q, MIS_NEG_V, MIS_SIDE,
         PL_SALE_Q, PL_SALE_V, PL_DISP_Q, PL_DISP_V, PL_CL_Q, PL_SHORT_Q, PL_EXCESS_Q, SRC_BUILT_AT, LOADED_AT)
    select s.SNAP_DATE, s.STORE_CODE, a.STORE_NAME, a.STORE_FULL_NAME, s.STLBL,
           coalesce(a.PLANT_TYPE, iff(s.MIS_SIDE = ''DC'', ''DC'', ''STORE'')), a.STATE,
           coalesce(a.ZONE_CODE, ''(not mapped)''), coalesce(a.REGION_CODE, ''(not mapped)''), coalesce(a.CLUSTER_CODE, ''(not mapped)''),
           a.CLUSTER_HEAD_NAME, a.SM_REGION, s.SEGN, s.DIVN, s.SUBDIVN, s.MJN,
           iff(s.MIS_SIDE = ''DC'', ''MIS_DC_MJ'', ''MIS_ST_TTL_SCM''), ''MIS BASIS'', s.BKT,
           case s.BKT when ''0001'' then ''Store display area'' when ''0002'' then ''Store DC'' when ''0004'' then ''Customer return''
                      when ''0005'' then ''GRT stock'' when ''0006'' then ''Discounted sale'' when ''0017'' then ''Unprocessed C-art'' when ''0009'' then ''Base stock (0009)''
                      when ''ST-INT'' then ''Store in-transit (0099)'' when ''HUB-PRD'' then ''Hub PRD (fresh)'' when ''HUB-PRD-GRT'' then ''Hub PRD (GRT)''
                      when ''DH24-PRD'' then ''DH24 PRD for store'' when ''DW01-PRD'' then ''DW01 PRD for store''
                      when ''MSA-V02'' then ''DC MSA V02 (fresh)'' when ''PRO-GRT'' then ''DC PRO GRT'' when ''0032'' then ''DC new GRT (0032)''
                      when ''DC-ST-INT'' then ''DC to store in-transit (0099)''
                      else iff(s.BKT like ''GRT-%'', ''DC GRT bin '' || right(s.BKT, 3), ''DC WM type '' || s.BKT) end,
           s.MIS_CL_Q, s.MIS_CL_V, s.MIS_NEG_Q, s.MIS_NEG_V, s.MIS_SIDE,
           s.PSQ, s.PSV, s.PDQ, s.PDV, s.PCQ, s.PSH, s.PEX, :now_ist, :now_ist
    from MIS_FIN s left join MIS_ATTR a on a.STORE_CODE = s.STORE_CODE;
    commit;

    return ''OK: '' || n || '' rows for '' || dl;
exception
    when other then
        rollback;
        return ''FAILED: '' || sqlerrm;
end;
';