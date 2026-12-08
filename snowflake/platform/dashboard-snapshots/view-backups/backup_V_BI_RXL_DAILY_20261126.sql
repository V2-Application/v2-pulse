create or replace view V_BI_RXL_DAILY(
	SALES_DATE,
	STORE_CODE,
	STORE_NAME,
	STATE,
	ZONE_CODE,
	REGION_CODE,
	CLUSTER_CODE,
	CLUSTER_HEAD_NAME,
	AREA_SQFT,
	OPENING_DATE,
	BUDGET_STATUS,
	SALE_V,
	GM_V,
	SALE_Q,
	LY_SALE_V,
	LY_GM_V,
	BUDGET_V,
	BUDGETED_SALE_V,
	BUDGET_MONTH_D1,
	SS_SALE_V,
	SS_LY_SALE_V,
	AREA_DAY,
	AREA_BDAY,
	REFRESHED_AT,
	LYSP_V,
	LYSP_GM_V,
	SS_FEST_SALE_V,
	SS_LYSP_V,
	LYSP_DATE,
	BUDGET_ACH_V,
	LAST_SALE_DATE,
	LY_BASIS
) COMMENT='V2Pulse dataset: RXL report (date range). Per store per day: a main row (LY_BASIS = ''Festival dates'') with sale, GM, qty, budget, budget status and the festival-aligned LYSP legs (LYSP_V, LYSP_GM_V, SS_FEST_SALE_V, SS_LYSP_V; MIS RXL summary dates, PULSE.V_MIS_LYSP_MAP: MIS LYSM dates, else the planning map, same store = opened on or before the LYSP date of the 1st of the month, calendar fallback before 1-Jan-2026), plus an adjustment row (LY_BASIS NULL, all other measures NULL) holding same-date-LY minus festival for those four legs. No LY basis picked = both rows = SAME DATE last year (the default); LY basis = Festival dates = main rows only. LY_* / SS_LY_SALE_V = calendar on the main row. Last-year values and BUDGET_ACH_V only up to LAST_SALE_DATE. Source GOLD.MIS_STORE_DAY + SILVER.FACT_SALES_STORE_DAY_NET + GOLD.MIS_STORE_ATTR. Scope STORE_CODE.'
 as
