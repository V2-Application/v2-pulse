-- Pulse Mart: forget the shadow checks these 7 datasets collected before 0017 (2026-10-29 ~15:00 IST).
-- Their failures came from the old 7-day check window (in-transit/pending rows dropped from old dates,
-- HR rows changed on old joining dates), not from the copies as they are now, and they would block the
-- datasets for 7 days. Passed checks from that period are cleared too, so each dataset must earn
-- shadow_min_checks fresh matches against live Snowflake answers before it serves.
delete from mart.shadow_check
 where ts < '2026-10-29 09:30:00+00'
   and code in ('co_intransit', 'wm_hub_intransit', 'wm_asn_intransit_ge_pend',
                'hr_employee', 'hr_gratuity_reversal', 'hr_loc_salary', 'hr_salary_paid');
