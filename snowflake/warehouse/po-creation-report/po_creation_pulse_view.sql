-- GOLD.PO_CREATION_DAILY (TASK_PO_CREATION_DAILY) and GOLD.PO_CREATION_OPEN (TASK_PO_CREATION_OPEN, runs after it); copy grants keeps these
grant select on table V2RETAIL.GOLD.PO_CREATION_DAILY to role PROGRAMMER_DEV_ROLE;
grant select on table V2RETAIL.GOLD.PO_CREATION_OPEN to role PROGRAMMER_DEV_ROLE;
grant select on table V2RETAIL.SILVER.MRDC_ART_TREND to role PROGRAMMER_DEV_ROLE;
create or replace view V2RETAIL.PULSE.V_MDM_PO_CREATION_DAILY copy grants as
with o as (select PO_NUMBER, ARTICLE, PENDING_QTY, PENDING_VALUE,
                  count(*) over (partition by PO_NUMBER, ARTICLE) as n_lines_art
           from V2RETAIL.GOLD.PO_CREATION_OPEN),
g as (select g.*, count(*) over (partition by g.PO_NUMBER, g.ARTICLE) as n_same_art
      from V2RETAIL.GOLD.PO_CREATION_DAILY g
      -- user 2026-11-10: exclude vendor AARKEY RETAIL PRIVATE LIMITED (codes 203903, 303203) from dashboard and gaps
      where g.VENDOR_CODE not in ('203903', '303203') and g.VENDOR_NAME not ilike 'AARKEY RETAIL%'),
hv as (select ltrim(to_varchar(MATNR),'0') as ART, max(ARTICLE_HV) as HV from V2RETAIL.SILVER.MRDC_ART_TREND group by 1),
t as (select convert_timezone('Asia/Kolkata', current_timestamp())::date as tdy)
select g.* exclude (n_same_art),
       -- MRDC hero/villain tag of the variant article today (SILVER.MRDC_ART_TREND.ARTICLE_HV: D/VV/V/N/H/HH/G/NA); VV = villain
       coalesce(hv.HV, 'NOT IN MRDC') as ARTICLE_HV,
       iff(hv.HV = 'VV', g.PO_NUMBER, null) as PO_VV, iff(hv.HV = 'VV', g.QTY, 0) as QTY_VV, iff(hv.HV = 'VV', g.PO_VALUE, 0) as VAL_VV,
       to_char(g.PO_DATE,'YYYY-MM') || ' (' || upper(to_char(g.PO_DATE,'MON')) || ')' as PO_MONTH,
       to_char(g.DELIVERY_DATE,'YYYY-MM-DD') as DELIVERY_DAY,
       to_varchar(g.MRP) as MRP_TXT, to_varchar(g.PER_PC_COST) as COST_TXT,
       iff(g.MD_PCT is null, null, to_varchar(round(g.MD_PCT*100,1)) || '%') as MD_PCT_TXT,
       -- open = pending qty > 0 in SILVER.VW_PO_PENDING_NEW (PO x article; split evenly if the article repeats in the PO)
       iff(o.PO_NUMBER is not null, 'OPEN', 'CLOSED') as PO_OPEN,
       coalesce(o.PENDING_QTY / g.n_same_art, 0) as PENDING_QTY,
       coalesce(o.PENDING_VALUE / g.n_same_art, 0) as PENDING_VALUE,
       case when o.PO_NUMBER is null then 'CLOSED' when g.DELIVERY_DATE is null then 'NO DELIVERY DATE'
            when g.DELIVERY_DATE < t.tdy then 'OVERDUE' else 'NOT DUE' end as OVERDUE_FLAG,
       iff(o.PO_NUMBER is not null and g.DELIVERY_DATE < t.tdy, t.tdy - g.DELIVERY_DATE, 0) as OVERDUE_DAYS,
       iff(o.PO_NUMBER is not null and g.DELIVERY_DATE < t.tdy, g.PO_NUMBER, null) as PO_OVERDUE,
       iff(o.PO_NUMBER is not null and g.DELIVERY_DATE < t.tdy, o.PENDING_QTY / g.n_same_art, 0) as QTY_OVERDUE,
       iff(o.PO_NUMBER is not null and g.DELIVERY_DATE < t.tdy, o.PENDING_VALUE / g.n_same_art, 0) as VAL_OVERDUE
from g cross join t
left join o on o.PO_NUMBER = g.PO_NUMBER and o.ARTICLE = g.ARTICLE
left join hv on hv.ART = g.ARTICLE;
grant select on view V2RETAIL.PULSE.V_MDM_PO_CREATION_DAILY to role PULSE_SVC_ROLE;
select count(*), count(distinct PO_VV), count(distinct iff(ARTICLE_HV='VV', ARTICLE, null)), round(sum(QTY_VV)), round(sum(VAL_VV)) from V2RETAIL.PULSE.V_MDM_PO_CREATION_DAILY;
