create or replace view V2RETAIL.PULSE.V_CEO_STORE_OWNER comment = 'CEO Cockpit (Phase 3, 2026-12-07): the named owners of a store line in a detail window: CM = cluster head, ZM = zone head (PULSE.V_STORE_HIERARCHY, the V2Pulse login hierarchy; names from the HR employee master). The change report: "Store rows default to the store''s CM and ZM".' as
with e as (select upper(trim(E_CODE)) ec, max(NAME) nm from V2RETAIL.PULSE.V_HR_EMPLOYEE_MASTER_FULL group by 1)
select h.STORE_CODE, h.STORE_NAME, h.ZONE_CODE, h.CLUSTER_CODE,
       h.CLUSTER_HEAD_ECODE CM_CODE, initcap(trim(regexp_replace(replace(coalesce(h.CLUSTER_HEAD_NAME, ec.nm), chr(160), ' '), ' +', ' '))) CM_NAME,
       h.ZONE_HEAD_ECODE ZM_CODE, initcap(trim(regexp_replace(replace(ez.nm, chr(160), ' '), ' +', ' '))) ZM_NAME
from V2RETAIL.PULSE.V_STORE_HIERARCHY h
left join e ec on ec.ec = h.CLUSTER_HEAD_ECODE
left join e ez on ez.ec = h.ZONE_HEAD_ECODE;
