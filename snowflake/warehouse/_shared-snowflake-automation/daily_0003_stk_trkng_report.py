"""
Daily 0003 stock tracking report (storage location 0003, all stores/articles).
Pulls from the V2RETAIL.PUBLIC.VW_0003_STK_TRKNG_REP Snowflake view (which
already encapsulates the FACT_STOCK / DIM_ARTICLE_V2 / DIM_MERCH_HIERARCHY /
DIM_STORE_V2 join), writes the DETAILS sheet in the legacy 0003-STK-TRKNG_REP
format, and drops the file in the local inventory report folder. Intended to
run once daily via Windows Task Scheduler (see register_scheduled_task.ps1
in this folder).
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
LOG_PATH = os.path.join(SCRIPT_DIR, "run_log_0003_stk_trkng.txt")
OUTPUT_DIR = r"C:\Users\anupam.singh\Desktop\INVENTROY REPORT"

HEADERS = [
    "ST CD", "ST NM", "MC CODE", "SEG", "DIV", "SUB DIV", "MAJ CAT",
    "MATERIAL", "ST_MATERIAL_KEY", "MATERIAL DESCRIPTION", "SLOC", "QTY",
    "trf 0001", "trf 0003", "neg clear 006", "VALU", "WORKING REMARKS",
]

# Columns that must be forced to text so Excel never renders them in
# scientific notation (store/article/MC codes are numeric-looking strings).
TEXT_COLUMNS = {"ST CD", "MC CODE", "MATERIAL", "ST_MATERIAL_KEY", "SLOC"}

QUERY = """
SELECT
    ST_CD, ST_NM, MC_CODE, SEG, DIV, SUB_DIV, MAJ_CAT, MATERIAL,
    ST_MATERIAL_KEY, MATERIAL_DESCRIPTION, SLOC, QTY,
    "trf 0001", "trf 0003", "neg clear 006", VALU, "WORKING REMARKS"
FROM V2RETAIL.PUBLIC.VW_0003_STK_TRKNG_REP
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

    qty_idx = HEADERS.index("QTY")
    valu_idx = HEADERS.index("VALU")
    for row in rows:
        row = list(row)
        if row[qty_idx] is not None:
            row[qty_idx] = float(row[qty_idx])
        if row[valu_idx] is not None:
            row[valu_idx] = float(row[valu_idx])
        ws.append(row)

    text_idx = [i for i, h in enumerate(HEADERS) if h in TEXT_COLUMNS]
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

        filename = f"0003-STK-TRKNG_REP_{today}.xlsx"
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        final_path = os.path.join(OUTPUT_DIR, filename)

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
