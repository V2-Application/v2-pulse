-- V2Pulse: dataset view behind 'Vendor Performance Report'. Generated from pulse/modules/vendor_perf.py.



create or replace view V2RETAIL.PULSE.V_BI_VND_PERF
  comment = 'V2Pulse dataset vendor_perf: PO-line delivery performance per vendor'
as select l.*, to_varchar(l.PO_NUMBER) PO,
       case when l.PO_TYPE in ('ZMNB', 'ZMNT') then '1 · Merchandise' when l.PO_TYPE = 'ZSER' then '3 · Services'
            else '2 · Fabric & trims' end PO_CLASS,
       case when l.SITE = 'DH24' then 'DH24 FRK RDC' when l.SITE = 'DW01' then 'DW01 KOL DC'
            when l.SITE like 'D%' then 'Other DC' else 'Direct to store' end SITE_GROUP,
       coalesce(l.VENDOR_NAME, l.VENDOR) VENDOR_LABEL, coalesce(nullif(trim(l.VENDOR_CITY), ''), 'Blank') CITY,
       coalesce(l.PUR_GROUP, 'Blank') PGR, coalesce(l.SEG, 'Blank') SEGMENT, coalesce(l.DIVISION, 'Blank') DIV_NAME,
       coalesce(l.SUB_DIV, 'Blank') SUB_DIVISION, coalesce(l.MAJ_CAT, 'Blank') MAJOR_CATEGORY,
       case when ON_TIME_STATUS = 'NOT DUE' then '0 · Not due yet'
            when ON_TIME_STATUS = 'CLOSED' then '8 · Closed without full receipt'
            when DELAY_DAYS is null then '9 · No delivery date'
            when DELAY_DAYS <= 0 then '1 · On or before the date'
            when DELAY_DAYS <= 7 then '2 · 1-7 days late'
            when DELAY_DAYS <= 15 then '3 · 8-15 days late'
            when DELAY_DAYS <= 30 then '4 · 16-30 days late'
            else '5 · Over 30 days late' end DELAY_BAND, case ON_TIME_STATUS
            when 'ON TIME' then 'Fully received, last receipt on or before the delivery date.'
            when 'LATE' then 'Fully received, but the last receipt came after the delivery date.'
            when 'CLOSED' then 'Line closed (delivery complete) before the full quantity was received.'
            when 'OVERDUE' then 'Still open and the delivery date has passed.'
            else 'Still open and the delivery date has not come yet (not rated).' end STATUS_RULE,
       case when l.DATE_CHANGES > 0 then '1 · Date moved' when l.PO_DOC_DATE >= '2025-09-30' then '2 · Never moved'
            else '9 · Not tracked (PO before 30-Sep-25)' end DATE_MOVED,
       iff(l.DATE_CHANGES > 0, datediff(day, l.ORIG_DELIVERY_DATE, l.PO_DELIVERY_DATE), null) DAYS_MOVED,
       iff(l.DATE_CHANGES > 0, l.DATE_CHANGES, null) CHANGES_N, iff(l.DATE_CHANGES > 0, 1, 0) MOVED_F,
       iff(l.DUE_F = 1, l.PO_VAL, 0) DUE_V, iff(l.OTIF_F = 1, l.PO_VAL, 0) OTIF_V,
       iff(l.OTD_F is not null, l.PO_VAL, 0) OTD_BASE_V, iff(l.OTD_F = 1, l.PO_VAL, 0) OTD_V, iff(l.OTD_ORIG_F = 1, l.PO_VAL, 0) OTD_ORIG_V,
       -- received qty capped at the PO qty: service entries (ZSER) book in other units, and over-delivery is not extra fill
       iff(l.DUE_F = 1, l.PO_QTY, 0) DUE_PO_Q, iff(l.DUE_F = 1, least(greatest(l.GRC_QTY, 0), l.PO_QTY), 0) DUE_GRC_Q,
       iff(l.ON_TIME_STATUS = 'LATE', 1, 0) LATE_F, iff(l.ON_TIME_STATUS = 'OVERDUE', 1, 0) OVERDUE_F,
       iff(l.ON_TIME_STATUS = 'OVERDUE', l.PEND_PO_VAL, 0) OVERDUE_V, iff(l.ON_TIME_STATUS = 'OVERDUE', l.PEND_PO_QTY, 0) OVERDUE_Q,
       iff(l.ON_TIME_STATUS = 'OVERDUE', l.PO_NUMBER, null) OVERDUE_PO,
       iff(l.DLV_COMPLETE and l.GRC_QTY < l.PO_QTY, round(l.PO_VAL * (1 - greatest(l.GRC_QTY, 0) / nullif(l.PO_QTY, 0)), 2), 0) SHORT_CLOSED_V,
       iff(l.ON_TIME_STATUS in ('LATE', 'OVERDUE') and l.DELAY_DAYS > 0, l.DELAY_DAYS, null) LATE_DAYS,
       iff(l.DUE_F = 1, 1, 0) DUE_LINE_F, 1 LINE_F
from V2RETAIL.SILVER.VND_PERF_PO_LINE l;
grant select on view V2RETAIL.PULSE.V_BI_VND_PERF to role PULSE_SVC_ROLE;
