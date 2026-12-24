-- 24-Dec-2026 V64150 (FLEET - Vehicle Online Paper Master: "add a new card which insurance is going to be expire"):
-- the report's dataset scm_fleet_vehicle_paper reads this view instead of PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY (owner ACCOUNTADMIN,
-- not changeable by DATA_PLATFORM_ADMIN). Same rows and columns (SELECT * of the daily copy GOLD.SCM_VEHICLE_PAPER_DAILY, as that
-- view) plus F_INS_DUE30 = 1 on a vehicle row whose INSURANCE VALIDITY (ON_INSURANCE, text DD-MM-YYYY) falls within 30 days of that
-- day's AS_OF_DATE (0 to 30 days left; already expired = 0, as PAPER EXPIRED counts those). The dataset switch, the measure and the
-- card: pulse/modules/scm_fleet_compliance.py (seed). Owner DATA_PLATFORM_ADMIN; PULSE future grants give PULSE_SVC_ROLE SELECT.
-- 24-Dec-2026 (same day, V64150: "add a separate insurance due card in compliance tab"): + A_INS_DUE = 1 on a Vehicle Log app ALERT
-- row of paper INSURANCE with 0 or more days left (the COMPLIANCE tab reads ALERT rows; its INSURANCE card also counts expired ones).
-- Undo: the dataset's source_object back to V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY, then drop this view.
create or replace view V2RETAIL.PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY_INS copy grants
comment = 'V2Pulse dataset scm_fleet_vehicle_paper (report FLEET - Vehicle Online Paper Master): GOLD.SCM_VEHICLE_PAPER_DAILY as PULSE.V_BI_SCM_VEHICLE_PAPER_DAILY, plus F_INS_DUE30 (vehicle rows: insurance validity 0-30 days after AS_OF_DATE) and A_INS_DUE (ALERT rows: INSURANCE, 0+ days left). 24-Dec-2026 V64150.'
as
select d.*,
       iff(d.ROW_TYPE = 'VEHICLE'
           and try_to_date(d.ON_INSURANCE::varchar, 'DD-MM-YYYY') between d.AS_OF_DATE and dateadd(day, 30, d.AS_OF_DATE), 1, 0) as F_INS_DUE30,
       iff(d.ROW_TYPE = 'ALERT' and upper(d.PAPER) = 'INSURANCE' and d.DAYS_LEFT >= 0, 1, 0) as A_INS_DUE
  from V2RETAIL.GOLD.SCM_VEHICLE_PAPER_DAILY d;
