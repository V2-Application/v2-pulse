"""Load PRODUCTION STYLES - APPROVED (Excel + photos) into Snowflake. 15-Dec-2026 piyush.

Feeds V2RETAIL.PULSE.PD_PROD_STYLE_XL and PD_PROD_STYLE_PHOTO (01_tables.sql); the view V_MST_PD_PROD_STYLES (02_...sql) and the
MIS page /mis/pd-prod-styles read them. Run again when the Excel or the photo share changes; each run replaces both tables.

  1. prepare (needs Pillow and the office network; any Python with Pillow + openpyxl):
       python load_prod_styles.py prepare --xlsx "C:\\...\\PRODUCTION STYLES- APPROVED.xlsx" --out <work dir>
     reads both sheets, indexes every image under the PO COMMITEE share (file names only), matches them to the styles,
     resizes the matched ones (thumb 220 px, big 1100 px; already-resized files in <work dir>/img are kept) and writes
     <work dir>/xl.csv and <work dir>/photo.csv.
  2. load (the V2Pulse venv, run from the repo folder; a Snowflake key-pair user with write on V2RETAIL.PULSE):
       set PULSE_SF_USER=... & set PULSE_SF_ROLE=... & set PULSE_SF_KEY_PATH=...
       .venv\\Scripts\\python.exe snowflake\\pd-prod-styles\\load_prod_styles.py load --out <work dir>
     PUTs the two CSVs to the tables' stages and replaces the rows in one transaction.

Photo match: file name without extension, letters and digits only, = the style no (EXACT); else a file name that contains the
style no (CONTAINS: R- prefix of the REJECTED folders, "V2KD61322,-61322A"). Files in REJECTED folders come last, then newest
first; up to 3 per style.
"""
import argparse
import base64
import collections
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

SHARE = r"\\File\0-v2\04-DEPARTMENT\02-PO COMMITEE\13-PRESENTATION\02-P-PHOTOS"
EXT = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".jfif")
MAX_PER_STYLE = 3
csv.field_size_limit(2 ** 30)


def norm(s):
    return re.sub(r"[^A-Z0-9]", "", str(s).upper())


def _date(v):
    return v.date().isoformat() if isinstance(v, dt.datetime) else (v.isoformat() if isinstance(v, dt.date) else "")


def _txt(v):
    if v is None:
        return ""
    s = str(v).strip()
    return "" if s.upper() in ("#N/A", "N/A", "NONE") else s


def read_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws, sheet in ((wb.worksheets[1], "APPROVED"), (wb.worksheets[0], "RECEIVED")):
        for n, r in enumerate(ws.iter_rows(min_row=5, values_only=True), 5):
            if len(r) < 7 or r[2] is None or _txt(r[2]) == "":
                continue
            d = _date(r[1])
            out.append({"SHEET": sheet, "XL_ROW": n, "RECD_DT": d if sheet == "RECEIVED" else "", "APP_DT": d if sheet == "APPROVED" else "",
                        "STYLE_NO": _txt(r[2]), "DIV": _txt(r[3]), "SUB_DIV": _txt(r[4]), "MAJ_CAT": _txt(r[5]),
                        "FG_ARTICLE": _txt(r[6]).split(".")[0]})
    return out


def index_share(root):
    files, done = [], [0]

    def scan(d):
        sub = []
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            sub.append(e.path)
                        elif e.name.lower().endswith(EXT):
                            files.append((e.path, int(e.stat().st_mtime)))
                    except OSError:
                        pass
        except OSError as ex:
            print("skip", d, ex)
        done[0] += 1
        return sub
    level, t = [root], time.time()
    with ThreadPoolExecutor(32) as ex:
        while level:
            nxt = []
            for s in ex.map(scan, level):
                nxt += s
            level = nxt
            print(f"  folders {done[0]}, images {len(files)}, {time.time() - t:.0f}s")
    return files


def match(styles, files):
    names = [(norm(re.sub(r"(\.(jpe?g|png|webp|bmp|jfif))+$", "", os.path.basename(p), flags=re.I)), p, m) for p, m in files]
    by = collections.defaultdict(list)
    for n, p, m in names:
        by[n].append((p, m))
    out, stat = [], collections.Counter()
    for st in styles:
        k, how = norm(st), "EXACT"
        c = by.get(k, [])
        if not c and len(k) >= 7:
            c, how = [(p, m) for n, p, m in names if k in n], "CONTAINS"
        if not c:
            stat["NONE"] += 1
            continue
        stat[how] += 1
        c = sorted(c, key=lambda x: ("\\REJECTED\\" in x[0].upper(), -x[1]))
        for i, (p, m) in enumerate(c[:MAX_PER_STYLE], 1):
            out.append({"style": st, "seq": i, "path": p, "mtime": m, "match": how, "rejected": "\\REJECTED\\" in p.upper()})
    print("  styles:", dict(stat))
    return out


