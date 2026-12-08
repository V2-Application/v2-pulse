  -- 14. FRESHNESS per cockpit row: when its source last refreshed (IST) and, where the source carries one, the latest data
  --     day it holds up to the as-of day. The page marks a row "previous day" when DATA_DATE < AS_OF, or (no data day)
  --     when the source last refreshed before the morning after the as-of day.
  begin
    delete from V2RETAIL.PULSE.CEO_CKPT_FRESH where AS_OF = :asof;
    insert into V2RETAIL.PULSE.CEO_CKPT_FRESH (AS_OF, ROW_CODE, SRC, SRC_REFRESHED_AT, DATA_DATE)
    with t as (select table_schema || '.' || table_name src, convert_timezone('Asia/Kolkata', last_altered)::timestamp_ntz ts
               from V2RETAIL.information_schema.tables
               where (table_schema, table_name) in (('GOLD', 'MIS_STORE_DAY'), ('GOLD', 'MART_SALE_STORE_MAJCAT_DAILY'), ('BRONZE', 'ET_STOCK_DATA'),
                     ('BRONZE', 'LQUA_SNAPSHOT'), ('SILVER', 'STORE_FILL_RATE'), ('GOLD', 'INV_SLOC_AGEING'), ('GOLD', 'HUB_PRD_HU_ART_DAILY'),
                     ('GOLD', 'CO_INTRANSIT_HU_ART'), ('GOLD', 'PRPO_OTB'), ('BRONZE', 'ALC_ARS_BATCH_SUMMARY'), ('MIS_REPORTS', 'PO_DELPERF_GR'),
                     ('GOLD', 'GE_GRC_PENDING'), ('BRONZE', 'BSIK'), ('BRONZE', 'ACDOCA'))),
    dd as (
      select 'GOLD.MIS_STORE_DAY' src, (select max(sales_date) from V2RETAIL.GOLD.MIS_STORE_DAY where sales_date <= :asof and sale_v > 0) d
      union all select 'GOLD.MART_SALE_STORE_MAJCAT_DAILY', :smax
      union all select 'BRONZE.ET_STOCK_DATA', (select max(stock_date)::date from V2RETAIL.BRONZE.ET_STOCK_DATA where stock_date::date <= :asof)
      union all select 'BRONZE.LQUA_SNAPSHOT', (select max(snap_date) from V2RETAIL.BRONZE.LQUA_SNAPSHOT where snap_date <= :asof)
      union all select 'SILVER.STORE_FILL_RATE', (select max(as_of_dt) from V2RETAIL.SILVER.STORE_FILL_RATE where as_of_dt <= :asof)
      union all select 'GOLD.INV_SLOC_AGEING', (select max(closing_date) from V2RETAIL.GOLD.INV_SLOC_AGEING where closing_date <= :asof)
      union all select 'GOLD.HUB_PRD_HU_ART_DAILY', (select dateadd(day, -1, max(pur_date)) from V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY where pur_date <= dateadd(day, 1, :asof))
      union all select 'BRONZE.ALC_ARS_BATCH_SUMMARY', (select max(try_to_date(left(session_id, 8), 'YYYYMMDD')) from V2RETAIL.BRONZE.ALC_ARS_BATCH_SUMMARY
                                                        where try_to_date(left(session_id, 8), 'YYYYMMDD') <= :asof)
      union all select 'MIS_REPORTS.PO_DELPERF_GR', (select max(budat) from V2RETAIL.MIS_REPORTS.PO_DELPERF_GR where budat <= :asof)),
    m as (select column1 r, column2 src from values
          ('SALE_ST', 'GOLD.MIS_STORE_DAY'), ('SALE_PSF', 'GOLD.MIS_STORE_DAY'), ('MRG_ST', 'GOLD.MIS_STORE_DAY'),
          ('SALE_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'), ('MRG_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'), ('GPPSF_SD', 'GOLD.MART_SALE_STORE_MAJCAT_DAILY'),
          ('INV_CO', 'BRONZE.ET_STOCK_DATA'), ('INV_STSL', 'BRONZE.ET_STOCK_DATA'), ('INV_STPD', 'BRONZE.LQUA_SNAPSHOT'),
          ('INV_FR', 'SILVER.STORE_FILL_RATE'), ('INV_RDC', 'GOLD.INV_SLOC_AGEING'), ('INV_HUB', 'GOLD.HUB_PRD_HU_ART_DAILY'),
          ('INV_ITUP', 'GOLD.CO_INTRANSIT_HU_ART'), ('INV_ITDN', 'GOLD.CO_INTRANSIT_HU_ART'), ('OTB', 'GOLD.PRPO_OTB'),
          ('ALLOC', 'BRONZE.ALC_ARS_BATCH_SUMMARY'), ('PO', 'MIS_REPORTS.PO_DELPERF_GR'), ('GRC', 'MIS_REPORTS.PO_DELPERF_GR'),
          ('FLOOR_GE', 'GOLD.GE_GRC_PENDING'), ('FLOOR_PA', 'GOLD.GE_GRC_PENDING'), ('FUND_OD', 'BRONZE.BSIK'),
          ('EXP_RENT', 'BRONZE.ACDOCA'), ('EXP_POW', 'BRONZE.ACDOCA'))
    select :asof, m.r, m.src, t.ts, dd.d from m left join t on t.src = m.src left join dd on dd.src = m.src;
  exception when other then
    e := sqlerrm;
    insert into V2RETAIL.PULSE.CEO_CKPT_RUN (AS_OF, SECTION, STATUS, ERROR) values (:asof, 'freshness', 'FAILED', :e);
  end;

