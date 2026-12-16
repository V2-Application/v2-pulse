create or replace view V_ART_SEASON_LIVE(
	MATNR,
	SEASON,
	SEGMENT
) COMMENT='article -> season (SILVER.V_DIM_PRODUCT_V2.SSN, blank -> NA) 07-Dec-2026; + SEGMENT (SEG, blank -> NA) 14-Dec-2026; snapshot ART_SEASON_SNAP'
 as
select to_varchar(MATNR) as MATNR, coalesce(nullif(trim(max(SSN)),''),'NA') as SEASON, coalesce(nullif(trim(max(SEG)),''),'NA') as SEGMENT
from V2RETAIL.SILVER.V_DIM_PRODUCT_V2 where MATNR is not null group by 1;