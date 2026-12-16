/**
 * DEPLOYED 16-Dec-2026 as push-srm-reports-to-snowflake version 39 (live v38 + this entry + a header note).
 * The SRM repo copy of index.ts must get the same entry, or its next prod.yml deploy removes the lane.
 * PP SAMPLE -> Snowflake, step 3 of 3 (SRM team: supabase/functions/push-srm-reports-to-snowflake/index.ts)
 *
 * Add this entry to the SPEC object, next to ppt_all. Nothing else in the function changes:
 * it is an ordinary RPC lane (p_limit / p_offset + total_count, short-read check, staged load,
 * count gate, snapshot-append publish into BRONZE.SRM_PP_ARTICLE_STATUS).
 *
 * Column order must stay identical to 02_snowflake_srm_pp_article_status.sql.
 *
 * Schedule: NOT added to the default report list, so the existing 08:15 call is unchanged.
 * Add its own cron, e.g. 08:30 / 13:00 / 18:00 IST:
 *   POST .../functions/v1/push-srm-reports-to-snowflake?report=pp&force=1
 * (force=1 so each slot refreshes today's snapshot, as ppt_all does - PP status moves during the day).
 *
 * Deploy through the SRM repo's prod.yml pipeline as usual.
 */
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
