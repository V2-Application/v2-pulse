/**
 * push-srm-reports-to-snowflake
 *
 * Lands the four SRM report snapshots, plus the plant lane, into V2RETAIL.BRONZE, replacing
 * the Snowflake-side fetch half of SP_SRM_LOAD.
 *
 * WHY THIS EXISTS. SP_SRM_LOAD called the four report RPCs from inside Snowflake using the
 * Supabase *publishable* (anon) key. On 2026-09-08 migration
 * harden_anon_execute_on_unguarded_security_definer revoked anon EXECUTE on 585 SECURITY
 * DEFINER functions -- correctly: they return PO/vendor rows and the publishable key ships in
 * the client bundle. All four SRM RPCs were caught in that sweep, so every load from
 * 2026-09-08 failed HTTP 401 / 42501 permission denied for function, silently, into task
 * history, for 13 days.
 *
 * Running the fetch HERE fixes that at the root: this function talks to the database as
 * service_role, which kept its EXECUTE grant. No anon grant has to be reopened, and no
 * privileged Supabase key has to be handed to Snowflake. It also removes Snowflake's outbound
 * dependency on Supabase entirely -- the SRM_SUPABASE_ACCESS external access integration and
 * the SUPABASE_ANON_KEY secret become dead weight once the old tasks are retired.
 *
 * Shape is copied deliberately from push-tna-report-to-snowflake: staged load in SRM_STAGE,
 * row-count gate, publish only after the gate passes.
 *
 * ONE DELIBERATE DIFFERENCE FROM THE TNA PUSH: these tables are SNAPSHOT-APPEND, not
 * full-replace. They hold history keyed on SNAPSHOT_DATE (routing alone holds 174k rows across
 * snapshots). INSERT OVERWRITE -- which the TNA push uses -- would destroy every prior
 * snapshot. Publish here is therefore DELETE today's snapshot + INSERT, exactly as SP_SRM_LOAD
 * did. The two-statement window only ever affects the day being rewritten.
 *
 * Snowflake side, after this took over (2026-09-22): T_SRM_{ROUTING,PPT,FABRIC,ASN}_DAILY are
 * SUSPENDED, T_SRM_LOG_LANDED writes LOAD_LOG from what landed here so V_LOAD_HEALTH keeps
 * working, and T_SRM_ROUTING_EXCEL became a standalone 08:30 IST task instead of a child of
 * the routing loader.
 *
 * 2026-10-22: a fifth lane, `plant`, lands public.po_child_sap_plant (the plant SRM sent to
 * SAP for each SRM PO vs the plant SAP has now) into BRONZE.SRM_PO_CHILD_SAP_PLANT for the
 * PO-PENDING RAG dashboard's "Plant changed?" status. It has no RPC, so its spec names a
 * `source` table that is read directly (service_role), paged, with an exact server count.
 * T_SRM_LOG_LANDED does not cover it yet.
 *
 * 2026-11-23: a sixth lane, `presentations`, lands public.srm_presentations (one row per PPT:
 * source, status, division/sub-division, received/approved/PO dates) into
 * BRONZE.SRM_PRESENTATIONS for the B&M DASHBOARD PRESENTATION columns (TTL PPT, PPT REC MTD).
 * Same `source`-table path as plant. It is NOT in the default report list, so the old
 * all-lanes call is unchanged; it runs from cron push-srm-ppt-presentations-to-snowflake
 * (?report=ppt,presentations).
 *
 * 2026-11-23: transport moved off the Lovable connector gateway (its Snowflake OAuth token expired
 * on 10-Nov-2026, which is why every lane here stopped landing after 9/10-Nov) onto sf-keypair.ts
 * -- the same key-pair module (user SRM_SVC, role SRM_PUSH_RW) the TNA / ASN / PO-date / GRC
 * pushes moved to on 11-Nov. runSf keeps its signature and return shape, so nothing else changed.
 * SRM_PUSH_RW was granted write on BRONZE.SRM_PRESENTATIONS and BRONZE.SRM_PPT_ROUTING_PENDING
 * only; routing / fabric / asn / plant targets still need grants before their lanes are re-enabled.
 *
 * 2026-11-24: a seventh lane, `ppt_all`, lands list_ppt_routing for EVERY PPT (all statuses, all
 * prefixes, hold included) into BRONZE.SRM_PPT_ROUTING_ALL, so V2Pulse (PULSE.V_BI_PPT_ROUTING) can
 * show the PPT -> PO Routing page's five tiles (total / pending / done / on hold / rejected) for the
 * Vendor, PD and App tabs. One call (p_limit 20000), not offset paging, so a row moving between pages
 * mid-read cannot be lost or doubled. Not in the default list; runs from its own cron with force=1
 * so each slot refreshes the snapshot (the page is live).
 *
 * 2026-12-16: an eighth lane, `pp`, lands RPC export_pp_article_status_v1 (Operations > PP Sample, one row
 * per PO x article: TAB_STATUS = portal tab, IS_DRAFT = Drafts tab, same status logic as
 * get_pp_tab_metrics_v2) into BRONZE.SRM_PP_ARTICLE_STATUS for the V2Pulse PP SAMPLE reports. One call
 * (p_limit 100000), like ppt_all. Not in the default list; runs from its own cron with ?report=pp&force=1.
 *
 * 2026-12-23: three lanes for the V2Pulse NEXT 7 DAYS VENDOR MEETING report, all READ-ONLY `source` reads of existing
 * tables (nothing is created in this database): `appt` = public.appointments with its slot and season names (PostgREST
 * embeds over their foreign keys, Spec.select) -> BRONZE.SRM_APPOINTMENTS, `appt_vendors` = vendors (id, code, name, city)
 * -> BRONZE.SRM_APPT_VENDORS, `appt_people` = profiles (id, first / last name only) -> BRONZE.SRM_APPT_PEOPLE. They are
 * `replace` lanes (the publish replaces the whole table, latest copy only, and never skips) and COMPANIONS of `pp`, so the
 * existing cron push-srm-pp-to-snowflake runs them and no cron job was added. Copy kept in the V2Pulse repo at
 * snowflake/srm-appointments/02_edge_function_lanes_appt.ts.
 *
 * 2026-12-23 (v50): a fourth such lane, `appt_mtg` = vendor_meeting_reports (station, account manager, vendor / buyer
 * in-out, PPT no., articles, samples, remarks; no contact number) -> BRONZE.SRM_APPT_MEETINGS, also a `pp` companion.
 *
 * 2026-12-24 (v51): lane `sampling` = RPC export_sampling_productivity_v1 (SRM Presentations > Sampling Productivity:
 * date x process x MP, BGT vs ACT qty, Eff %, styles + R2 photo links) -> BRONZE.SRM_SAMPLING_PRODUCTIVITY for the V2Pulse
 * SAMPLING PRODUCTIVITY detail and one-liner reports. A `replace` lane and a `pp` companion like the appt lanes. It is the
 * only lane with allowEmpty: the table starts empty and an empty copy is the truth there, not a failed read. Full copy of
 * this function kept in the V2Pulse repo at snowflake/sampling-productivity/push-srm-reports-to-snowflake/.
 *
 * 2026-12-30 (v52): lanes `vkyc` = vendor_kyc (vendor code / name, KYC status, total and V2 capacity, machines; no contact,
 * licence or video data) -> BRONZE.SRM_VENDOR_KYC and `vkyc_line` = vendor_kyc_line (the vendor's MAJ CATs with the 12 monthly
 * qty / machines for Jan-Dec 2027, PLAN_QTY / PLAN_MACH as JSON array text) -> BRONZE.SRM_VENDOR_KYC_LINE, for the V2Pulse
 * VENDOR WISE MAJ CAT WISE CAPACITY VS PLAN VS PO RAISE report (B&M > T&A > VENDOR MANAGEMENT). Read-only `source` reads,
 * `replace` lanes and `pp` companions like the appt lanes; nothing is created in this database.
 */