with mp as (
    select STORE_CODE, CAL_DATE, max(LYS_DATE) as LYS_DATE
    from V2RETAIL.PULSE.V_MIS_LYSP_MAP
    where STORE_CODE is not null
    group by 1, 2
),
ms as (select min(CAL_DATE) as MAP_START from mp),
ld as (select max(SALES_DATE) as LAST_SALE_DATE from V2RETAIL.GOLD.MIS_STORE_DAY where coalesce(SALE_V, 0) <> 0 and SALES_DATE <= current_date()),
fl as (
    select r.STORE_CODE, r.CAL_DATE, max(r.LYS_DATE) as LYS_DATE, sum(f.SALE_V_NET) as FEST_LY, sum(f.GM_V_NET) as FEST_LY_GM
    from V2RETAIL.PULSE.V_MIS_LYSP_MAP r
    join V2RETAIL.SILVER.FACT_SALES_STORE_DAY_NET f
      on f.STORE_CODE = r.STORE_CODE and f.SALES_DATE = r.LYS_DATE and f.STORE_TYPE = 'STORE'
    where coalesce(f.SALE_V_NET, 0) <> 0 or coalesce(f.GM_V_NET, 0) <> 0
    group by 1, 2
),
t as (
    select coalesce(d.SALES_DATE, fl.CAL_DATE) as SALES_DATE, coalesce(d.STORE_CODE, fl.STORE_CODE) as STORE_CODE,
           d.SALE_V, d.GM_V, d.SALE_Q, d.LY_SALE_V, d.LY_GM_V, d.BUDGET_DAY_V, d.BUDGETED_SALE_V, d.BUDGET_MONTH_V,
           d.SS_SALE_V, d.SS_LY_SALE_V, d.REFRESHED_AT, fl.LYS_DATE, fl.FEST_LY, fl.FEST_LY_GM
    from V2RETAIL.GOLD.MIS_STORE_DAY d
    full join fl on fl.STORE_CODE = d.STORE_CODE and fl.CAL_DATE = d.SALES_DATE
),
c as (   -- last-year legs only for days that already have sales data
    select t.*, ms.MAP_START, ld.LAST_SALE_DATE, (t.SALES_DATE <= ld.LAST_SALE_DATE) as HAS_DATA,
           iff(t.SALES_DATE <= ld.LAST_SALE_DATE, t.LY_SALE_V, null) as LY_SALE_C,
           iff(t.SALES_DATE <= ld.LAST_SALE_DATE, t.LY_GM_V, null) as LY_GM_C,
           iff(t.SALES_DATE <= ld.LAST_SALE_DATE, t.SS_LY_SALE_V, null) as SS_LY_C,
           iff(t.SALES_DATE <= ld.LAST_SALE_DATE, t.FEST_LY, null) as FEST_LY_C,
           iff(t.SALES_DATE <= ld.LAST_SALE_DATE, t.FEST_LY_GM, null) as FEST_LY_GM_C
    from t cross join ms cross join ld
),
f as (
    select c.*,
           round(iff(c.SALES_DATE >= c.MAP_START, c.FEST_LY_C, c.LY_SALE_C)) as F_LY,
           round(iff(c.SALES_DATE >= c.MAP_START, c.FEST_LY_GM_C, c.LY_GM_C)) as F_LY_GM,
           round(iff(c.SALES_DATE >= c.MAP_START, iff(a.OPENING_DATE <= m1.LYS_DATE and coalesce(dsm.STORE_STATUS, '') <> 'IN-ACT', c.SALE_V, null), c.SS_SALE_V)) as F_SS_CY,
           round(iff(c.SALES_DATE >= c.MAP_START, iff(a.OPENING_DATE <= m1.LYS_DATE and coalesce(dsm.STORE_STATUS, '') <> 'IN-ACT', c.FEST_LY_C, null), c.SS_LY_C)) as F_SS_LY,
           round(c.LY_SALE_C) as C_LY, round(c.LY_GM_C) as C_LY_GM, round(c.SS_SALE_V) as C_SS_CY, round(c.SS_LY_C) as C_SS_LY,
           coalesce(a.STORE_NAME, c.STORE_CODE) as A_STORE_NAME, a.STATE as A_STATE, a.ZONE_CODE as A_ZONE, a.REGION_CODE as A_REGION,
           a.CLUSTER_CODE as A_CLUSTER, a.CLUSTER_HEAD_NAME as A_CH, a.AREA_SQFT as A_AREA, a.OPENING_DATE as A_OPEN,
           case when coalesce(c.BUDGET_MONTH_V, 0) > 0 then 'BUDGETED'
                when coalesce(c.SALE_V, 0) <> 0 then 'UNBUDGETED' else 'NO SALES' end as A_BSTATUS
    from c
    left join mp m1 on m1.STORE_CODE = c.STORE_CODE and m1.CAL_DATE = date_trunc('month', c.SALES_DATE)
    left join V2RETAIL.GOLD.MIS_STORE_ATTR a on a.STORE_CODE = c.STORE_CODE
    left join V2RETAIL.SILVER.DIM_STORE_MIS dsm on dsm.STORE_CODE = c.STORE_CODE   -- closed (IN-ACT) stores are never old stores, like MIS
)
-- main rows: everything, last year on festival dates
select f.SALES_DATE, f.STORE_CODE, f.A_STORE_NAME, f.A_STATE, f.A_ZONE, f.A_REGION, f.A_CLUSTER, f.A_CH, f.A_AREA, f.A_OPEN, f.A_BSTATUS,
       round(f.SALE_V), round(f.GM_V), f.SALE_Q, f.C_LY, f.C_LY_GM,
       round(f.BUDGET_DAY_V), round(f.BUDGETED_SALE_V), iff(day(f.SALES_DATE) = 1, round(f.BUDGET_MONTH_V), null),
       f.C_SS_CY, f.C_SS_LY,
       iff(f.SALE_V is not null or f.F_LY is not null or f.C_LY is not null, f.A_AREA, null),
       iff(coalesce(f.BUDGET_DAY_V, 0) <> 0, f.A_AREA, null),
       f.REFRESHED_AT,
       f.F_LY, f.F_LY_GM, f.F_SS_CY, f.F_SS_LY, f.LYS_DATE,
       iff(f.HAS_DATA, round(f.BUDGET_DAY_V), null), f.LAST_SALE_DATE,
       'Festival dates'
from f
union all
-- adjustment rows: same-date LY minus festival, so that with no LY basis picked the report shows same date last year
select f.SALES_DATE, f.STORE_CODE, f.A_STORE_NAME, f.A_STATE, f.A_ZONE, f.A_REGION, f.A_CLUSTER, f.A_CH, f.A_AREA, f.A_OPEN, f.A_BSTATUS,
       null, null, null, null, null, null, null, null, null, null, null, null, f.REFRESHED_AT,
       coalesce(f.C_LY, 0) - coalesce(f.F_LY, 0), coalesce(f.C_LY_GM, 0) - coalesce(f.F_LY_GM, 0),
       coalesce(f.C_SS_CY, 0) - coalesce(f.F_SS_CY, 0), coalesce(f.C_SS_LY, 0) - coalesce(f.F_SS_LY, 0),
       dateadd(year, -1, f.SALES_DATE), null, f.LAST_SALE_DATE, null
from f
where coalesce(f.C_LY, 0) <> coalesce(f.F_LY, 0) or coalesce(f.C_LY_GM, 0) <> coalesce(f.F_LY_GM, 0)
   or coalesce(f.C_SS_CY, 0) <> coalesce(f.F_SS_CY, 0) or coalesce(f.C_SS_LY, 0) <> coalesce(f.F_SS_LY, 0);