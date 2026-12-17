-- HUB OPS HOD summary (2026-10-28): one line per hub across HUB INTRANSIT, HUB GRC, HUB PRD, HUB DISPATCH, STORE PRD-0005.
-- D1 = yesterday, D0 = today (IST CURRENT_DATE). Store PRD-0005 stores mapped to the hub that last dispatched to them.
-- Owner PROGRAMMER_DEV_ROLE, SELECT to PULSE_SVC_ROLE. Re-create with COPY GRANTS.
create or replace view V2RETAIL.PULSE.V_WM_HUB_HOD_SUMMARY copy grants
comment='HUB OPS one-line-per-hub HOD summary: intransit, GRC, PRD, dispatch, store PRD-0005' as
with it as (select coalesce(hub_code,'UNMAPPED') hub_code, max(hub_name) hub_name, count(distinct hu) it_hu, sum(value) it_value,
   count(distinct iff(aging_days>3,hu,null)) it_hu_4p, max(try_to_timestamp(last_refreshed,'DD-MM-YYYY HH24:MI')) lr
   from V2RETAIL.PULSE.V_WM_HUB_INTRANSIT_HU group by 1),
g as (select hub_code, max(hub_name) hub_name,
   count(distinct iff(try_to_date(grc_date)=current_date-1,hu,null)) grc_hu_d1,
   sum(iff(try_to_date(grc_date)=current_date-1,value,0)) grc_value_d1,
   count(distinct iff(try_to_date(grc_date)=current_date,hu,null)) grc_hu_d0,
   count(distinct iff(grc_date is null and try_to_date(scan_date)>=current_date-1,hu,null)) grc_scan_pend_hu,
   max(try_to_timestamp(last_refreshed,'DD-MM-YYYY HH24:MI')) lr
   from V2RETAIL.PULSE.V_WM_HUB_GRC_HU where hub_code is not null group by 1),
p as (select hub hub_code, max(hub_name) hub_name, count(distinct hu) prd_hu, count(distinct hu_0_3) prd_hu_0_3,
   count(distinct hu_4p) prd_hu_4p, sum(value) prd_value, max(aging) prd_max_aging
   from V2RETAIL.PULSE.V_WM_HUB_PRD_HU_ART group by 1),
d as (select hub_code, max(hub_name) hub_name,
   count(distinct iff(gate_exit_date=current_date-1,hu,null)) dis_hu_d1,
   sum(iff(gate_exit_date=current_date-1,value,0)) dis_value_d1,
   count(distinct iff(gate_exit_date=current_date,hu,null)) dis_hu_d0,
   count(distinct iff(gate_exit_date=current_date-1,vehicle_no,null)) dis_veh_d1,
   max(try_to_timestamp(last_refreshed,'DD-MM-YYYY HH24:MI')) lr
   from V2RETAIL.PULSE.V_WM_HUB_DISPATCH_HU where hub_code is not null group by 1),
m as (select store_code, hub_code from V2RETAIL.PULSE.V_WM_HUB_DISPATCH_HU where hub_code is not null
   qualify row_number() over (partition by store_code order by gate_exit_date desc)=1),
s as (select coalesce(m.hub_code,'UNMAPPED') hub_code, count(distinct s.store_code) st_stores,
   count(distinct iff(s.hu<>'LOOSE',s.hu,null)) st_prd_hu, sum(s.value) st_prd_value
   from V2RETAIL.PULSE.V_WM_STORE_PRD_0005_HU s left join m on m.store_code=s.store_code group by 1),
h as (select hub_code from it union select hub_code from g union select hub_code from p union select hub_code from d
   union select hub_code from s),
lr as (select to_char(least((select max(lr) from it),(select max(lr) from g),(select max(lr) from d)),'DD-MM-YYYY HH24:MI') t)
select h.hub_code as HUB_CODE,
  coalesce(it.hub_name,d.hub_name,g.hub_name,p.hub_name,h.hub_code) as HUB_NAME,
  h.hub_code||' - '||coalesce(it.hub_name,d.hub_name,g.hub_name,p.hub_name,h.hub_code) as HUB,
  coalesce(it.it_hu,0) INT_HU, coalesce(it.it_hu_4p,0) INT_HU_4P, coalesce(it.it_value,0) INT_VALUE,
  coalesce(g.grc_hu_d1,0) GRC_HU_YD, coalesce(g.grc_value_d1,0) GRC_VALUE_YD, coalesce(g.grc_hu_d0,0) GRC_HU_TD,
  coalesce(g.grc_scan_pend_hu,0) GRC_SCAN_PEND_HU,
  coalesce(p.prd_hu,0) PRD_HU, coalesce(p.prd_hu_0_3,0) PRD_HU_0_3, coalesce(p.prd_hu_4p,0) PRD_HU_4P,
  coalesce(p.prd_value,0) PRD_VALUE, p.prd_max_aging PRD_MAX_AGING,
  coalesce(d.dis_hu_d1,0) DIS_HU_YD, coalesce(d.dis_value_d1,0) DIS_VALUE_YD, coalesce(d.dis_veh_d1,0) DIS_VEH_YD,
  coalesce(d.dis_hu_d0,0) DIS_HU_TD,
  coalesce(s.st_stores,0) ST_STORES, coalesce(s.st_prd_hu,0) ST_PRD_HU, coalesce(s.st_prd_value,0) ST_PRD_VALUE,
  lr.t as LAST_REFRESHED
from h cross join lr
left join it on it.hub_code=h.hub_code left join g on g.hub_code=h.hub_code left join p on p.hub_code=h.hub_code
left join d on d.hub_code=h.hub_code left join s on s.hub_code=h.hub_code
where h.hub_code <> 'UNMAPPED' or coalesce(s.st_prd_hu,0) > 0;
