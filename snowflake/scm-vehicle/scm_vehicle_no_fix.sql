-- V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX: SAP vehicle numbers typed wrongly -> the GPS vehicle number.
-- Read by V2RETAIL.PULSE.V_SCM_VEHICLE_HALT_IN_OUT (v_scm_vehicle_halt_in_out.sql) for every SAP source
-- (loading trip, RDC gate exit, hub dispatch, ZGEHD). Run this file before the view.
-- SAP_KEY / GPS_KEY are the view's vehicle key: letters + digits only, RTO district zero-padded (DL1LAR2371 -> DL01LAR2371).
-- 15-Dec-2026: each pair checked against GPS - the GPS vehicle was at the SAP trip's DC / hub within 6 h of the trip.
-- Add a pair only after that check; numbers with two possible GPS vehicles (HR55AU1807, HR55AU5704, HR55BC7668) and
-- real other vehicles (UP32ST2872) are left out. Fix the number in SAP as well.
create table if not exists V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX (
    sap_key  varchar not null,
    gps_key  varchar not null,
    sap_raw  varchar,
    note     varchar,
    added_on date default current_date()
);

delete from V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX where added_on = '2026-12-15';

insert into V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX (sap_key, gps_key, sap_raw, note, added_on) values
    ('HR55BD4489', 'HR55BC4489', 'HR55BD4489', 'BD for BC - 12 of 13 SAP trips at the GPS stop', '2026-12-15'),
    ('HR55AY6510', 'HR55AQ6540', 'HR55AY6510', '2 chars - 33 of 45', '2026-12-15'),
    ('HR55BD6848', 'HR55BC6848', 'HR55BD6848', 'BD for BC - 7 of 7', '2026-12-15'),
    ('HR55BD5593', 'HR55BC5593', 'HR55BD5593', 'BD for BC - 7 of 7', '2026-12-15'),
    ('HR55AZ2076', 'HR55AZ6016', 'HR55AZ2076', '2 digits - 5 of 5', '2026-12-15'),
    ('HR55AK7135', 'HR55AZ7435', 'HR55AK7135', '2 chars - 3 of 3', '2026-12-15'),
    ('HR55AZ7658', 'HR55AW7658', 'HR55AZ7658', 'Z for W - 2 of 2', '2026-12-15'),
    ('HR55AV483',  'HR55AV0483', 'HR55AV483',  'missing 0', '2026-12-15'),
    ('HR55AU483',  'HR55AV0483', 'HR55AU483',  'U for V, missing 0', '2026-12-15'),
    ('HR55BD036',  'HR55BD0369', 'HR55BD036=', 'last digit cut off', '2026-12-15'),
    ('HRAP9633',   'HR55AP9633', 'HRAP9633',   'missing 55', '2026-12-15'),
    ('RH55BC4663', 'HR55BC4663', 'RH55BC4663', 'RH for HR', '2026-12-15'),
    ('HR55BD4663', 'HR55BC4663', 'HR55BD4663', 'BD for BC', '2026-12-15'),
    ('HE55BC1351', 'HR55BC1351', 'HE55BC1351', 'HE for HR', '2026-12-15'),
    ('HR58BC8644', 'HR55BC8644', 'HR58BC8644', '58 for 55', '2026-12-15'),
    ('HR55AU7080', 'HR55AV7080', 'HR55AU7080', 'U for V', '2026-12-15'),
    ('HR55BC4995', 'HR55BD4995', 'HR55BC4995', 'BC for BD', '2026-12-15'),
    ('HR55AW7685', 'HR55AW7658', 'HR55AW7685', 'digits swapped', '2026-12-15'),
    ('HR55AZ6435', 'HR55AZ7435', 'HR55AZ6435', '6 for 7', '2026-12-15'),
    ('HR55AU9548', 'HR55AU9848', 'HR55AU9548', '5 for 8', '2026-12-15'),
    ('HR55AQ2414', 'HR55AQ1424', 'HR55AQ2414', 'digits swapped', '2026-12-15'),
    ('HR55AU2353', 'HR55AU3053', 'HR55AU2353', 'digits swapped', '2026-12-15'),
    ('HR55B0439',  'HR55BC4397', 'HR55B0439',  'missing C', '2026-12-15'),
    ('BR01GQ5268', 'BR01GQ5270', 'BR01GQ5268', 'last digits', '2026-12-15');

grant select on table V2RETAIL.PULSE.SCM_VEHICLE_NO_FIX to role PULSE_SVC_ROLE;
