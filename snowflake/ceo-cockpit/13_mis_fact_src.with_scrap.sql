create or replace view V2RETAIL.SILVER.VW_FACT_SALES_STORE_DAY_NET_SRC(
	SALES_DATE,
	STORE_CODE,
	STORE_TYPE,
	SALE_V_NET,
	GM_V_NET,
	SALE_Q_NET,
	SALE_V_GROSS,
	RETURN_V,
	GM_V_GROSS,
	REFRESHED_AT
) COMMENT='Definition of FACT_SALES_STORE_DAY_NET. Do not query unfiltered - always filter SALES_DATE. MERCH = article prefix 1110-1313 (prefix 1233 stationery included since 2026-11-12 to match the MIS RXL sale summary; previous definition kept in a backup script). Since 2026-11-16 scrap (prefix 1710 store scrap, 1720 DC scrap) is included in SALE_V_NET / GM_V_NET so the CEO cockpit, RXL and MIS store report carry the full SAP sale; SALE_Q_NET stays merchandise pieces only.'
 copy grants as
with lines as (
    select
        p.WERKS                                                     as STORE_CODE,
        try_to_date(left(replace(nullif(trim(p.FKDAT_ANA),'00000000'),'-',''),8),'YYYYMMDD')                       as SALES_DATE,
        iff(coalesce(p.SHKZG,'') = 'X', -1, 1)                      as SGN,
        abs(V2RETAIL.SILVER.SAP_NUM(p.NETWR))                       as NETWR,
        abs(V2RETAIL.SILVER.SAP_NUM(p.WAVWR))                       as WAVWR,
        abs(V2RETAIL.SILVER.SAP_NUM(p.FKIMG))                       as FKIMG,
        iff(try_to_number(left(ltrim(p.MATNR,'0'),4)) between 1110 and 1313, 1, 0) as MERCH,
        iff(try_to_number(left(ltrim(p.MATNR,'0'),4)) in (1710, 1720), 1, 0) as SCRAP
    from V2RETAIL.BRONZE.VBRP p
    where p.FKART_ANA = 'FP'
      and coalesce(p.SHKZG,'') in ('', 'X')
      and p.FKDAT_ANA is not null and p.FKDAT_ANA not in ('', '00000000')
)
select
    l.SALES_DATE,
    l.STORE_CODE,
    coalesce(any_value(sp.ST_TYP), case any_value(t.VLFKZ) when 'A' then 'STORE' when 'B' then 'DC' end) as STORE_TYPE,
    sum(l.SGN * l.NETWR * (l.MERCH + l.SCRAP))                                  as SALE_V_NET,
    sum(l.SGN * (l.NETWR - l.WAVWR) * (l.MERCH + l.SCRAP))                      as GM_V_NET,
    sum(l.SGN * l.FKIMG * l.MERCH)                                  as SALE_Q_NET,
    sum(iff(l.SGN = 1, l.NETWR, 0))                                 as SALE_V_GROSS,
    sum(iff(l.SGN = -1, l.NETWR, 0))                                as RETURN_V,
    sum(iff(l.SGN = 1, l.NETWR - l.WAVWR, 0))                       as GM_V_GROSS,
    current_timestamp()::timestamp_ntz                              as REFRESHED_AT
from lines l
left join V2RETAIL.GOLD.STORE_PLANT_MASTER sp on sp.ST_CD = l.STORE_CODE
left join V2RETAIL.BRONZE.T001W t on ltrim(t.WERKS,'0') = ltrim(l.STORE_CODE,'0')
where l.SALES_DATE is not null
group by l.SALES_DATE, l.STORE_CODE;