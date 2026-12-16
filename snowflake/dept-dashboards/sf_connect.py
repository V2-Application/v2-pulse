"""
Snowflake connection for the share-folder copier (sync_dept_dashboards.py).

Logs in as the service user DEPTDASH_SVC (key-pair only, role DEPTDASH_LOADER: read + append to
BRONZE.DEPT_DASHBOARD_RAW / _FILES). Replaces the personal PRATHAM login (15-Dec-2026).
The private key is NOT in git: it lives only on the machine that runs the copier.
Override the path with DEPTDASH_KEY_PATH if the key is kept elsewhere.
"""

import os

import snowflake.connector
from cryptography.hazmat.primitives import serialization

ACCOUNT = "a3121383155871-hh80816"
USER = "DEPTDASH_SVC"
ROLE = "DEPTDASH_LOADER"
WAREHOUSE = "COMPUTE_WH"
DATABASE = "V2RETAIL"
SCHEMA = "BRONZE"
KEY_PATH = os.environ.get(
    "DEPTDASH_KEY_PATH", os.path.expanduser(r"~\.snowflake\deptdash_svc_rsa.p8")
)


def get_connection():
    with open(KEY_PATH, "rb") as f:
        p_key = serialization.load_pem_private_key(f.read(), password=None)
    pkb = p_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    return snowflake.connector.connect(
        account=ACCOUNT,
        user=USER,
        private_key=pkb,
        role=ROLE,
        warehouse=WAREHOUSE,
        database=DATABASE,
        schema=SCHEMA,
    )
