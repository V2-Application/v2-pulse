"""Test pull (26-11-2026): time a 1-hour incremental read of LTAK/LTAP, ZWM_HU_BIN, LIKP/LIPS for DH24/DW01 from live SAP PRD.
Read-only (RFC_READ_TABLE via sap_read_table). Usage: python test_pull.py HHMMSS_from HHMMSS_to [YYYYMMDD]"""
import sys, time, datetime as dt
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

t_from, t_to = sys.argv[1], sys.argv[2]
day = sys.argv[3] if len(sys.argv) > 3 else dt.date.today().strftime("%Y%m%d")
res = []

def timed(name, fn):
    t0 = time.time(); rows = fn(); s = time.time() - t0
    res.append((name, len(rows), s)); print(f"{name:32s} rows {len(rows):>7,}  {s:6.1f}s", flush=True); return rows

ONLY_DLV = len(sys.argv) > 4
if not ONLY_DLV:
  tak = timed("LTAK (TO headers, by date/time)", lambda: h.pull("LTAK", ["TANUM", "BWLVS", "VBELN", "BDATU", "BZEIT"],
        f"LGNUM = 'V2R' AND BDATU = '{day}' AND BZEIT >= '{t_from}' AND BZEIT < '{t_to}'"))
  tanums = sorted({r["TANUM"] for r in tak})
  tap = timed("LTAP (by TO number, key)", lambda: h.pull_list("LTAP", ["TANUM", "TAPOS", "WERKS", "MATNR", "VSOLM", "NISTM", "VBELN", "POSNR", "QDATU", "QZEIT", "PQUIT"],
        "TANUM", tanums, prefix_toks=("LGNUM = 'V2R' AND",), per=150))
  tapq = timed("LTAP (by confirm date/time)", lambda: h.pull("LTAP", ["TANUM", "TAPOS", "WERKS", "VSOLM", "NISTM"],
        f"LGNUM = 'V2R' AND QDATU = '{day}' AND QZEIT >= '{t_from}' AND QZEIT < '{t_to}'"))
  hb = timed("ZWM_HU_BIN (HHT scans)", lambda: h.pull("ZWM_HU_BIN", ["VBELN", "EXIDV", "POSNR", "HHT_USER", "WERKS", "MATNR", "LGPLA", "MENGE", "ERDAT", "UZEIT"],
        f"ERDAT = '{day}' AND UZEIT >= '{t_from}' AND UZEIT < '{t_to}'"))
lk = timed("LIKP (DO headers)", lambda: h.pull("LIKP", ["VBELN", "VSTEL", "KUNNR", "ERDAT", "ERZET", "LFART"],
      h.padded_where([f"ERDAT = '{day}' AND", f"ERZET >= '{t_from}' AND", f"ERZET < '{t_to}' AND", "( VSTEL = 'DH24'", "OR VSTEL = 'DW01' )"])))
dos = sorted({r["VBELN"] for r in lk})
lp = timed("LIPS (DO lines, by DO number)", lambda: h.pull_list("LIPS", ["VBELN", "POSNR", "MATNR", "WERKS", "LGORT", "LFIMG"], "VBELN", dos, per=150))
print(f"TOTAL rows {sum(r[1] for r in res):,}  time {sum(r[2] for r in res):.1f}s  "
      f"(scan plants: {sorted({r['WERKS'] for r in hb})[:10]})")