import { createClient } from "https://esm.sh/@supabase/supabase-js@2.52.1";
import { sfStatement } from "./sf-keypair.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
};

const SF_DATABASE = "V2RETAIL";
const SF_SCHEMA = "BRONZE";
const SF_STAGE_SCHEMA = "SRM_STAGE";
const SF_WAREHOUSE = "COMPUTE_WH";

const PAGE_ROWS = 500; // rows per gateway INSERT, same as the TNA push

type Col = [string, string, string]; // [target column, json field, snowflake type]

interface Spec {
  table: string;
  rpc: string;
  envelope: string | null; // routing returns {rows:[...], total:n}
  page: number | null; // null = single p_page/p_page_size call
  prefixes?: string[]; // ppt is fetched once per source prefix
  source?: string; // read this table directly instead of calling rpc (plant)
  order?: string; // stable paging key for a source table
  select?: string; // PostgREST select list for a source table (embeds FK tables); default = the cols' fields
  replace?: boolean; // publish replaces the WHOLE table (latest copy only) and never skips on "already loaded"
  allowEmpty?: boolean; // an empty source is valid (publish the empty copy) instead of refusing
  base: Record<string, unknown>;
  cols: Col[];
}

/**
 * Mirrors the SPEC dict in SP_SRM_LOAD one-for-one -- same RPCs, same parameters, same target
 * column order, same types. Any drift here silently changes the report, so it is transcribed
 * rather than re-derived.
 */
