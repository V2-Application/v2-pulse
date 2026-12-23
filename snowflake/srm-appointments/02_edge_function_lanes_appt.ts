/**
 * SRM APPOINTMENTS -> Snowflake: the change to Supabase v2srm edge function push-srm-reports-to-snowflake
 * (23-Dec-2026). Kept here so the SRM team can carry it into their repo: if the function is redeployed
 * from a copy without these lines, BRONZE.SRM_APPOINTMENTS stops updating and the V2Pulse report goes stale.
 *
 * No SRM database object is created or changed. The three lanes read existing tables with the function's
 * service_role client (the `source` path the plant / presentations lanes already use).
 *
 * 1. Spec gets two optional fields:
 *      select?: string;   // PostgREST select list for a source table (embeds FK tables); default = the cols' fields
 *      replace?: boolean; // publish replaces the WHOLE table (latest copy only) and never skips on "already loaded"
 *
 * 2. fetchReport, source path:  .select(spec.select ?? cols, { count: "exact" })
 *
 * 3. loadOne: the "already loaded today" skip is bypassed when spec.replace, and the publish delete is
 *      "DELETE FROM " + live + (spec.replace ? "" : " WHERE SNAPSHOT_DATE = '" + day + "'")
 *
 * 4. Companion lanes: a call that asks for `pp` also runs appt / appt_vendors / appt_people, so the existing
 *    cron push-srm-pp-to-snowflake (jobid 1147, 07:30 / 10:30 / 13:30 / 16:30 IST) refreshes them and no
 *    cron job has to be added in the SRM database:
 *      const COMPANIONS: Record<string, string[]> = { pp: ["appt", "appt_vendors", "appt_people"] };
 *      for (const r of [...reports]) for (const c of COMPANIONS[r] ?? []) if (!reports.includes(c)) reports.push(c);
 *
 * 5. The SPEC entries: */
const SPEC_APPT = {
  appt: {
    table: "SRM_APPOINTMENTS",
    rpc: "",
    source: "appointments",
    order: "id",
    replace: true,
    select: "id,appointment_number,status,appointment_date,preferred_visit_date,vendor_id,vendor_display_name_override," +
      "walk_in_vendor_name,is_walk_in,division,subdivision,major_category,presentation_type,sample_type,sample_count," +
      "purpose_of_visit,notes,buyer_notes,meeting_with_buyer,confirmed_by,confirmed_at,actioned_by_group,rejection_reason," +
      "sent_back_reason,outcome_remarks,buying_month,created_at,updated_at," +
      "appointment_slots(display_name,slot_time,sort_order),seasons(name)",
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["APPOINTMENT_ID", "id", "varchar"],
      ["APPOINTMENT_NO", "appointment_number", "varchar"],
      ["STATUS", "status", "varchar"],
      ["VISIT_DATE", "appointment_date", "date"],
      ["PREFERRED_VISIT_DATE", "preferred_visit_date", "date"],
      ["SLOT", "appointment_slots.display_name", "varchar"],
      ["SLOT_TIME", "appointment_slots.slot_time", "varchar"],
      ["SLOT_SORT", "appointment_slots.sort_order", "number"],
      ["VENDOR_ID", "vendor_id", "varchar"],
      ["VENDOR_NAME_OVERRIDE", "vendor_display_name_override", "varchar"],
      ["WALK_IN_VENDOR_NAME", "walk_in_vendor_name", "varchar"],
      ["IS_WALK_IN", "is_walk_in", "boolean"],
      ["DIVISION", "division", "varchar"],
      ["SUB_DIVISION", "subdivision", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "json"],
      ["SEASON", "seasons.name", "varchar"],
      ["PRESENTATION_TYPE", "presentation_type", "varchar"],
      ["SAMPLE_TYPE", "sample_type", "varchar"],
      ["SAMPLE_COUNT", "sample_count", "number"],
      ["PURPOSE_OF_VISIT", "purpose_of_visit", "varchar"],
      ["NOTES", "notes", "varchar"],
      ["BUYER_NOTES", "buyer_notes", "varchar"],
      ["MEETING_WITH_ID", "meeting_with_buyer", "varchar"],
      ["CONFIRMED_BY_ID", "confirmed_by", "varchar"],
      ["CONFIRMED_AT", "confirmed_at", "timestamp_tz"],
      ["ACTIONED_BY_GROUP", "actioned_by_group", "varchar"],
      ["REJECTION_REASON", "rejection_reason", "varchar"],
      ["SENT_BACK_REASON", "sent_back_reason", "varchar"],
      ["OUTCOME_REMARKS", "outcome_remarks", "varchar"],
      ["BUYING_MONTH", "buying_month", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },
  appt_vendors: {
    table: "SRM_APPT_VENDORS",
    rpc: "",
    source: "vendors",
    order: "id",
    replace: true,
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["VENDOR_ID", "id", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["COMPANY_NAME", "company_name", "varchar"],
      ["VENDOR_CITY", "vendor_city", "varchar"],
    ],
  },
  appt_people: {
    table: "SRM_APPT_PEOPLE",
    rpc: "",
    source: "profiles",
    order: "id",
    replace: true,
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["USER_ID", "id", "varchar"],
      ["FIRST_NAME", "first_name", "varchar"],
      ["LAST_NAME", "last_name", "varchar"],
    ],
  },
};
export default SPEC_APPT;