def resize(matches, img_dir):
    from PIL import Image, ImageOps
    os.makedirs(img_dir, exist_ok=True)

    def one(i):
        t, b = os.path.join(img_dir, f"{i}_t.jpg"), os.path.join(img_dir, f"{i}_b.jpg")
        if os.path.exists(t) and os.path.exists(b):
            return None
        try:
            with open(matches[i]["path"], "rb") as f:
                im = ImageOps.exif_transpose(Image.open(io.BytesIO(f.read()))).convert("RGB")
            big = im.copy()
            big.thumbnail((1100, 1100), Image.LANCZOS)
            big.save(b, "JPEG", quality=78, optimize=True)
            im.thumbnail((220, 220), Image.LANCZOS)
            im.save(t, "JPEG", quality=72, optimize=True)
        except Exception as e:  # noqa: BLE001
            return f"  not read: {matches[i]['path']}: {e}"
    with ThreadPoolExecutor(12) as ex:
        for n, r in enumerate(ex.map(one, range(len(matches)))):
            if r:
                print(r)
            if n % 250 == 0:
                print(f"  resized {n}/{len(matches)}")


def prepare(a):
    os.makedirs(a.out, exist_ok=True)
    rows = read_xlsx(a.xlsx)
    print("Excel rows:", len(rows))
    mj = os.path.join(a.out, "matches.json")
    if a.reuse_matches and os.path.exists(mj):
        matches = json.load(open(mj))
    else:
        files = index_share(SHARE)
        matches = match(list(dict.fromkeys(r["STYLE_NO"] for r in rows)), files)
        json.dump(matches, open(mj, "w"))
    img = os.path.join(a.out, "img")
    resize(matches, img)
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(a.out, "xl.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for r in rows:
            w.writerow([r["SHEET"], r["XL_ROW"], r["RECD_DT"], r["APP_DT"], r["STYLE_NO"], r["DIV"], r["SUB_DIV"], r["MAJ_CAT"], r["FG_ARTICLE"], now])
    n = 0
    with open(os.path.join(a.out, "photo.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for i, m in enumerate(matches):
            t, b = os.path.join(img, f"{i}_t.jpg"), os.path.join(img, f"{i}_b.jpg")
            if not (os.path.exists(t) and os.path.exists(b)):
                continue
            uri = lambda p: "data:image/jpeg;base64," + base64.b64encode(open(p, "rb").read()).decode()  # noqa: E731
            w.writerow([m["style"], m["seq"], m["path"], dt.datetime.fromtimestamp(m["mtime"]).strftime("%Y-%m-%d %H:%M:%S"),
                        m["match"], "TRUE" if m["rejected"] else "FALSE", uri(t), uri(b), now])
            n += 1
    print("photo rows:", n)


def load(a):
    sys.path.insert(0, os.getcwd())
    import snowflake.connector
    from cryptography.hazmat.primitives import serialization
    from pulse.config import settings
    s = settings()
    key = serialization.load_pem_private_key(open(os.environ["PULSE_SF_KEY_PATH"], "rb").read(), password=None).private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    con = snowflake.connector.connect(account=getattr(s, "sf_account", None) or getattr(s, "snowflake_account", None),
                                      user=os.environ["PULSE_SF_USER"], private_key=key, role=os.environ["PULSE_SF_ROLE"],
                                      warehouse=os.environ.get("PULSE_SF_WAREHOUSE", "SHARED_XS_WH"), database="V2RETAIL", schema="PULSE")
    cur = con.cursor()
    fmt = "file_format = (type = csv field_optionally_enclosed_by = '\"' empty_field_as_null = true escape_unenclosed_field = none)"  # keep the \\\\File\\... paths
    for tab, fn in (("PD_PROD_STYLE_XL", "xl.csv"), ("PD_PROD_STYLE_PHOTO", "photo.csv")):
        p = os.path.abspath(os.path.join(a.out, fn)).replace("\\", "/")
        cur.execute(f"remove @%{tab}")
        cur.execute(f"put 'file://{p}' @%{tab} auto_compress = true overwrite = true")
    cur.execute("begin")
    try:
        for tab in ("PD_PROD_STYLE_XL", "PD_PROD_STYLE_PHOTO"):
            cur.execute(f"delete from {tab}")
            cur.execute(f"copy into {tab} from @%{tab} {fmt} purge = true on_error = abort_statement")
            print(tab, cur.fetchall())
        cur.execute("commit")
    except Exception:
        cur.execute("rollback")
        raise
    for tab in ("PD_PROD_STYLE_XL", "PD_PROD_STYLE_PHOTO"):
        cur.execute(f"select count(*), count(distinct STYLE_NO) from {tab}")
        print(tab, "rows / styles:", cur.fetchone())


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p1 = sp.add_parser("prepare")
    p1.add_argument("--xlsx", required=True)
    p1.add_argument("--out", required=True)
    p1.add_argument("--reuse-matches", action="store_true", help="keep <out>/matches.json instead of indexing the share again")
    p2 = sp.add_parser("load")
    p2.add_argument("--out", required=True)
    args = ap.parse_args()
    prepare(args) if args.cmd == "prepare" else load(args)
