"""
Daily V01 stock report (all plants, stores, hub).
Pulls SAP_LQUA (LGTYP='V01') from Snowflake, enriches with store and product
master, writes the DETAILS sheet in the same format as V01-ALL-PLANTS-STORES-HUB,
and drops the file on the shared report path. Intended to run once daily via
Windows Task Scheduler (see register_scheduled_task.ps1 in this folder).
"""
import datetime
import json
import logging
import os
import shutil
import sys
import tempfile

import openpyxl
import snowflake.connector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "snowflake_config.json")
LOG_PATH = os.path.join(SCRIPT_DIR, "run_log.txt")
OUTPUT_DIR = r"C:\Users\anupam.singh\Desktop\INVENTROY REPORT"

HEADERS = [
    "ZONE", "ST_CD", "ST_NM", "S-TYP", "STOR. BIN", "SLOC", "SEG", "DIV", "MC",
    "MAJ-CAT", "ART-NO", "QTY", "VAL", "MRP", "AGGING", "GRC-DATE",
    "DELIVERY NUMBER", "GR NUMBER", "LOC-TYPE",
]

# Columns that must be forced to text so Excel never renders them in
# scientific notation (bin/article/MC codes are numeric-looking strings).
TEXT_COLUMNS = {"ST_CD", "STOR. BIN", "SLOC", "MC", "ART-NO", "DELIVERY NUMBER", "GR NUMBER"}

QUERY = """
SELECT
    spm.ZONE                                                        AS ZONE,
    l.WERKS                                                         AS ST_CD,
    spm.ST_NM                                                       AS ST_NM,
    l.LGTYP                                                         AS S_TYP,
    l.LGPLA                                                         AS STOR_BIN,
    l.LGORT                                                         AS SLOC,
    dp.SEG                                                          AS SEG,
    dp.DIV                                                          AS DIV,
    dp.MC_CODE                                                      AS MC,
    dp.MAJ_CAT                                                      AS MAJ_CAT,
    l.MATNR                                                         AS ART_NO,
    l.VERME                                                         AS QTY,
    dp.MRP                                                          AS MRP,
    CASE WHEN TRY_TO_DATE(l.WDATU, 'YYYYMMDD') IS NOT NULL
         THEN DATEDIFF('day', TO_DATE(l.WDATU, 'YYYYMMDD'), CURRENT_DATE())
    END                                                              AS AGGING,
    TRY_TO_DATE(l.WDATU, 'YYYYMMDD')                                AS GRC_DATE,
    l.VBELN                                                         AS DELIVERY_NUMBER,
    CASE WHEN l.LGPLA REGEXP '^[0-9]+$' THEN l.LGPLA END            AS GR_NUMBER,
    spm.ST_TYP                                                      AS LOC_TYPE
FROM V2RETAIL.BRONZE.SAP_LQUA l
LEFT JOIN V2RETAIL.GOLD.STORE_PLANT_MASTER spm ON spm.ST_CD = l.WERKS
LEFT JOIN V2RETAIL.GOLD.DIM_PRODUCT dp ON CAST(dp.ARTICLE_NUMBER AS VARCHAR) = l.MATNR
WHERE l.LGTYP = 'V01'
"""

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def connect():
    with open(CONFIG_PATH) as f:
        cfg = json.load(f)

    kwargs = dict(
        account=cfg["account"],
        user=cfg["user"],
        warehouse=cfg.get("warehouse", "V2_WH"),
        database="V2RETAIL",
        schema="PUBLIC",
    )
    if cfg.get("role"):
        kwargs["role"] = cfg["role"]

    if cfg.get("private_key_file"):
        kwargs["private_key_file"] = cfg["private_key_file"]
        kwargs["authenticator"] = cfg.get("authenticator", "SNOWFLAKE_JWT")
        if cfg.get("private_key_file_pwd"):
            kwargs["private_key_file_pwd"] = cfg["private_key_file_pwd"]
    else:
        kwargs["password"] = cfg["password"]

    return snowflake.connector.connect(**kwargs)


def build_workbook(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DETAILS"
    ws.append(HEADERS)

    text_idx = [i for i, h in enumerate(HEADERS) if h in TEXT_COLUMNS]
    for row in rows:
        ws.append(list(row))

    # Force text format on the numeric-looking string columns, for every
    # data row, so Excel never silently reinterprets them as numbers.
    for col_idx in text_idx:
        col_letter = openpyxl.utils.get_column_letter(col_idx + 1)
        for cell in ws[col_letter][1:]:
            cell.number_format = "@"

    return wb


def main():
    today = datetime.date.today().isoformat()
    logging.info("Run started for %s", today)
    try:
        conn = connect()
        try:
            cur = conn.cursor()
            cur.execute(QUERY)
            rows = cur.fetchall()
            logging.info("Fetched %d rows", len(rows))
        finally:
            conn.close()

        wb = build_workbook(rows)

        filename = f"V01-ALL-PLANTS-STORES-HUB-{today}.xlsx"
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        final_path = os.path.join(OUTPUT_DIR, filename)

        # Write to a local temp file first, then copy to the network share,
        # so a network hiccup mid-write can't leave a corrupt/partial file
        # at the shared path.
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
            tmp_path = tmp.name
        wb.save(tmp_path)
        shutil.copyfile(tmp_path, final_path)
        os.remove(tmp_path)

        logging.info("Wrote %s (%d rows)", final_path, len(rows))
    except Exception:
        logging.exception("Run failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
