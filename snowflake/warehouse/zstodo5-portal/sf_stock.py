"""Snowflake closing stock for the MSA picklist (user 30-11-2026: "use the stock of snowflake and master from live sap").

Stock + sales come from Snowflake BRONZE (SAP mirror, loaded overnight = previous day closing):
  LQUA  warehouse SDC, store, SLoc 0002   (MSA + V01 quants)          -> replaces live LQUA reads
  MARD  store, SLoc 0001, LABST <> 0      (display stock)              -> replaces live MARD read
  VBRP  store, FKART_ANA FP / ZFP, 7 days (sales up to yesterday)      -> replaces live VBRP read
Masters (ZWM_* store tables, ZMC_MASTER, ZPP_STPO_MAST, MARM, MAKT, T023T) and today's open picks (ZST_PICK)
stay LIVE SAP.
"""
from __future__ import annotations

import datetime as dt
from collections import Counter

import data

LGNUM = "SDC"
SRC = "sf"
LABEL = "Snowflake closing stock"


def _pad(m):
    m = (m or "").strip()
    return m.zfill(18) if m.isdigit() else m


def _f(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def as_of() -> str:
    """Last load time of BRONZE.LQUA (IST)."""
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT CONVERT_TIMEZONE('Asia/Kolkata', LAST_ALTERED)::TIMESTAMP_NTZ FROM V2RETAIL.INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA = 'BRONZE' AND TABLE_NAME = 'LQUA'")
        r = cur.fetchone()
        return r[0].strftime("%d-%m-%Y %H:%M") if r and r[0] else ""
    finally:
        conn.close()


def active_stores() -> list[dict]:
    """Stores with stock in their own MSA type (SDC, SLoc 0002, HD22 -> D22) in Snowflake."""
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT WERKS, COUNT(*), SUM(TRY_TO_NUMBER(VERME, 18, 3)) FROM V2RETAIL.BRONZE.LQUA "
                    "WHERE LGNUM = %s AND LGORT = '0002' AND LENGTH(WERKS) = 4 AND LGTYP = SUBSTR(WERKS, 2, 3) "
                    "AND LGTYP NOT LIKE 'V%%' AND TRY_TO_NUMBER(VERME, 18, 3) > 0 GROUP BY 1 ORDER BY 1", (LGNUM,))
        return [dict(store=w, quants=n, pcs=round(float(q or 0))) for w, n, q in cur.fetchall()]
    finally:
        conn.close()


def store(st: str, d1: str, d2: str) -> dict:
    """One store: quants (all SLoc 0002 types), MARD 0001, sales rows. Same tuple shapes as the live RFC reads."""
    conn = data.connect()
    try:
        cur = conn.cursor()
        cur.execute("SELECT LQNUM, MATNR, LGTYP, LGPLA, VERME, MEINS, CHARG FROM V2RETAIL.BRONZE.LQUA "
                    "WHERE LGNUM = %s AND WERKS = %s AND LGORT = '0002'", (LGNUM, st))
        quants = [(lq, _pad(m), (t or "").strip(), (b or "").strip(), _f(v), (me or "").strip(), (ch or "").strip())
                  for lq, m, t, b, v, me, ch in cur.fetchall()]
        cur.execute("SELECT MATNR, LABST FROM V2RETAIL.BRONZE.MARD WHERE WERKS = %s AND LGORT = '0001' "
                    "AND TRY_TO_NUMBER(LABST, 18, 3) <> 0", (st,))
        mard = [(_pad(m), l) for m, l in cur.fetchall()]
        cur.execute("SELECT MATNR, FKIMG, FKDAT_ANA FROM V2RETAIL.BRONZE.VBRP WHERE WERKS = %s "
                    "AND FKDAT_ANA BETWEEN %s AND %s AND FKART_ANA IN ('FP', 'ZFP')", (st, d1, d2))
        sales = [(_pad(m), q, fd) for m, q, fd in cur.fetchall()]
    finally:
        conn.close()
    return dict(quants=quants, mard=mard, sales=sales)
