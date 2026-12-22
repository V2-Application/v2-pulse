"""Copy SAP table ZCRATE_RH01_FILE into V2RETAIL.PULSE.ZCRATE_RH01_FILE (full replace).

Reads SAP with RFC_READ_TABLE through the SAP RFC proxy (read only, env=prod) and replaces the Snowflake table in one
transaction. Stopgap until the SAP sync (.24 server) carries the table into BRONZE.

    call env.bat            (PULSE_SF_ACCOUNT / _USER / _ROLE / _KEY_PATH / _WAREHOUSE: a role that may write PULSE)
    set PULSE_RFC_KEY=...   (the proxy's X-RFC-Key - never commit it)
    venv\\Scripts\\python.exe snowflake\\ho-warehouse\\load_zcrate_rh01_file.py

Refuses to load when SAP returns no rows, or less than half the rows already in Snowflake.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

import snowflake.connector
from cryptography.hazmat.primitives import serialization

PROXY = "https://sap-api.v2retail.net/api/rfc/proxy?env=prod"
TABLE = "V2RETAIL.PULSE.ZCRATE_RH01_FILE"
COLS = ["MANDT", "LGNUM", "WERKS", "IM_FILE", "CRATE", "LGPLA", "MATNR", "LGTYP", "ERDAT", "ERNAM", "UZEIT"]
PAGE = 20000


def read_sap():
    rows, skip = [], 0
    while True:
        body = json.dumps({"bapiname": "RFC_READ_TABLE", "QUERY_TABLE": "ZCRATE_RH01_FILE", "DELIMITER": "|",
                           "ROWCOUNT": PAGE, "ROWSKIPS": skip}).encode()   # all fields, in COLS order
        req = urllib.request.Request(PROXY, body, {"Content-Type": "application/json", "User-Agent": "v2pulse-loader",
                                                   "X-RFC-Key": os.environ["PULSE_RFC_KEY"]})
        d = json.load(urllib.request.urlopen(req, timeout=300))
        page = d.get("DATA") or []
        if skip and "ROWSKIPS" not in d.get("_PARAMS_APPLIED", []):
            sys.exit("proxy ignored ROWSKIPS - stopped so no row is loaded twice")
        for r in page:
            v = [x.strip() for x in r["WA"].split("|")]
            if len(v) != len(COLS):
                sys.exit("unexpected row from SAP: %r" % r)
            v[8] = datetime.strptime(v[8], "%Y%m%d").date() if v[8].strip("0") else None   # ERDAT
            rows.append(v)
        if len(page) < PAGE:
            return rows
        skip += PAGE


def connect():
    key = serialization.load_pem_private_key(open(os.environ["PULSE_SF_KEY_PATH"], "rb").read(), None)
    return snowflake.connector.connect(
        account=os.environ["PULSE_SF_ACCOUNT"], user=os.environ["PULSE_SF_USER"], role=os.environ["PULSE_SF_ROLE"],
        warehouse=os.environ.get("PULSE_SF_WAREHOUSE", "COMPUTE_WH"),
        private_key=key.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))


def main():
    rows = read_sap()
    if not rows:
        sys.exit("SAP returned no rows - Snowflake left as it is")
    now = datetime.now(timezone(timedelta(hours=5, minutes=30))).replace(tzinfo=None)
    con = connect()
    try:
        cur = con.cursor()
        cur.execute("select count(*) from " + TABLE)
        old = cur.fetchone()[0]
        if old and len(rows) < old / 2:
            sys.exit("SAP returned %d rows, Snowflake has %d - less than half, not replaced" % (len(rows), old))
        cur.execute("begin")
        cur.execute("delete from " + TABLE)
        cur.executemany("insert into %s (%s, LOADED_AT) values (%s)" % (TABLE, ", ".join(COLS), ", ".join(["%s"] * 12)),
                        [r + [now] for r in rows])
        cur.execute("commit")
        print("loaded %d rows into %s (was %d) at %s IST" % (len(rows), TABLE, old, now))
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()


if __name__ == "__main__":
    main()
