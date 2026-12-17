"""
One-off dump of V2RETAIL.GOLD.MART_DELIVERY_PENDING_LIVE to CSV.
Reuses the key-pair Snowflake connection config from daily_v01_report.py.
"""
import csv
import json
import os

import snowflake.connector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "snowflake_config.json")
OUTPUT_PATH = r"C:\Users\anupam.singh\Desktop\HU REPORT\Delivery_Pending_Report.csv"

QUERY = "SELECT * FROM V2RETAIL.GOLD.MART_DELIVERY_PENDING_LIVE"


def connect():
    with open(CONFIG_PATH) as f:
        cfg = json.load(f)

    kwargs = dict(
        account=cfg["account"],
        user=cfg["user"],
        warehouse=cfg.get("warehouse", "V2_WH"),
        database="V2RETAIL",
        schema="GOLD",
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


def main():
    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(QUERY)
        headers = [d[0] for d in cur.description]
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        row_count = 0
        with open(OUTPUT_PATH, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            while True:
                batch = cur.fetchmany(50000)
                if not batch:
                    break
                writer.writerows(batch)
                row_count += len(batch)
        print(f"Wrote {row_count} rows to {OUTPUT_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
