-- PPT -> PO routing: 14 shown steps for vendor (PRES-) and app (APP-) presentations, 21 for PD (V2PD-), live in the
-- buying portal since 15-Dec-2026 (16-Dec-2026 piyush). Stored step numbers stay 1..21 everywhere; only what is SHOWN changes.
-- Exact copy of the portal's mapping: Supabase pymdqnnwwxrgeolvgvgv public.ppt_routing_is_short / ppt_routing_display_no /
-- ppt_routing_step_name (migration 20261215120000_ppt_routing_14_steps.sql) and po-wise-wardrobe
-- src/components/ppt-routing/routingSteps.ts (displayDoneCount, totalSteps). Owner DATA_PLATFORM_ADMIN.

create or replace table V2RETAIL.PULSE.PPT_ROUTING_STEP_MAP (
  STORED_NO        number   comment 'Stored step number 1..21 (what the database and every Snowflake table keep)',
  STORED_NAME      varchar  comment 'Stored (21-step) name',
  SHORT_NO         number   comment 'Shown number for PRES-/APP- (14-step routing); null for stored 1..3',
  SHORT_NAME       varchar  comment 'Shown name for PRES-/APP-',
  SHORT_LAST_STORED number  comment 'Last stored number of the shown step (a shown step counts as done once this one is)'
) comment = 'PPT routing: stored step (1..21) -> shown 14-step number / name for PRES-/APP- presentations. Copy of the portal (ppt_routing_display_no / ppt_routing_step_name, routingSteps.ts). PD (V2PD-) shows the stored number and name unchanged.'
as select column1, column2, column3, column4, column5 from values
  ( 1, 'Vendor Appointment',                          null, 'Vendor Appointment',                         null),
  ( 2, 'Vendor Appointment Approval',                 null, 'Vendor Appointment Approval',                null),
  ( 3, 'Vendor Registration',                         null, 'Vendor Registration',                        null),
  ( 4, 'Vendor Sample Presentation',                     1, 'Vendor Sample Presentation',                    4),
  ( 5, 'Presentation Approval L1 (Division)',            2, 'Presentation Approval L1 (Division)',           5),
  ( 6, 'Presentation Approval L2 (Mgmt Committee)',      3, 'Presentation Approval L2 (Mgmt Committee)',     6),
  ( 7, 'Article Creation',                               4, 'Article Creation',                              7),
  ( 8, 'Details Pending from Vendor — Costing',          5, 'Details Pending from Vendor — Costing',         8),
  ( 9, 'Details Pending from Vendor — Quantity Ready',   6, 'Details Pending from Vendor',                  12),
  (10, 'Details Pending from Vendor — Color Ready',      6, 'Details Pending from Vendor',                  12),
  (11, 'Details Pending from Vendor — Size Ready',       6, 'Details Pending from Vendor',                  12),
  (12, '360 Costing',                                    6, 'Details Pending from Vendor',                  12),
  (13, 'Sample Seal',                                    7, 'Sample Seal',                                  13),
  (14, 'Costing Approval L1 (Division)',                 8, 'Costing Approval L1 (Division)',               14),
  (15, 'Costing Approval L2 (Cost Committee)',           9, 'Costing Approval L2 (Cost Committee)',         15),
  (16, 'PO Creation',                                   10, 'PO Creation',                                  17),
  (17, 'Grid Satisfaction',                             10, 'PO Creation',                                  17),
  (18, 'PO Approval L1 (Division)',                     11, 'PO Approval L1 (Division)',                    18),
  (19, 'Vendor PO Confirmation',                        12, 'Vendor PO Confirmation',                       19),
  (20, 'PO Approval L2 (PO Committee)',                 13, 'PO Approval L2 (PO Committee)',                20),
  (21, 'SAP PO Creation',                               14, 'SAP PO Creation',                              21);

-- public.ppt_routing_is_short(p_ppt_no): ref_no starts with PRES or APP (any case).
create or replace function V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO varchar)
returns boolean
comment = 'True for vendor (PRES-) and app (APP-) presentations, which show the 14-step routing. Copy of the portal ppt_routing_is_short.'
as $$ regexp_like(coalesce(PPT_NO, ''), '^(PRES|APP).*', 'is') $$;

-- public.ppt_routing_display_no(p_ppt_no, p_step_no)
create or replace function V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(PPT_NO varchar, STEP_NO number)
returns number
comment = 'Shown step number for a stored step (1..21): 14-step number for PRES-/APP- (null for stored 1..3), the stored number for PD. Copy of the portal ppt_routing_display_no.'
as $$
  case
    when STEP_NO is null or STEP_NO < 1 or STEP_NO > 21 then null
    when not V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO) then STEP_NO
    else get(array_construct(null, null, null, 1, 2, 3, 4, 5, 6, 6, 6, 6, 7, 8, 9, 10, 10, 11, 12, 13, 14), STEP_NO - 1)::number
  end