const SPEC: Record<string, Spec> = {
  routing: {
    table: "SRM_ROUTING_CURRENT_STATUS",
    rpc: "get_routing_status_detail_v1",
    envelope: "rows",
    page: 1000,
    base: { p_po_type: "bulk" },
    cols: [
      ["PO_NUMBER", "po_number", "number"],
      ["MACRO_ROUTING", "macro_routing", "varchar"],
      ["MICRO_ROUTING", "micro_routing", "varchar"],
      ["MTH", "mth", "varchar"],
      ["MTH_KEY", "mth_key", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["SEGMENT", "segment", "varchar"],
      ["DIVISION", "division", "varchar"],
      ["SUB_DIVISION", "sub_division", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["PO_QTY", "po_qty", "number(20,3)"],
      ["ROUTING_INT_BGT_DT", "routing_int_bgt_dt", "date"],
      ["ROUTING_REVISED_DONE_DT", "routing_revised_done_dt", "date"],
      ["ROUTING_LATEST_REVISED_DT", "routing_latest_revised_dt", "date"],
      ["REVISION_COUNT", "revision_count", "number"],
      ["OVERAGEING_SRC", "overageing", "number"],
      ["OVERAGEING_INITIAL", "overageing_initial", "number"],
      ["OVERAGEING_REVISED", "overageing_revised", "number"],
      ["PIC", "pic", "varchar"],
    ],
  },
  ppt: {
    table: "SRM_PPT_ROUTING_PENDING",
    rpc: "list_ppt_routing",
    envelope: null,
    page: 1000,
    prefixes: ["PRES", "V2PD"],
    base: { p_status: "pending", p_exclude_hold: true, p_sort_dir: "asc" },
    cols: [
      ["PPT_SOURCE", "_prefix", "varchar"],
      ["PRESENTATION_ID", "presentation_id", "varchar"],
      ["PPT_NO", "ppt_no", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["DIVISION", "division", "varchar"],
      ["SUBDIVISION", "subdivision", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["LAST_UPDATE_AT", "last_update_at", "timestamp_tz"],
      ["LAST_DONE_AT", "last_done_at", "timestamp_tz"],
      ["CURRENT_PENDING_STEP_NO", "current_pending_step_no", "number"],
      ["CURRENT_PENDING_STEP_NAME", "current_pending_step_name", "varchar"],
      ["STEPS_DONE", "steps_done", "number"],
      ["LAST_DONE_STEP_NO", "last_done_step_no", "number"],
      ["DONE_STEP_NOS", "done_step_nos", "json"],
      ["SRM_STATUS", "srm_status", "varchar"],
      ["PO_NUMBER", "po_number", "varchar"],
    ],
  },
  ppt_all: {
    table: "SRM_PPT_ROUTING_ALL",
    rpc: "list_ppt_routing",
    envelope: null,
    page: 20000,
    base: { p_exclude_hold: false, p_sort_dir: "asc" },
    cols: [
      ["PRESENTATION_ID", "presentation_id", "varchar"],
      ["PPT_NO", "ppt_no", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["DIVISION", "division", "varchar"],
      ["SUBDIVISION", "subdivision", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["LAST_UPDATE_AT", "last_update_at", "timestamp_tz"],
      ["LAST_DONE_AT", "last_done_at", "timestamp_tz"],
      ["CURRENT_PENDING_STEP_NO", "current_pending_step_no", "number"],
      ["CURRENT_PENDING_STEP_NAME", "current_pending_step_name", "varchar"],
      ["STEPS_DONE", "steps_done", "number"],
      ["LAST_DONE_STEP_NO", "last_done_step_no", "number"],
      ["DONE_STEP_NOS", "done_step_nos", "json"],
      ["SRM_STATUS", "srm_status", "varchar"],
      ["PO_NUMBER", "po_number", "varchar"],
    ],
  },
  pp: {
    table: "SRM_PP_ARTICLE_STATUS",
    rpc: "export_pp_article_status_v1",
    envelope: null,
    page: 100000, // one call (~26k rows on 16-Dec-2026), like ppt_all
    base: {},
    cols: [
      ["PO_NUMBER", "po_number", "varchar"],
      ["ART12", "art12", "varchar"],
      ["ART10", "art10", "varchar"],
      ["GEN_ART", "gen_art", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["VENDOR_CITY", "vendor_city", "varchar"],
      ["COLOR_CODE", "color_code", "varchar"],
      ["COLOR_NAME", "color_name", "varchar"],
      ["VENDOR_DESIGN_NO", "vendor_design_no", "varchar"],
      ["ARTICLE_DESC", "article_desc", "varchar"],
      ["QTY", "qty", "number(20,3)"],
      ["DIVISION", "division", "varchar"],
      ["SUB_DIVISION", "subdivision", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["GRC_DEL_DT_RAW", "grc_del_dt", "varchar"],
      ["DELIVERY_DATE_RAW", "delivery_date", "varchar"],
      ["ZCURRENT_PROCESS", "zcurrent_process", "varchar"],
      ["ARTICLE_STATUS", "article_status", "varchar"],
      ["TAB_STATUS", "tab_status", "varchar"],
      ["IS_DRAFT", "is_draft", "boolean"],
      ["STATUS_SOURCE", "status_source", "varchar"],
      ["INSPECTION_DECISION", "inspection_decision", "varchar"],
      ["INSPECTED_AT", "inspected_at", "timestamp_tz"],
      ["INSPECTOR_NAME", "inspector_name", "varchar"],
      ["INSPECTION_COMMENTS", "inspection_comments", "varchar"],
      ["RECEIVED_AT", "received_at", "timestamp_tz"],
      ["RECEIVED_BY", "received_by", "varchar"],
      ["PP_SENT_AT", "pp_sent_at", "timestamp_tz"],
      ["PP_APPROVED_AT", "pp_approved_at", "timestamp_tz"],
      ["DAYS_PENDING", "days_pending", "number"],
      ["REJECTION_REMARKS", "rejection_remarks", "varchar"],
      ["HOLD_REMARKS", "hold_remarks", "varchar"],
      ["APPROVAL_REMARKS", "approval_remarks", "varchar"],
      ["LATEST_REMARK", "latest_remark", "varchar"],
      ["LATEST_REMARK_BY", "latest_remark_by", "varchar"],
      ["LATEST_REMARK_AT", "latest_remark_at", "timestamp_tz"],
    ],
  },
  fabric: {
    table: "SRM_FABRIC_ROUTING_PENDING",
    rpc: "list_fabric_routing_v2",
    envelope: null,
    page: 500,
    base: { p_tab: "pending" },
    cols: [
      ["ROUTING_ID", "id", "varchar"],
      ["PRESENTATION_ID", "srm_presentation_id", "varchar"],
      ["PPT_NO", "ppt_no", "varchar"],
      ["PPT_TYPE", "ppt_type", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["CITY", "city", "varchar"],
      ["DIVISION", "division", "varchar"],
      ["SUB_DIVISION", "sub_division", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["SSN", "ssn", "varchar"],
      ["APPROVED_BY_1", "approved_by_1", "varchar"],
      ["APPROVED_BY_2", "approved_by_2", "varchar"],
      ["ROI", "roi", "number(20,4)"],
      ["PRES_STATUS", "pres_status", "varchar"],
      ["DESIGN_NO", "design_no", "varchar"],
      ["PRICE", "price", "number(20,4)"],
      ["FABRIC", "fabric", "varchar"],
      ["PRES_CREATED_AT", "pres_created_at", "timestamp_tz"],
      ["ROUTING_STATUS", "routing_status", "varchar"],
      ["CURRENT_PENDING_STEP_NO", "current_pending_step_no", "number"],
      ["CURRENT_PENDING_STEP_NAME", "current_pending_step_name", "varchar"],
      ["STEPS_DONE", "steps_done", "number"],
      ["LAST_DONE_STEP_NO", "last_done_step_no", "number"],
      ["DONE_STEP_NOS", "done_step_nos", "json"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["LAST_DONE_AT", "last_done_at", "timestamp_tz"],
    ],
  },
  asn: {
    table: "SRM_ASN_READY",
    rpc: "get_ready_for_asn_list",
    envelope: null,
    page: null,
    base: {
      p_subdivisions: null,
      p_divisions: null,
      p_po_prefixes: null,
      p_major_categories: null,
      p_search: null,
    },
    cols: [
      ["PO_NUMBER", "po_num", "varchar"],
      ["VENDOR_CODE", "vcode", "varchar"],
      ["VENDOR_NAME", "vname", "varchar"],
      ["ARTICLE_COUNT", "art_count", "number"],
      ["PENDING_QTY", "pend_qty", "number(20,3)"],
      ["QC_DATE_RAW", "qc_date", "varchar"],
      ["SUB_DIVISION", "subdiv", "varchar"],
      ["DIVISION", "div", "varchar"],
    ],
  },
  plant: {
    table: "SRM_PO_CHILD_SAP_PLANT",
    rpc: "",
    source: "po_child_sap_plant",
    order: "sap_po_number",
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["SAP_PO_NUMBER", "sap_po_number", "varchar"],
      ["SENT_PLANT", "sent_plant", "varchar"],
      ["SAP_PLANT", "sap_plant", "varchar"],
      ["MOVED", "moved", "boolean"],
      ["MOVED_ON", "moved_on", "date"],
      ["MOVED_BY", "moved_by", "varchar"],
      ["MOVED_CHANGENR", "moved_changenr", "varchar"],
      ["SAP_PLANT_CHECKED_AT", "sap_plant_checked_at", "timestamp_tz"],
    ],
  },
  presentations: {
    table: "SRM_PRESENTATIONS",
    rpc: "",
    source: "srm_presentations",
    order: "id",
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["PRESENTATION_ID", "id", "varchar"],
      ["REF_NO", "ref_no", "varchar"],
      ["SOURCE", "source", "varchar"],
      ["STATUS", "status", "varchar"],
      ["SUBMISSION_TYPE", "submission_type", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["DIVISION", "division", "varchar"],
      ["SUB_DIVISION", "sub_division", "varchar"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["RECEIVED_AT", "received_at", "timestamp_tz"],
      ["APPROVED_AT", "approved_at", "timestamp_tz"],
      ["CATEGORY_HEAD_DECISION", "category_head_decision", "varchar"],
      ["CATEGORY_HEAD_DECISION_AT", "category_head_decision_at", "timestamp_tz"],
      ["PO_NUMBER", "po_number", "varchar"],
      ["PO_CREATED_AT", "po_created_at", "timestamp_tz"],
      ["CLOSED_AT", "closed_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },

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
  appt_mtg: {
    table: "SRM_APPT_MEETINGS",
    rpc: "",
    source: "vendor_meeting_reports",
    order: "id",
    replace: true,
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["MEETING_ID", "id", "varchar"],
      ["APPOINTMENT_ID", "appointment_id", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["CATEGORY", "department", "varchar"],
      ["SUB_DIVISION", "sub_division", "varchar"],
      ["SAMPLE_TYPE", "sample_type", "varchar"],
      ["MEETING_TYPE", "meeting_type", "varchar"],
      ["VENDOR_STATUS", "vendor_status", "varchar"],
      ["PERSON_TO_MEET", "person_to_meet", "varchar"],
      ["VENDOR_IN_TIME", "vendor_in_time", "timestamp_tz"],
      ["BUYER_IN_TIME", "buyer_in_time", "timestamp_tz"],
      ["BUYER_OUT_TIME", "buyer_out_time", "timestamp_tz"],
      ["VENDOR_OUT_TIME", "vendor_out_time", "timestamp_tz"],
      ["VENDOR_TAT_MINUTES", "vendor_tat_minutes", "number"],
      ["PPT_NO", "ppt_no", "varchar"],
      ["TOTAL_ARTICLES", "total_articles", "number"],
      ["ARTICLES_APPROVED", "articles_approved", "number"],
      ["ARTICLES_REJECTED", "articles_rejected", "number"],
      ["SAMPLES_LEFT_IN_HO", "samples_left_in_ho", "number"],
      ["APPROVAL_REJECTION_DONE_BY", "approval_rejection_done_by", "varchar"],
      ["PPT_NOTING_DONE_BY", "ppt_noting_done_by", "varchar"],
      ["BUYER_REMARKS", "buyer_remarks", "varchar"],
      ["COSTING_REMARKS", "costing_remarks", "varchar"],
      ["FINAL_REMARKS", "final_remarks", "varchar"],
      ["STATION_NO", "station_no", "number"],
      ["ACCOUNT_MANAGER", "account_manager", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },
  sampling: {
    table: "SRM_SAMPLING_PRODUCTIVITY",
    rpc: "export_sampling_productivity_v1",
    envelope: null,
    page: 100000, // one call, like pp
    replace: true,
    allowEmpty: true,
    base: {},
    cols: [
      ["ENTRY_ID", "id", "varchar"],
      ["ENTRY_DATE", "entry_date", "date"],
      ["ENTRY_MONTH", "entry_month", "varchar"],
      ["PROCESS", "process", "varchar"],
      ["MP_NAME", "mp_name", "varchar"],
      ["BGT_QTY", "bgt_qty", "number(12,2)"],
      ["ACT_QTY", "act_qty", "number(12,2)"],
      ["EFF_PCT", "eff_pct", "number(8,2)"],
      ["REMARKS", "remarks", "varchar"],
      ["STYLE_COUNT", "style_count", "number"],
      ["PHOTO_COUNT", "photo_count", "number"],
      ["STYLE_NOS", "style_nos", "varchar"],
      ["STYLES_JSON", "styles_json", "varchar"],
      ["ENTERED_BY", "created_by_name", "varchar"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },
  vkyc: {
    table: "SRM_VENDOR_KYC",
    rpc: "",
    source: "vendor_kyc",
    order: "id",
    replace: true,
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["KYC_ID", "id", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["VENDOR_NAME", "vendor_name", "varchar"],
      ["STATUS", "status", "varchar"],
      ["TOTAL_CAPACITY", "total_capacity", "number"],
      ["V2_CAPACITY", "v2_capacity", "number"],
      ["TOTAL_MACHINES", "total_machines", "number"],
      ["V2_MACHINES", "v2_machines", "number"],
      ["V2_MACHINES_12M", "v2_machines_12m", "number"],
      ["QC_DONE", "qc_done", "boolean"],
      ["SUBMITTED_AT", "submitted_at", "timestamp_tz"],
      ["CREATED_AT", "created_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },
  vkyc_line: {
    table: "SRM_VENDOR_KYC_LINE",
    rpc: "",
    source: "vendor_kyc_line",
    order: "id",
    replace: true,
    envelope: null,
    page: 1000,
    base: {},
    cols: [
      ["LINE_ID", "id", "varchar"],
      ["KYC_ID", "kyc_id", "varchar"],
      ["VENDOR_CODE", "vendor_code", "varchar"],
      ["SORT", "sort", "number"],
      ["MAJOR_CATEGORY", "major_category", "varchar"],
      ["VENDOR_COMMIT_QTY", "vendor_commit_qty", "number"],
      ["MACHINES_ALLOTTED_V2", "machines_allotted_v2", "number"],
      ["PLAN_QTY", "plan_qty", "json"],
      ["PLAN_MACH", "plan_mach", "json"],
      ["SUBDIV_APPROVED_AT", "subdiv_approved_at", "timestamp_tz"],
      ["UPDATED_AT", "updated_at", "timestamp_tz"],
    ],
  },
};

// A call that asks for the key lane also runs these (so an existing cron job drives them).
const COMPANIONS: Record<string, string[]> = { pp: ["appt", "appt_vendors", "appt_people", "appt_mtg", "sampling", "vkyc", "vkyc_line"] };

async function runSf(
  statement: string,
  bindings?: Record<string, { type: string; value: string }>,
) {
  return await sfStatement(
    { database: SF_DATABASE, schema: SF_SCHEMA, warehouse: SF_WAREHOUSE, timeoutS: 180 },
    statement,
    bindings,
  );
}

async function sfScalar(sql: string): Promise<number> {
  const r = await runSf(sql);
  return Number(r?.data?.[0]?.[0] ?? 0);
}

/**
 * Transcribed from SP_SRM_LOAD._cast so landed values stay identical to what the Snowflake-side
 * loader produced. In particular:
 *  - varchar trims and maps '' to NULL (a blank from the portal means absence, not empty string)
 *  - json keeps the array as its JSON TEXT, which is what DONE_STEP_NOS has always held
 */
function castExpr(col: Col): string {
  const field = col[1];
  const typ = col[2];
  const src = "value:" + field;
  if (typ === "json") {
    return "case when " + src + " is null then null else to_varchar(" + src + ") end";
  }
  if (typ === "varchar") {
    return "nullif(trim(coalesce(" + src + "::varchar,'')),'')";
  }
  return "try_cast(" + src + "::varchar as " + typ + ")";
}

function istDay(): string {
  // SNAPSHOT_DATE is IST, never UTC and never the Snowflake session date (sessions there run
  // US Pacific). A UTC date would mis-stamp every morning run by a day.
  return new Date(Date.now() + 5.5 * 3600 * 1000).toISOString().slice(0, 10);
}

interface FetchResult {
  rows: Record<string, unknown>[];
  serverTotal: number;
  notes: string[];
}

async function fetchReport(
  supabase: ReturnType<typeof createClient>,
  report: string,
): Promise<FetchResult> {
  const spec = SPEC[report];
  const notes: string[] = [];

  // A plain table (no RPC): page it in a stable order and hold it to the server's exact count,
  // with the same short-read rule as the RPC lanes.
  if (spec.source) {
    const cols = spec.cols.map((c) => c[1]).join(",");
    const out: Record<string, unknown>[] = [];
    let total: number | null = null;
    for (let from = 0; ; from += spec.page!) {
      const { data, error, count } = await supabase.from(spec.source)
        .select(spec.select ?? cols, { count: "exact" })
        .order(spec.order!, { ascending: true })
        .range(from, from + spec.page! - 1);
      if (error) throw new Error(spec.source + " read failed: " + error.message);
      if (total === null) total = count ?? 0;
      const batch = (data ?? []) as Record<string, unknown>[];
      out.push(...batch);
      if (batch.length < spec.page! || out.length >= total) break;
      if (from > 500000) throw new Error("paging runaway at offset " + from);
    }
    if (out.length !== total) {
      throw new Error("short read: got " + out.length + ", server reported " + total);
    }
    return { rows: out, serverTotal: total ?? 0, notes };
  }

  const onePass = async (extra: Record<string, unknown>, tag?: string) => {
    const out: Record<string, unknown>[] = [];
    let offset = 0;
    let total: number | null = null;

    while (true) {
      const body: Record<string, unknown> = { ...spec.base, ...extra };
      if (spec.page === null) {
        body.p_page = 1;
        body.p_page_size = 100000;
      } else {
        body.p_limit = spec.page;
        body.p_offset = offset;
      }

      const { data, error } = await supabase.rpc(spec.rpc, body);
      if (error) throw new Error(spec.rpc + " failed: " + error.message);

      const envelope = spec.envelope;
      const batch: Record<string, unknown>[] = envelope
        ? ((data as Record<string, unknown>)?.[envelope] as Record<string, unknown>[]) ?? []
        : ((data as Record<string, unknown>[]) ?? []);

      if (envelope && total === null) {
        total = Number((data as Record<string, unknown>)?.total ?? 0);
      }
      if (batch.length === 0) break;
      if (total === null) total = Number(batch[0]?.total_count ?? 0);
      if (tag) for (const b of batch) b._prefix = tag;

      out.push(...batch);

      if (spec.page === null || batch.length < spec.page || out.length >= (total ?? 0)) break;
      offset += batch.length;
      if (offset > 500000) throw new Error("paging runaway at offset " + offset);
    }

    // A short read means the RPC returned fewer rows than it says exist. Publishing that would
    // silently drop POs from the report, so it is an error, not a warning.
    if (total !== null && out.length !== total) {
      throw new Error("short read: got " + out.length + ", server reported " + total);
    }
    return { rows: out, total: total ?? 0 };
  };

  if (spec.prefixes) {
    let rows: Record<string, unknown>[] = [];
    let serverTotal = 0;
    for (const p of spec.prefixes) {
      const r = await onePass({ p_ref_prefix: p }, p);
      notes.push(p + "=" + r.rows.length);
      rows = rows.concat(r.rows);
      serverTotal += r.total;
    }
    return { rows, serverTotal, notes };
  }

  const r = await onePass({});
  return { rows: r.rows, serverTotal: r.total, notes };
}

/**
 * The ASN report's mandatory second step. The portal RPC returns only 8 of the report's 13
 * columns, so the SAP-side ones are materialised per PO. It MUST run in the same window as the
 * load: it is keyed on this snapshot's PO set, and skipping it silently strips five columns for
 * every PO that moved (the first port of this missed it and left 244 enrichment rows against
 * 276 POs). Materialised rather than joined live because VW_PO_PENDING_NEW sits over 142M-row
 * SAP tables and costs ~16s a query.
 *
 * Coverage is well under 100% by design -- 229/308 on 2026-09-22 -- because an ASN-ready PO
 * that is in neither the SAP pending view nor TNA has nothing to enrich from. Verified against
 * the same join run as ACCOUNTADMIN: identical count, so this is data, not a grant gap.
 */
async function rebuildAsnEnrich(day: string): Promise<number> {
  await runSf(
    "DELETE FROM " + SF_DATABASE + ".BRONZE.SRM_ASN_PO_ENRICH WHERE SNAPSHOT_DATE = '" + day + "'",
  );
  await runSf(
    "insert into " + SF_DATABASE + ".BRONZE.SRM_ASN_PO_ENRICH " +
      " (SNAPSHOT_DATE, PO_NUMBER_N, MAJOR_CATEGORY, SAP_STATUS, DOC_DT, SAP_PACKING_LIST, LOADED_AT) " +
      "with ready as ( " +
      "  select distinct try_to_number(trim(PO_NUMBER)) as PON " +
      "  from " + SF_DATABASE + ".BRONZE.SRM_ASN_READY " +
      "  where SNAPSHOT_DATE = '" + day + "' and try_to_number(trim(PO_NUMBER)) is not null " +
      "), sap as ( " +
      "  select p.PO_NUMBER, max(p.MAJOR_CATEGORY) MC, max(p.PO_STATS) PS, max(p.DOC_DT) DD " +
      "  from " + SF_DATABASE + ".SILVER.VW_PO_PENDING_NEW p " +
      "  join ready r on r.PON = p.PO_NUMBER " +
      "  group by p.PO_NUMBER " +
      "), tna as ( " +
      "  select t.PO_NUMBER, max(t.SAP_PACKING_LIST) SPL, max(t.MAJOR_CATEGORY) MC, max(t.DOC_DT) DD " +
      "  from " + SF_DATABASE + ".BRONZE.SRM_TNA_REPORT t " +
      "  join ready r on r.PON = t.PO_NUMBER " +
      "  group by t.PO_NUMBER " +
      ") " +
      "select '" + day + "', r.PON, coalesce(s.MC, t.MC), s.PS, coalesce(s.DD, t.DD), t.SPL, " +
      "       current_timestamp()::timestamp_ntz " +
      "from ready r " +
      "left join sap s on s.PO_NUMBER = r.PON " +
      "left join tna t on t.PO_NUMBER = r.PON " +
      "where s.PO_NUMBER is not null or t.PO_NUMBER is not null",
  );
  return await sfScalar(
    "SELECT COUNT(*) FROM " + SF_DATABASE + ".BRONZE.SRM_ASN_PO_ENRICH WHERE SNAPSHOT_DATE = '" +
      day + "'",
  );
}

async function loadOne(
  supabase: ReturnType<typeof createClient>,
  report: string,
  day: string,
  dryRun: boolean,
  force: boolean,
) {
  const spec = SPEC[report];
  const live = SF_DATABASE + "." + SF_SCHEMA + "." + spec.table;
  const load = SF_DATABASE + "." + SF_STAGE_SCHEMA + "." + spec.table + "_LOAD";
  const startedAt = Date.now();

  /**
   * MAKES THE RETRY SLOTS FREE, which is the whole reason there are three of them. Without
   * this, 10:00 and 13:00 would re-fetch and republish an identical snapshot -- ~7 minutes of
   * routing paging and another COMPUTE_WH wake per slot, for nothing. Warehouse wake count is
   * the cost lever that actually still moves on this account, so the skip is worth more than it
   * looks. Same contract as SP_SRM_LOAD's force=false.
   */
  if (!force && !dryRun && !spec.replace) {
    const already = await sfScalar(
      "SELECT COUNT(*) FROM " + live + " WHERE SNAPSHOT_DATE = '" + day + "'",
    );
    if (already > 0) {
      console.log("[" + report + "] SKIPPED: " + already + " rows already loaded for " + day);
      return {
        report,
        skipped: true,
        published: false,
        existing_rows: already,
        reason: "already loaded for " + day,
      };
    }
  }

  const fetched = await fetchReport(supabase, report);
  const rows = fetched.rows;
  console.log(
    "[" + report + "] fetched " + rows.length + " (server total " + fetched.serverTotal + ") " +
      fetched.notes.join(" "),
  );

  // Never let an empty result overwrite a good snapshot. This is the failure that would look
  // most like success: the RPC answers 200 with [] and the report silently goes blank.
  // allowEmpty lanes (sampling) are the exception: their table legitimately starts empty.
  if (rows.length === 0 && !spec.allowEmpty) {
    throw new Error(report + ": RPC returned no rows; refusing to overwrite the snapshot");
  }

  await runSf("CREATE OR REPLACE TABLE " + load + " LIKE " + live);

  const targetCols = ["SNAPSHOT_DATE"]
    .concat(spec.cols.map((c) => c[0]))
    .concat(["LOADED_AT"])
    .join(", ");
  const selectList = ["'" + day + "'::date"]
    .concat(spec.cols.map(castExpr))
    .concat(["current_timestamp()::timestamp_ntz"])
    .join(", ");
  const insertSql =
    "INSERT INTO " + load + " (" + targetCols + ") SELECT " + selectList +
    " FROM TABLE(FLATTEN(input => PARSE_JSON(?)))";

  let sent = 0;
  for (let i = 0; i < rows.length; i += PAGE_ROWS) {
    const page = rows.slice(i, i + PAGE_ROWS);
    await runSf(insertSql, { "1": { type: "TEXT", value: JSON.stringify(page) } });
    sent += page.length;
  }
  console.log("[" + report + "] staged " + sent + " rows into " + load);

  /**
   * GATE ON THE LOAD TABLE, NOT ON sent. Copied from the TNA push, which learned this the
   * hard way on 2026-09-03: sent is this isolate's count of rows it POSTed, while the publish
   * copies whatever is actually IN the load table. When a concurrent invocation ran
   * CREATE OR REPLACE mid-flight those two diverged and a half-empty publish sailed through.
   */
  const loadCount = await sfScalar("SELECT COUNT(*) FROM " + load);
  if (loadCount !== sent) {
    throw new Error(
      report + ": publish REFUSED -- load table holds " + loadCount + " but this run sent " +
        sent + "; concurrent invocation suspected, live table left untouched",
    );
  }

  if (dryRun) {
    return {
      report,
      fetched: rows.length,
      server_total: fetched.serverTotal,
      staged: loadCount,
      published: false,
      reason: "dry run",
      notes: fetched.notes,
    };
  }

  // Snapshot-append publish: replace only today, keep all history.
  await runSf("DELETE FROM " + live + (spec.replace ? "" : " WHERE SNAPSHOT_DATE = '" + day + "'"));
  await runSf("INSERT INTO " + live + " SELECT * FROM " + load);

  const landed = await sfScalar(
    "SELECT COUNT(*) FROM " + live + " WHERE SNAPSHOT_DATE = '" + day + "'",
  );
  if (landed !== rows.length) {
    throw new Error(report + ": landed " + landed + " but fetched " + rows.length);
  }

  let enriched: number | null = null;
  if (report === "asn") enriched = await rebuildAsnEnrich(day);

  await runSf("DROP TABLE IF EXISTS " + load);

  return {
    report,
    fetched: rows.length,
    server_total: fetched.serverTotal,
    landed,
    enriched,
    published: true,
    duration_ms: Date.now() - startedAt,
    notes: fetched.notes,
  };
}

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });

  const url = new URL(req.url);
  const only = url.searchParams.get("report");
  const dryRun = url.searchParams.get("dry") === "1";
  const force = url.searchParams.get("force") === "1";
  const background = url.searchParams.get("background") !== "0";
  const reports = only ? only.split(",") : ["routing", "ppt", "fabric", "asn", "plant"];
  for (const r of [...reports]) for (const c of COMPANIONS[r] ?? []) if (!reports.includes(c)) reports.push(c);

  for (const r of reports) {
    if (!SPEC[r]) {
      return new Response(
        JSON.stringify({ success: false, error: "unknown report '" + r + "'" }),
        { status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" } },
      );
    }
  }

  const supabase = createClient(
    Deno.env.get("SUPABASE_URL")!,
    Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!,
  );
  const day = istDay();

  const work = async () => {
    const results: unknown[] = [];
    // Each report is independent: one failing lane must not stop the other three, which is the
    // whole point of running them as a batch. Failures are collected, not thrown.
    for (const r of reports) {
      try {
        const res = await loadOne(supabase, r, day, dryRun, force);
        console.log("[" + r + "] OK " + JSON.stringify(res));
        results.push(res);
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        console.error("[" + r + "] FAILED: " + msg);
        results.push({ report: r, published: false, error: msg });
      }
    }
    return results;
  };

  if (background && (globalThis as any).EdgeRuntime?.waitUntil) {
    (globalThis as any).EdgeRuntime.waitUntil(work());
    return new Response(
      JSON.stringify({ success: true, started: true, snapshot_date: day, reports }),
      { headers: { ...corsHeaders, "Content-Type": "application/json" } },
    );
  }

  const results = await work();
  const allOk = results.every((r) => {
    const rr = r as { published?: boolean; error?: string; skipped?: boolean };
    if (rr.error) return false;
    return dryRun || rr.published === true || rr.skipped === true;
  });
  return new Response(
    JSON.stringify({ success: allOk, snapshot_date: day, results }),
    { status: allOk ? 200 : 500, headers: { ...corsHeaders, "Content-Type": "application/json" } },
  );
});
