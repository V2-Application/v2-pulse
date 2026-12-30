// CREDITORS REPORT on V2Pulse (finance 04-CREDITORS-REPORT-WISE), 2026-10-21.
// Paste into DevTools > Console on your own signed-in V2Pulse tab. Safe to re-run: the dataset is PUT in place,
// the report is updated by name, the folder link is added once. Keeps the old report in localStorage first.
// Source: PULSE.V_FIN_CREDITORS <- GOLD.CREDITORS_OPEN_ITEM <- SAP ZRFI_CREDITOR02 (VM job 05:50 IST since 05-Dec).
(async () => {
  const OWNERS = ["NIKHIL", "AAKASH  BHUTANI", "AAKASH BHUTANI"];   // stop unless this is the developer's own login
  const FOLDER = "3-COMMERCIAL";
  const csrf = decodeURIComponent((document.cookie.match(/pulse_csrf=([^;]+)/) || [])[1] || "");
  const H = { "Content-Type": "application/json", "X-CSRF-Token": csrf };
  const api = (u, o = {}) => fetch(u, { credentials: "include", ...o });
  const meRes = await api("/api/v1/me").then((r) => r.json());
  const me = meRes.user || meRes;                 // the reply carries the user under "user"
  if (!OWNERS.includes((me.display_name || "").toUpperCase())) return console.log("stop: signed in as", me.display_name);

  const D = (key, label, col, group, type = "text", extra = {}) => ({ key, label, col, type, group, ...extra });
  const S = (key, label, col, extra = {}) => ({ key, label, col, agg: "sum", format: "inr", time_agg: "last", ...extra });
  const dataset = {
    name: "CREDITORS REPORT",
    description: "Vendor open items as of each day from SAP ZRFI_CREDITOR02 (same as finance's 04-CREDITORS-REPORT-WISE file).",
    source_object: "V2RETAIL.PULSE.V_FIN_CREDITORS",
    dimensions: [
      D("date", "As of date", "SNAP_DATE", "Time", "date"),
      D("month", "Month", "SNAP_DATE", "Time", "date", { grain: "month" }),
      D("last_refreshed", "Last refreshed", "LAST_REFRESHED", "Time"),
      D("vendor", "Vendor code", "VENDOR", "Vendor"),
      D("vendor_name", "Vendor", "VENDOR_NAME", "Vendor"),
      D("city", "City", "CITY", "Vendor"),
      D("division", "Division", "DIVISION", "Merchandise"),
      D("sub_division", "Sub-division", "SUB_DIVISION", "Merchandise"),
      D("bus_area", "Business area", "BUS_AREA", "Merchandise"),
      D("bus_area_desc", "Business area name", "BUS_AREA_DESC", "Merchandise"),
      D("nature", "Nature", "NATURE", "Parameter"),
      D("doc_type", "Doc type", "DOC_TYPE", "Parameter"),
      D("doc_no", "Document number", "DOC_NO", "Document"),
      D("fisc_year", "Fiscal year", "FISC_YEAR", "Document"),
      D("doc_date", "Document date", "DOC_DATE", "Document", "date"),
      D("posting_date", "Posting date", "POSTING_DATE", "Document", "date"),
      D("due_date", "Due date", "DUE_DATE", "Document", "date"),
      D("cr_days", "CR days", "CR_DAYS", "Document", "number"),
      D("pay_term", "Payment term", "PAY_TERM", "Parameter"),
      D("od_days", "Overdue days", "OD_DAYS", "Document", "number"),
      D("age_group", "Age group", "AGE_GROUP", "Parameter"),
      D("due_status", "Due status", "DUE_STATUS", "Parameter"),
      D("od_age_group", "Overdue age", "OD_AGE_GROUP", "Parameter"),
      // 2026-12-15 (5) due date / overdue = the finance file DUE DATE (date, or DRS / HOLD / SOR / TBC); SAP values kept
      D("fin_due_status", "Due status (finance)", "FIN_DUE_STATUS", "Parameter"),
      D("due_date_source", "Due date from", "DUE_DATE_SOURCE", "Parameter"),
      D("sap_due_date", "SAP due date", "SAP_DUE_DATE", "Document", "date"),
      D("sap_od_days", "SAP overdue days", "SAP_OD_DAYS", "Document", "number"),
      D("balance_side", "Payable / advance", "BALANCE_SIDE", "Parameter"),
      D("vendor_inv_no", "Vendor invoice no", "VENDOR_INV_NO", "Document"),
      D("vendor_inv_date", "Vendor invoice date", "VENDOR_INV_DATE", "Document", "date"),
      D("bill_detail", "Bill detail", "BILL_DETAIL", "Document"),
      D("line_text", "Text", "LINE_TEXT", "Document"),
      D("gate_entry", "Gate entry", "GATE_ENTRY", "Document"),
      D("miro_no", "MIRO number", "MIRO_NO", "Document"),
      D("mat_doc", "Material document", "MAT_DOC", "Document"),
      D("po_no", "PO number", "PO_NO", "Document"),   // SAP PO, else the PO in an advance text (view, 29-Dec)
      D("gl_account", "GL account", "GL_ACCOUNT", "Document"),
      // 2026-12-29 (0073): a KA tagged to exactly one RE carries that RE PO / MIRO / GRN / gate entry / invoice
      D("source_re", "Source RE (KA tagged to one RE)", "SOURCE_RE", "Document"),
      D("source_re_count", "REs the KA is tagged to", "SOURCE_RE_COUNT", "Document", "number"),
      D("detail_from", "Details from", "DETAIL_FROM", "Document"),
      // 2026-12-29 (0073): 60-day sale-through of the bill GRN, line 40% (GOLD.CREDITORS_BILL_ST)
      D("st_band", "Sale-through band (60 days, 40%)", "ST_BAND", "Sale-through"),
      D("st_term", "Credit term vs 60 days", "ST_TERM", "Sale-through"),
      D("st_pct_60", "Sale-through % of the bill (60 days)", "ST_PCT_60", "Sale-through", "number"),
      D("st_days", "Days counted (max 60)", "ST_DAYS", "Sale-through", "number"),
      D("st_grn_date", "GRN date", "ST_GRN_DATE", "Sale-through", "date"),
      // 2026-12-29 (0074): on track at due date - sale-through on the due date vs the FinanceHUB target for that age
      D("st_due_band", "On track at due date", "ST_DUE_BAND", "Sale-through"),
      D("st_due_pct", "Sale-through % at due date (so far if not due)", "ST_DUE_PCT", "Sale-through", "number"),
      D("st_due_target", "Target % at that age (FinanceHUB line)", "ST_DUE_TARGET", "Sale-through", "number"),
      D("st_due_age", "Bill age at due date (today if not due)", "ST_DUE_AGE", "Sale-through", "number"),
      // 2026-11-28 (user: "advances ageing, tagging and pure tagging, GST nos from the GRC bill check and the SAP")
      D("tag_status", "Tagging", "TAG_STATUS", "Tagging"),
      D("gst_status", "GST check", "GST_STATUS", "GST"),
      D("sap_gstin", "GSTIN in SAP", "SAP_GSTIN", "GST"),
      D("bill_gstin", "GSTIN on GRC bill", "BILL_GSTIN", "GST"),
      D("gst_last_checked", "Bill last checked", "GST_LAST_CHECKED", "GST", "date"),
      // 2026-12-04 blank NATURE filled from the vendor code (2 TRADING, 3 CAPITAL, else EXPENSES); where it came from
      D("nature_source", "Nature from", "NATURE_SOURCE", "Parameter"),
      // 2026-12-05 (user: advances with special GL 'A' -> their PO -> GL type / name in the cashflow; "use snowflake")
      D("cashflow_group", "Cashflow group", "CASHFLOW_GROUP", "Cashflow"),
      D("cashflow_head", "Cashflow head", "CASHFLOW_HEAD", "Cashflow"),
      D("cashflow_head_from", "Head taken from", "CASHFLOW_HEAD_FROM", "Cashflow"),
      D("spl_gl", "Special GL", "SPL_GL", "Cashflow"),
      D("adv_type", "Advance type", "ADV_TYPE", "Cashflow"),
      D("adv_gl", "Advance GL", "ADV_GL", "Cashflow"),
      D("adv_gl_name", "Advance GL name", "ADV_GL_NAME", "Cashflow"),
      D("adv_po", "Advance PO (from text)", "ADV_PO", "Cashflow"),
      D("adv_po_type", "PO type", "ADV_PO_TYPE", "Cashflow"),
      D("adv_po_acct", "PO account assignment", "ADV_PO_ACCT", "Cashflow"),
      D("adv_po_matgrp", "PO material group", "ADV_PO_MATGRP", "Cashflow"),
      D("adv_po_gl", "PO GL", "ADV_PO_GL", "Cashflow"),
      D("adv_po_gl_name", "PO GL name", "ADV_PO_GL_NAME", "Cashflow"),
    ],
    measures: [
      S("payable", "Payable", "PAYABLE"),
      S("advance", "Advances", "ADVANCE"),
      S("net_creditors", "Net creditors", "NET_CREDITORS"),
      S("base_amt", "Base amt", "BASE_AMT"),
      S("tax_amt", "Tax amt", "TAX_AMT"),
      S("tds", "TDS", "TDS"),
      S("adv_without_pi", "Adv. w/o PI", "ADV_WITHOUT_PI"),
      S("age_0_30", "0-30", "AGE_0_30"),
      S("age_31_60", "31-60", "AGE_31_60"),
      S("age_61_120", "61-120", "AGE_61_120"),
      S("age_121_180", "121-180", "AGE_121_180"),
      S("age_181_365", "181-365", "AGE_181_365"),
      S("age_366_730", "366-730", "AGE_366_730"),
      S("age_over_730", "> 730", "AGE_OVER_730"),
      // 2026-12-15 overdue ageing: payable by days past the due date (OD_DAYS = finance file DUE DATE where it differs)
      S("od_not_due", "Not due", "OD_NOT_DUE"), S("od_total", "Overdue", "OD_TOTAL"),
      S("od_1_30", "OD 1-30", "OD_1_30"), S("od_31_60", "OD 31-60", "OD_31_60"), S("od_61_90", "OD 61-90", "OD_61_90"),
      S("od_91_180", "OD 91-180", "OD_91_180"), S("od_181_365", "OD 181-365", "OD_181_365"),
      S("od_over_365", "OD > 365", "OD_OVER_365"),
      S("od_on_hold", "DRS / HOLD / SOR / TBC", "OD_ON_HOLD"),
      { key: "docs", label: "Open documents", col: "DOC_NO", agg: "count", format: "num", time_agg: "last" },
      { key: "vendors", label: "Vendors", col: "VENDOR", agg: "count_distinct", format: "num", time_agg: "last" },
      // advance ageing (the advance part of each age bucket, days since posting)
      S("adv_age_0_30", "Adv 0-30", "ADV_AGE_0_30"), S("adv_age_31_60", "Adv 31-60", "ADV_AGE_31_60"),
      S("adv_age_61_120", "Adv 61-120", "ADV_AGE_61_120"), S("adv_age_121_180", "Adv 121-180", "ADV_AGE_121_180"),
      S("adv_age_181_365", "Adv 181-365", "ADV_AGE_181_365"), S("adv_age_366_730", "Adv 366-730", "ADV_AGE_366_730"),
      S("adv_age_over_730", "Adv > 730", "ADV_AGE_OVER_730"),
      // tagging: advances that can be set off against the same vendor's payable
      S("tagged_adv", "Tagged advance", "TAGGED_ADV"), S("untagged_adv", "Untagged advance", "UNTAGGED_ADV"),
      S("pure_tag_adv", "Pure tagging value", "PURE_TAG_ADV"), S("tag_adv", "Tagging value", "TAG_ADV"),
      { key: "pure_tag_vendors", label: "Pure tagging vendors", col: "PURE_TAG_VENDOR", agg: "count_distinct", format: "num", time_agg: "last" },
      { key: "tag_vendors", label: "Tagging vendors", col: "TAG_VENDOR", agg: "count_distinct", format: "num", time_agg: "last" },
      { key: "pure_tag_docs", label: "Pure tagging documents", col: "PURE_TAG_DOC", agg: "count", format: "num", time_agg: "last" },
      { key: "tag_docs", label: "Tagging documents", col: "TAG_DOC", agg: "count", format: "num", time_agg: "last" },
      // GST: bills checked in FinanceHUB's GRC bill check (per vendor, so max not sum)
      { key: "bills_checked", label: "Bills checked", col: "BILLS_CHECKED", agg: "max", format: "num", time_agg: "last" },
      { key: "bills_gst_same", label: "Bills GST = SAP", col: "BILLS_GST_SAME", agg: "max", format: "num", time_agg: "last" },
      { key: "bills_gst_diff", label: "Bills GST different", col: "BILLS_GST_DIFFERENT", agg: "max", format: "num", time_agg: "last" },
      { key: "bills_gst_missing", label: "Bills without GSTIN", col: "BILLS_GST_MISSING", agg: "max", format: "num", time_agg: "last" },
      { key: "bills_gst_manual", label: "Bills to check by hand", col: "BILLS_GST_CHECK_MANUALLY", agg: "max", format: "num", time_agg: "last" },
      // sale-through (0073): units counted once per GRN per date; ST % = sold / received
      { key: "st_units", label: "Units received", col: "ST_UNITS", agg: "sum", format: "num", time_agg: "last" },
      { key: "st_sold_60", label: "Units sold in 60 days", col: "ST_SOLD_60", agg: "sum", format: "num", time_agg: "last" },
      { key: "st_pct", label: "Sale-through % (60 days)", agg: "ratio", num: "st_sold_60", den: "st_units", format: "pct" },
    ],
    snapshot_dim: "date",
    scope_column: null,
    refresh_note: "Daily 05:50 IST: SAP ZRFI_CREDITOR02 (RFC ZRFC_CREDITORS_LOVABL) as of yesterday. 35 days + month-ends kept.",
    status: "live",
    audience_roles: ["EXEC", "MIS_CENTRAL", "PLATFORM", "HO_STAFF", "FINANCE"],
    cache_seconds: 900,
  };
  let r = await api("/api/v1/admin/bi/datasets/fin_creditors", { method: "PUT", headers: H, body: JSON.stringify(dataset) });
  console.log("dataset", r.status, r.ok ? "" : (await r.text()).slice(0, 300));
  if (!r.ok) return;

  const slicers = [
    { dim: "date", mode: "range", single: true, preset: "yesterday" },
    { dim: "division" }, { dim: "sub_division" }, { dim: "bus_area_desc" }, { dim: "vendor" }, { dim: "vendor_name" },
    { dim: "nature" }, { dim: "doc_type" }, { dim: "age_group" }, { dim: "due_status" }, { dim: "balance_side" },
  ];
  const K = (id, m, x, title) => ({ id, type: "kpi", title, dims: [], measures: [m], x, y: 0, w: 2, h: 2 });
  const T = (id, title, dims, measures, absSort, extra = {}) =>
    ({ id, type: "table", title, dims, measures, x: 0, y: 2, w: 12, h: 14, limit: 5000, totalsTop: true, absSort,
       ...(extra.tree || extra.pivot ? {} : { fullTotals: true }), ...extra });   // 0072: Total over all rows (tree tables have their own)
  const kpis = (p) => [K(p + "k1", "payable", 0, "Payable"), K(p + "k2", "advance", 2, "Advances"),
    K(p + "k3", "net_creditors", 4, "Net creditors"), K(p + "k4", "vendors", 6, "Vendors"), K(p + "k5", "docs", 8, "Open documents"),
    K(p + "k6", "age_over_730", 10, "Older than 730 days")];
  const tagSlicers = [{ dim: "date", mode: "range", single: true, preset: "yesterday" }, { dim: "division" }, { dim: "nature" },
    { dim: "tag_status" }, { dim: "vendor_name" }];
  const gstSlicers = [{ dim: "date", mode: "range", single: true, preset: "yesterday" }, { dim: "division" }, { dim: "nature" },
    { dim: "gst_status" }, { dim: "vendor_name" }];
  const cfSlicers = [{ dim: "date", mode: "range", single: true, preset: "yesterday" }, { dim: "division" },
    { dim: "cashflow_group" }, { dim: "cashflow_head" }, { dim: "spl_gl" }, { dim: "balance_side" }, { dim: "vendor_name" }];
  const odSlicers = [{ dim: "date", mode: "range", single: true, preset: "yesterday" }, { dim: "division" }, { dim: "sub_division" },
    { dim: "nature" }, { dim: "od_age_group" }, { dim: "bus_area_desc" }, { dim: "vendor_name" }];
  const odMeasures = ["payable", "od_not_due", "od_total", "od_1_30", "od_31_60", "od_61_90", "od_91_180", "od_181_365", "od_over_365",
    "od_on_hold"];
  const NEW_PAGES = [
    // 2026-11-28 (user: "an option to break it division wise"): division tree on top (division > sub-division > nature
    // > vendor, levels can be changed), the vendor list below
    { name: "ADVANCE AGEING", slicers, visuals: [...kpis("f"),
      T("aa0", "Advances by age, division wise (open a division for its sub-divisions and vendors)", ["division", "sub_division"],
        ["advance", "adv_age_0_30", "adv_age_31_60", "adv_age_61_120", "adv_age_121_180", "adv_age_181_365", "adv_age_366_730",
         "adv_age_over_730", "payable", "net_creditors"], "advance", { h: 8, limit: 500, tree: { rows: ["division", "sub_division", "nature", "vendor_name"] } }),
      T("aa1", "Advances by age (days since posting): which advances are old", ["vendor", "vendor_name", "tag_status"],
        ["advance", "adv_age_0_30", "adv_age_31_60", "adv_age_61_120", "adv_age_121_180", "adv_age_181_365", "adv_age_366_730",
         "adv_age_over_730", "payable", "net_creditors"], "advance", { y: 10 })] },
    // 2026-11-28 (user): no tagged / untagged advance columns; the last three cards show pure tagging vs tagging
    { name: "TAGGING", slicers: tagSlicers, visuals: [K("tk1", "payable", 0, "Payable"), K("tk2", "advance", 2, "Advances"),
      K("tk3", "net_creditors", 4, "Net creditors"),
      { ...K("tk4", "pure_tag_vendors", 6, "Pure tagging vendors / tagging vendors"), measures: ["pure_tag_vendors", "tag_vendors"] },
      { ...K("tk5", "pure_tag_docs", 8, "Pure tagging documents / tagging documents"), measures: ["pure_tag_docs", "tag_docs"] },
      { ...K("tk6", "pure_tag_adv", 10, "Pure tagging value / tagging value"), measures: ["pure_tag_adv", "tag_adv"] },
      T("tg1", "Tagging by vendor: PURE TAGGING = advances equal the vendor's total payable; TAGGED = advance and payable both open, not equal; ADVANCE ONLY = nothing payable",
        ["tag_status", "vendor", "vendor_name"], ["advance", "payable", "pure_tag_adv", "tag_adv", "net_creditors"],
        "advance")] },
    // 2026-12-05 CASHFLOW: 'A' advances (special GL A) grouped by their advance GL (Trade / Capex / Service ... creditor)
    // and headed by the GL their PO books to, else the PO's material group, else the advance GL name; other lines by nature
    { name: "CASHFLOW", slicers: cfSlicers, visuals: [...kpis("h"),
      T("cf0", "Cashflow: group > head > vendor (open a row). 'A' advances by advance GL and PO; other lines by nature",
        ["cashflow_group", "cashflow_head"], ["payable", "advance", "net_creditors", "docs", "vendors"], "net_creditors",
        { h: 9, limit: 500, tree: { rows: ["cashflow_group", "cashflow_head", "vendor_name", "doc_type"] } }),
      T("cf1", "Advances with special GL 'A': PO read from the text (e.g. PO52*13421 = 5200013421), its GL and material group",
        ["spl_gl", "cashflow_group", "cashflow_head", "cashflow_head_from", "vendor", "vendor_name", "doc_no", "posting_date",
         "line_text", "adv_gl_name", "adv_po", "adv_po_type", "adv_po_acct", "adv_po_matgrp", "adv_po_gl", "adv_po_gl_name"],
        ["advance"], "advance", { y: 11 })] },
    { name: "GST SAP vs BILL", slicers: gstSlicers, visuals: [...kpis("g"),
      T("gs1", "GSTIN in SAP (vendor master) vs GSTIN on the vendor's bills in the GRC bill check",
        ["gst_status", "vendor", "vendor_name", "sap_gstin", "bill_gstin", "gst_last_checked"],
        ["payable", "advance", "bills_checked", "bills_gst_same", "bills_gst_diff", "bills_gst_missing", "bills_gst_manual"],
        "payable")] },
  ];
  const definition = {
    colors: { st_pct: { good: "up", at: [0.4] } },   // 0073: ST % red below 40%, green from 40%
    pages: [
      { name: "01-SUMMARY ON VENDORS", slicers, visuals: [...kpis("a"),
        T("v1", "Summary on vendors (same as finance's sheet): Payable, Advances, Net creditors", ["vendor", "vendor_name"],
          ["payable", "advance", "net_creditors", "docs"], "net_creditors")] },
      { name: "02-DETAIL", slicers, visuals: [...kpis("b"),
        T("d1", "Open documents (CR_REPORT_O): pick a vendor or division for the full list (1,000 rows max)",
          ["bus_area", "bus_area_desc", "nature", "division", "sub_division", "vendor", "vendor_name", "doc_type", "doc_date",
           "posting_date", "gate_entry", "cr_days", "due_date", "od_days", "age_group", "vendor_inv_no", "bill_detail",
           "line_text", "doc_no", "source_re", "miro_no", "po_no", "mat_doc", "gl_account", "st_band"],
          ["base_amt", "tax_amt", "tds", "payable", "advance", "net_creditors", "st_pct"], "net_creditors", { limit: 1000, fullTotals: true })] },
      // 2026-12-29 (0073): sale-through of open trading bills, 60 days after the GRN, line 40%
      { name: "SALE THROUGH", slicers: [slicers[0], { dim: "division" }, { dim: "sub_division" }, { dim: "st_band" }, { dim: "st_term" },
          { dim: "st_due_band" }, { dim: "vendor_name" }, { dim: "doc_type" }],
        filters: [{ dim: "st_term", op: "in", values: ["CR TERM UNDER 60 DAYS", "CR TERM 60+ DAYS"] }],   // trading, not discounting partners
        visuals: [K("sk1", "payable", 0, "Payable (trading)"), K("sk2", "st_pct", 2, "Sale-through % (60 days)"),
          K("sk3", "st_units", 4, "Units received"), K("sk4", "st_sold_60", 6, "Units sold in 60 days"),
          K("sk5", "vendors", 8, "Vendors"), K("sk6", "docs", 10, "Open documents"),
          T("st0", "Open trading bills by sale-through band: units sold within 60 days of the GRN, line 40% (discounting partners not rated)",
            ["st_band", "st_term"], ["payable", "docs", "vendors", "st_units", "st_sold_60", "st_pct"], "payable", { h: 7, limit: 50 }),
          T("st3", "On track at due date: sale-through on the due date against the FinanceHUB target (none under day 30, 15% at day 30, 30% at day 45, 40% from day 60); not due yet = so far",
            ["st_term", "st_due_band"], ["payable", "docs", "vendors"], "payable", { y: 9, h: 7, limit: 50 }),
          T("st1", "Vendors: sale-through of their open bills (60 days, 40% line)", ["vendor", "vendor_name", "division"],
            ["payable", "docs", "st_units", "st_sold_60", "st_pct"], "payable", { y: 16, h: 12, limit: 1000 }),
          T("st2", "Bills (1,000 rows max): pick a vendor or a band. A KA tagged to one RE shows that RE, its PO and GRN",
            ["vendor", "vendor_name", "doc_type", "doc_no", "source_re", "po_no", "mat_doc", "st_grn_date", "st_days", "cr_days",
             "due_date", "st_term", "st_band", "st_pct_60", "st_due_age", "st_due_pct", "st_due_target", "st_due_band"],
            ["payable", "st_units", "st_sold_60", "st_pct"], "payable", { y: 28, h: 14, limit: 1000 })] },
      { name: "AGEING", slicers, visuals: [...kpis("c"),
        T("g1", "Ageing by vendor (days since posting)", ["vendor", "vendor_name"],
          ["net_creditors", "age_0_30", "age_31_60", "age_61_120", "age_121_180", "age_181_365", "age_366_730", "age_over_730"],
          "net_creditors")] },
      // 2026-12-15 (user: "a tab in which the overageing will be shown"): payable by days past the due date
      // 2026-12-15 (5) user: "use DUE DATE ... match the overdue, advance and other amounts to the excel": due date = finance
      // file DUE DATE; DRS / HOLD / SOR / TBC lines in their own column and group; advances shown by due status
      { name: "OVERDUE AGEING", slicers: odSlicers, visuals: [K("ok1", "payable", 0, "Payable"),
        K("ok2", "od_not_due", 2, "Not due"), K("ok3", "od_total", 4, "Overdue"), K("ok4", "od_on_hold", 6, "DRS / HOLD / SOR / TBC"),
        K("ok5", "advance", 8, "Advances"), K("ok6", "net_creditors", 10, "Net creditors"),
        T("od0", "Overdue ageing, division wise (open a division for its sub-divisions, nature and vendors)", ["division", "sub_division"],
          odMeasures, "od_total", { h: 8, limit: 500, tree: { rows: ["division", "sub_division", "nature", "vendor_name"] } }),
        T("od2", "By due status (finance DUE DATE): payable, advances and net in each overdue group",
          ["od_age_group"], ["payable", "advance", "net_creditors", "docs"], "net_creditors", { y: 10, h: 6, limit: 50 }),
        T("od1", "Overdue ageing by vendor (days past the finance due date; payable)",
          ["vendor", "vendor_name", "division", "nature"], odMeasures, "od_total", { y: 16 })] },
      { name: "DIVISION-WISE", slicers, visuals: [...kpis("e"),
        T("s1", "By division / sub-division / nature", ["division", "sub_division", "nature"],
          ["payable", "advance", "net_creditors", "vendors", "docs"], "net_creditors")] },
      { name: "Rows by", slicers, visuals: [
        { id: "tree1", type: "table", title: "Rows by", dims: ["division", "sub_division", "vendor_name"],
          measures: ["payable", "advance", "net_creditors", "docs"], x: 0, y: 0, w: 12, h: 16,
          tree: { rows: ["division", "sub_division", "nature", "bus_area_desc", "vendor_name", "age_group", "doc_type"] } }] },
      // 2026-11-28: advance ageing, tagging / pure tagging, GST SAP vs GRC bill
      ...NEW_PAGES,
    ],
  };
  const body = { visibility: "library", name: "CREDITORS REPORT", category: "Finance", dataset: "fin_creditors",
    description: "Vendor open items from SAP ZRFI_CREDITOR02, as of each day (same as finance's 04-CREDITORS-REPORT-WISE). Daily 05:50 IST.",
    status: "published", audience_roles: dataset.audience_roles, definition };
  const list = await api("/api/v1/bi/reports?limit=500").then((x) => x.json());
  const items = Array.isArray(list) ? list : list.data || list.items || [];
  const old = (Array.isArray(items) ? items : items.items || []).find((x) => x.name === body.name);
  if (old) {
    try { localStorage.setItem("v2pulse_backup_" + old.id, JSON.stringify(old)); } catch (e) {}
    r = await api("/api/v1/bi/reports/" + old.id, { method: "PUT", headers: H, body: JSON.stringify(body) });
  } else {
    r = await api("/api/v1/bi/reports", { method: "POST", headers: H, body: JSON.stringify(body) });
  }
  const rep = await r.json().catch(() => ({}));
  const id = old ? old.id : (rep.data || rep).id;
  console.log("report", r.status, id);
  if (!r.ok || !id) return;

  const tree = await api("/api/v1/reports/tree?tree=dept:FINANCE").then((x) => x.json());
  const t = JSON.stringify(tree);
  const url = location.origin + "/reports/dynamic/" + id;
  if (t.includes("/reports/dynamic/" + id)) return console.log("folder link: already there");
  let folder = null;
  (function walk(n) { if (!n || folder) return; if (Array.isArray(n)) return n.forEach(walk);
    if (typeof n === "object") { if (n.name === FOLDER && n.id) folder = n.id; Object.values(n).forEach(walk); } })(tree);
  if (!folder) return console.log("stop: folder not found", FOLDER);
  r = await api("/api/v1/reports/folders/" + folder + "/items", { method: "POST", headers: H,
    body: JSON.stringify({ kind: "link", url, title: "CREDITORS REPORT" }) });
  console.log("folder link", r.status);
})();