$$;

-- public.ppt_routing_step_name(p_ppt_no, p_step_no)
create or replace function V2RETAIL.PULSE.PPT_ROUTING_STEP_NAME(PPT_NO varchar, STEP_NO number)
returns varchar
comment = 'Shown step name for a stored step (1..21). PRES-/APP-: 9..12 = Details Pending from Vendor, 17 = PO Creation. Copy of the portal ppt_routing_step_name.'
as $$
  case
    when STEP_NO is null or STEP_NO < 1 or STEP_NO > 21 then null
    when V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO) and STEP_NO between 9 and 12 then 'Details Pending from Vendor'
    when V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO) and STEP_NO = 17 then 'PO Creation'
    else get(array_construct(
      'Vendor Appointment', 'Vendor Appointment Approval', 'Vendor Registration', 'Vendor Sample Presentation',
      'Presentation Approval L1 (Division)', 'Presentation Approval L2 (Mgmt Committee)', 'Article Creation',
      'Details Pending from Vendor — Costing', 'Details Pending from Vendor — Quantity Ready',
      'Details Pending from Vendor — Color Ready', 'Details Pending from Vendor — Size Ready',
      '360 Costing', 'Sample Seal', 'Costing Approval L1 (Division)', 'Costing Approval L2 (Cost Committee)',
      'PO Creation', 'Grid Satisfaction', 'PO Approval L1 (Division)', 'Vendor PO Confirmation',
      'PO Approval L2 (PO Committee)', 'SAP PO Creation'), STEP_NO - 1)::varchar
  end
$$;

-- routingSteps.ts stepLabel: '#<shown no> <shown name>', '' when the stored step has no shown step (1..3 for PRES-/APP-).
create or replace function V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(PPT_NO varchar, STEP_NO number)
returns varchar
comment = 'Shown label "#<no> <name>" for a stored step, as the portal shows it (stepLabel in routingSteps.ts); empty when the step is not shown.'
as $$
  iff(V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(PPT_NO, STEP_NO) is null, '',
      '#' || V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(PPT_NO, STEP_NO) || ' ' || V2RETAIL.PULSE.PPT_ROUTING_STEP_NAME(PPT_NO, STEP_NO))
$$;

-- routingSteps.ts totalSteps: 14 for PRES-/APP-, 21 for PD.
create or replace function V2RETAIL.PULSE.PPT_ROUTING_TOTAL_STEPS(PPT_NO varchar)
returns number
comment = 'Steps in the routing shown for this presentation: 14 (PRES-/APP-) or 21 (PD). Copy of totalSteps in routingSteps.ts.'
as $$ iff(V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO), 14, 21) $$;

-- routingSteps.ts displayDoneCount: shown steps whose last stored number <= the stored last-done number.
create or replace function V2RETAIL.PULSE.PPT_ROUTING_DONE_COUNT(PPT_NO varchar, LAST_DONE_STEP_NO number)
returns number
comment = 'Shown steps done, from the stored last-done step (displayDoneCount in routingSteps.ts): a merged step counts once all of it is done; stored 1..3 count as nothing for PRES-/APP-.'
as $$
  iff(V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(PPT_NO),
      iff(coalesce(LAST_DONE_STEP_NO, 0) >= 4, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 5, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 6, 1, 0)
    + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 7, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 8, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 12, 1, 0)
    + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 13, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 14, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 15, 1, 0)
    + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 17, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 18, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 19, 1, 0)
    + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 20, 1, 0) + iff(coalesce(LAST_DONE_STEP_NO, 0) >= 21, 1, 0),
      least(greatest(coalesce(LAST_DONE_STEP_NO, 0), 0), 21))
$$;

grant select on table V2RETAIL.PULSE.PPT_ROUTING_STEP_MAP to role PULSE_SVC_ROLE;
grant select on table V2RETAIL.PULSE.PPT_ROUTING_STEP_MAP to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(varchar) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_IS_SHORT(varchar) to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(varchar, number) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_DISPLAY_NO(varchar, number) to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_STEP_NAME(varchar, number) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_STEP_NAME(varchar, number) to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(varchar, number) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_STEP_LABEL(varchar, number) to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_TOTAL_STEPS(varchar) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_TOTAL_STEPS(varchar) to role PROGRAMMER_DEV_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_DONE_COUNT(varchar, number) to role PULSE_SVC_ROLE;
grant usage on function V2RETAIL.PULSE.PPT_ROUTING_DONE_COUNT(varchar, number) to role PROGRAMMER_DEV_ROLE;
