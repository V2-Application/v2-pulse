"""Time the 4 hourly SAP reads (read-only, PRD) for the DO pending top-up."""
import sys, time
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\bulk bin\automation")
from build_bulk_bin_report import sap_call

T = "20261126"
CD = "20261125"
probes = [
    ("scans 1h", {"table": "ZWM_HU_BIN", "fields": ["VBELN", "SAP_HU", "EXIDV", "POSNR", "MATNR", "LGPLA", "MENGE", "ERDAT", "UZEIT", "WERKS"],
                  "where": f"ERDAT = '{T}' AND UZEIT >= '120000' AND UZEIT < '130000'"}),
    ("new V04 TO lines", {"table": "LTAP", "fields": ["TANUM", "TAPOS", "WERKS", "VLTYP", "VLPLA", "NLTYP", "MATNR", "VSOLM", "VBELN"],
                          "where": f"LGNUM = 'V2R' AND QDATU > '{CD}' AND NLTYP = 'V04'"}),
    ("V11 moves", {"table": "LTAP", "fields": ["VLPLA", "MATNR", "VSOLM", "QDATU", "WERKS"],
                   "where": f"LGNUM = 'V2R' AND QDATU > '{CD}' AND VLTYP = 'V04' AND NLTYP = 'V11'"}),
    ("DO headers", {"table": "LIKP", "fields": ["VBELN", "VSTEL", "KUNNR", "ERDAT", "WBSTK", "WADAT_IST"],
                    "where": f"VSTEL IN ('DH24','DW01') AND ( ERDAT > '{CD}' OR WADAT_IST > '{CD}' )"}),
]
for name, a in probes:
    t = time.time()
    r = sap_call("sap_read_table", {"env": "prod", "limit": 500000, **a})
    rows = r.get("rows", [])
    print(f"{name:18s} {time.time() - t:6.1f}s  rows={len(rows)} row_count={r.get('row_count')} err={r.get('error') or r.get('message', '')}"[:300])
    if rows:
        print("   ", rows[0])
