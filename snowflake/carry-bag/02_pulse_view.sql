-- V2Pulse: dataset view behind 'Carry Bag Consumption'. Generated from pulse/modules/carry_bag.py.
create or replace view V2RETAIL.PULSE.V_BI_CARRY_BAG_CONS
  comment = 'V2Pulse dataset carry_bag_cons: SAP carry-bag consumption lines'
as select l.BUS_DATE, l.STORE_CODE, coalesce(h.STORE_NAME, l.STORE_CODE) STORE_NAME, coalesce(h.STATE, 'Blank') STATE,
       coalesce(h.TERRITORY_CODE, 'Unmapped') TERRITORY_CODE, coalesce(h.ZONE_CODE, 'Unmapped') ZONE_CODE,
       coalesce(nullif(trim(r.ZONE_EMP_NAME), ''), 'Blank') ZONE_HEAD,
       case when r.REGION_CODE is null then 'Unmapped' when r.REGION_CODE like '~%' then '(no region)' else r.REGION_CODE end REGION_CODE,
       coalesce(h.CLUSTER_CODE, 'Unmapped') CLUSTER_CODE, coalesce(nullif(trim(h.CLUSTER_HEAD_NAME), ''), 'Blank') CLUSTER_HEAD,
       l.MATNR, l.ART_DESC, l.BAG_TYPE, coalesce(l.POSTED_BY, 'Not posted in SAP') POSTED_BY,
       coalesce(l.SLOCS, '-') SLOCS, coalesce(l.DOCS, '-') DOCS,
       l.SAP_QTY QTY, l.SAP_VAL VAL, l.SAP_LINES,
       iff(l.SAP_QTY <> 0, l.STORE_CODE || '|' || to_varchar(l.BUS_DATE, 'YYYYMMDD'), null) STORE_DAY,
       iff(l.SAP_QTY <> 0, l.STORE_CODE, null) SAP_STORE, iff(l.SAP_QTY <> 0, l.MATNR, null) SAP_MATNR,
       -- gap columns: only where till data exists (from the first copied day)
       iff(l.AX_COVERED, coalesce(l.AX_QTY, 0), null) AX_Q,
       iff(l.AX_COVERED, coalesce(l.SAP_SALE_QTY, 0), null) SALE_Q,
       iff(l.AX_COVERED, coalesce(l.SAP_QTY, 0), null) CONS_COV,
       iff(l.AX_COVERED, coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0), null) POSTED_COV,
       iff(l.AX_COVERED, coalesce(l.AX_QTY, 0) - coalesce(l.SAP_SALE_QTY, 0) - coalesce(l.SAP_QTY, 0), null) GAP_Q,
       iff(l.AX_COVERED, greatest(coalesce(l.AX_QTY, 0) - coalesce(l.SAP_SALE_QTY, 0) - coalesce(l.SAP_QTY, 0), 0), null) SHORT_Q,
       iff(l.AX_COVERED, greatest(coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) - coalesce(l.AX_QTY, 0), 0), null) EXCESS_Q,
       iff(l.AX_COVERED and coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0),
           l.STORE_CODE || '|' || to_varchar(l.BUS_DATE, 'YYYYMMDD'), null) GAP_STORE_DAY,
       iff(l.AX_COVERED and coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0), l.STORE_CODE, null) GAP_STORE,
       case when not l.AX_COVERED then '9 · Before till data (3-Sep-2026)'
            when coalesce(l.AX_QTY, 0) = coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) then '1 · Matched'
            when coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) = 0 then '3 · Not posted in SAP'
            when coalesce(l.AX_QTY, 0) = 0 then '5 · In SAP, not issued at till'
            when coalesce(l.AX_QTY, 0) > coalesce(l.SAP_SALE_QTY, 0) + coalesce(l.SAP_QTY, 0) then '2 · Short in SAP'
            else '4 · Excess in SAP' end GAP_STATUS,
       -- compatibility with the line-level definition (03-Dec-2026, before the gap tab) until every server runs this module
       coalesce(l.DOCS, '-') MBLNR, coalesce(l.SLOCS, '-') LGORT, '-' ZEILE, '-' BWART,
       l.BUILT_AT
from V2RETAIL.SILVER.CARRY_BAG_CONS_DAY l
left join V2RETAIL.PULSE.V_STORE_HIERARCHY h on h.STORE_CODE = l.STORE_CODE
left join V2RETAIL.RETAIL_HUB.STORE_HIERARCHY r on r.STORE_CODE = l.STORE_CODE;
grant select on view V2RETAIL.PULSE.V_BI_CARRY_BAG_CONS to role PULSE_SVC_ROLE;
