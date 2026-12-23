-- 23-Dec-2026 piyush: Vehicle Log app (Supabase xwigicfkhqjmrwrdkfax) - add sets 'vehicles' and 'drivers' to public.scm_gps_export,
-- so SRM_OPS.SP_SCM_GPS_PULL('full') copies the paper / licence expiry dates into BRONZE.SCM_GPS_APP_RAW (SRC = vehicles / drivers).
-- Feeds V2Pulse "FLEET - Vehicle Online Paper Master" (report a1497f6c-...), which until now read only the 06-Nov Excel load.
--
-- Explicit columns only. vehicles: no bank account / fuel card numbers, no upload URLs.
-- drivers: licence fields only - no phone, Aadhaar, PAN, photos.
-- Rebuilt from the live definition: every other branch stays exactly as it is. Run once (refuses to run twice).
-- Run in the Supabase SQL editor / MCP execute_sql as postgres.
do $mig$
declare
  d text;
  anchor text := 'elsif p_set in (''trips''';
  add text := $add$elsif p_set = 'vehicles' then
    select coalesce(jsonb_agg(x order by x->>'id'), '[]'::jsonb) into v_out
    from (
      select jsonb_build_object('id', id, 'registration_no', registration_no, 'model', model, 'company', company,
        'year', year, 'status', status, 'vehicle_status', vehicle_status, 'deactivated_at', deactivated_at,
        'base_location', base_location, 'owner_name', owner_name, 'size_of_vehicle', size_of_vehicle,
        'body_type', body_type, 'fuel_type', fuel_type, 'tank_capacity', tank_capacity, 'chassis_no', chassis_no,
        'engine_no', engine_no, 'registration_date', registration_date, 'manufacture_date', manufacture_date,
        'insurance_policy_no', insurance_policy_no, 'insurance_expiry_date', insurance_expiry_date, 'insurance_status', insurance_status,
        'road_tax_no', road_tax_no, 'road_tax_expiry_date', road_tax_expiry_date, 'road_tax_status', road_tax_status,
        'fitness_receipt_no', fitness_receipt_no, 'fitness_receipt_expiry_date', fitness_receipt_expiry_date,
        'fitness_receipt_status', fitness_receipt_status,
        'pollution_certificate_no', pollution_certificate_no, 'pollution_certificate_expiry_date', pollution_certificate_expiry_date,
        'pollution_certificate_status', pollution_certificate_status,
        'permit_no', permit_no, 'permit_expiry_date', permit_expiry_date, 'permit_status', permit_status,
        'updated_at', updated_at) x
      from evlog.vehicles
      order by id
      offset v_off limit v_lim) s;

  elsif p_set = 'drivers' then
    select coalesce(jsonb_agg(x order by x->>'id'), '[]'::jsonb) into v_out
    from (
      select jsonb_build_object('id', id, 'name', name, 'employee_id', employee_id, 'status', status, 'is_active', is_active,
        'assigned_vehicle_id', assigned_vehicle_id, 'vehicle_id', vehicle_id, 'license_no', license_no,
        'license_expiry_date', license_expiry_date, 'license_status', license_status, 'updated_at', updated_at) x
      from evlog.drivers
      order by id
      offset v_off limit v_lim) s;

  $add$;
begin
  d := pg_get_functiondef('public.scm_gps_export(text,text,date,integer,integer)'::regprocedure);
  if position('p_set = ''vehicles''' in d) > 0 then
    raise exception 'scm_gps_export already has the vehicles set';
  end if;
  if (length(d) - length(replace(d, anchor, ''))) / length(anchor) <> 1 then
    raise exception 'anchor not found exactly once';
  end if;
  execute replace(d, anchor, add || anchor);
end
$mig$;
