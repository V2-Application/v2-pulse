"""Snowflake session from the locally stored PROGRAMMER_DEV_ROLE key (~/.snowflake/programmer_dev_rsa_key.p8).

    python sf_admin.py --probe USER [USER ...]   which user accepts the key, and its roles
    python sf_admin.py --user U --role R --run file.sql   run a script statement by statement
    python sf_admin.py --user U --role R --query "select ..."
The key is read from the file only; nothing secret is printed.
"""
import os
import sys

import snowflake.connector
from cryptography.hazmat.primitives.serialization import (Encoding, NoEncryption, PrivateFormat,
                                                          load_pem_private_key)

ACCOUNT = "A3121383155871-HH80816"
KEY = os.path.expanduser("~/.snowflake/programmer_dev_rsa_key.p8")


def key_bytes():
    with open(KEY, "rb") as fh:
        return load_pem_private_key(fh.read(), password=None).private_bytes(
            Encoding.DER, PrivateFormat.PKCS8, NoEncryption())


def connect(user, role=None):
    kw = dict(account=ACCOUNT, user=user, private_key=key_bytes(), login_timeout=40,
              warehouse="COMPUTE_WH", database="V2RETAIL")
    if role:
        kw["role"] = role
    return snowflake.connector.connect(**kw)


def split_sql(text):
    out, buf, q, d = [], [], False, False          # d: inside a $$ ... $$ body (procedures, functions)
    for line in text.splitlines():
        s = line.strip()
        if not q and not d and (not s or s.startswith("--")):
            continue
        buf.append(line)
        d ^= line.count("$$") % 2 == 1
        if not d:
            q ^= line.count("'") % 2 == 1
        if not q and not d and s.endswith(";"):
            out.append("\n".join(buf).rstrip().rstrip(";"))
            buf = []
    if "".join(buf).strip():
        out.append("\n".join(buf))
    return out


def main(a):
    if a[0] == "--probe":
        for u in a[1:]:
            try:
                c = connect(u)
                cur = c.cursor()
                cur.execute("select current_user(), current_role(), current_available_roles()")
                print(u, "-> OK", cur.fetchone()[1:])
                c.close()
            except Exception as e:  # noqa: BLE001
                print(u, "-> fail:", str(e).splitlines()[0][:90])
        return
    user = a[a.index("--user") + 1]
    role = a[a.index("--role") + 1]
    c = connect(user, role)
    cur = c.cursor()
    if "--query" in a:
        cur.execute(a[a.index("--query") + 1])
        for r in cur.fetchall():
            print(r)
        return
    stmts = split_sql(open(a[a.index("--run") + 1], encoding="utf-8").read())
    for i, s in enumerate(stmts, 1):
        head = " ".join(s.split())[:110]
        try:
            cur.execute(s)
            res = cur.fetchone()
            print("%2d OK   %s  -> %s" % (i, head, (res or [""])[0]))
        except Exception as e:  # noqa: BLE001
            print("%2d FAIL %s  -> %s" % (i, head, str(e).splitlines()[0][:160]))
            if "--keep-going" not in a:
                sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
