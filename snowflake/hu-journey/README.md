# HU JOURNEY (15-Dec-2026)

Report + dashboard in Reports > SCM > HUB OPS > REPORT > DETAILED REPORT, format
"01-RDC TO HUB TO STR HU WISE SUMMARY REPORT_2026.01.16".

`V_SCM_HU_JOURNEY.sql`: one row per HU sent RDC -> hub (GOLD.RDC_INV_HUB_GRC_HU,
last 30 days of RDC gate exit), followed to hub GRC (HUB_GRC_HU_ART / HUB_PRD_LIVE),
hub -> store dispatch (HUB_DISPATCH_HU) and store GRC (HUB_DISPATCH_STORE_GRC).
HU created date from VEKP, e-way bill from RDC_GATE_EXIT_DETAIL, budget TAT from
BRONZE.SCM_RDC_HUB_TAT (days x 24).

- CURR PROCESS: STORE GRC DONE (SHEET = DONE) > STORE GRC PARTIAL > INT- HUB TO STR >
  HUB PRD > SHORT AT HUB > GE DONE, GRC PEND > INT-RDC TO HUB.
- F_HUB_GRC / F_HUB_DISP / F_ST_GRC and DIFF_* feed the format's summary columns
  (hidden in the report).
- Store GRC qty = HU pack qty when all items are received (source GR_QTY is per
  delivery line and double counts).
- Not in Snowflake (left out): batch no, driver no, vehicle arrival / unloading /
  manpower, store gate entry, hub -> store e-way bill. HU value is blank until hub GRC.

V2Pulse: master `scm-hu-journey`, catalog `scm-hu-journey-rpt`, dataset
`scm_hu_journey`, dashboard 5b2d2fff (`scm-hu-journey-dash`; pages Summary, Hub wise,
Hub - store wise, Vehicle wise, Pending HUs). Already applied on live.
