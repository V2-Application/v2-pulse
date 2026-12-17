"""Article Creation portal (articlecreation.v2retail.net) -> V2RETAIL.GOLD.PORTAL_ART_CREATED.
Same lists as the portal's Created pages (status APPROVED): Approver (regular articles), Body article, Fabric
article, GM article - article number, approver name / email, approved / created at,
source (SRM / manual), SAP sync status, PPT, design, vendor, hierarchy. Full reload every run (~30K rows).
Login: email PORTAL_USER, password from env AP or Windows Credential Manager (keyring service articlecreation.v2retail.net).
Also loads the portal FG major category grid value master + size master -> V2RETAIL.GOLD.PORTAL_MAJCAT_GRID.
Usage: python load_portal_created.py"""
import datetime as dt
import os
import sys

import requests

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (SF loader)

HERE = os.path.dirname(os.path.abspath(__file__))
B = "https://articlecreation.v2retail.net/api"
PORTAL_USER = "anand1@v2kart.com"
TARGET = "V2RETAIL.GOLD.PORTAL_ART_CREATED"
GRID_TARGET = "V2RETAIL.GOLD.PORTAL_MAJCAT_GRID"
LISTS = [("REGULAR", "/approver/items"), ("BODY", "/approver/body-articles"),
         ("FABRIC", "/approver/fabric-article-data"), ("GM", "/approver/gm-articles")]
LOG = os.path.join(HERE, "load_portal_created_log.txt")
COLS = ["LIST_TYPE", "ITEM_ID", "ARTICLE_NUMBER", "SAP_ARTICLE_ID", "APPROVAL_STATUS", "APPROVED_AT", "CREATED_AT", "APPROVER_ID",
        "APPROVER_NAME", "APPROVER_EMAIL", "UPLOADED_BY", "SOURCE", "SAP_SYNC_STATUS", "PPT_NUMBER", "DESIGN_NUMBER",
        "VENDOR_CODE", "VENDOR_NAME", "DIVISION", "SUB_DIVISION", "MAJOR_CATEGORY", "MC_CODE", "ARTICLE_DESCRIPTION",
        "BODY_ARTICLE", "FABRIC_ARTICLE"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def password():
    if os.environ.get("AP"):
        return os.environ["AP"]
    import keyring
    pw = keyring.get_password("articlecreation.v2retail.net", PORTAL_USER)
    if not pw:
        raise SystemExit(f"no password: set env AP or keyring articlecreation.v2retail.net / {PORTAL_USER}")
    return pw


def login():
    r = requests.post(B + "/auth/login", json={"email": PORTAL_USER, "password": password()}, timeout=60)
    r.raise_for_status()
    return {"Authorization": "Bearer " + r.json()["data"]["token"]}


def pull_grid(hdr):
    """Portal FG major category grid value master (Admin > Major category grid) + Size master (sizes per MAJ_CAT, as MJ_SZ)."""
    d = requests.get(B + "/article-config/majcat-grid", headers=hdr, timeout=600)
    d.raise_for_status()
    grid = [[mj, attr, v] for mj, g in d.json()["data"].items() for attr, vals in g.items() for v in vals]
    n_grid = len(grid)
    for mj in sorted({r[0] for r in grid}):
        r = requests.get(B + "/approver/sizes-for-majcat/" + requests.utils.quote(mj, safe=""), headers=hdr, timeout=60)
        if r.ok:
            grid += [[mj, "MJ_SZ", v] for v in r.json().get("sizes") or []]
    log(f"portal grid: {n_grid} grid values + {len(grid) - n_grid} sizes, {len({r[0] for r in grid})} MAJ_CATs")
    return grid


def pull(hdr):
    rows = []
    for kind, path in LISTS:
        n0, page = len(rows), 1
        while True:
            r = requests.get(B + path, headers=hdr, timeout=300,
                             params={"page": page, "limit": 1000, "status": "APPROVED", "pathType": "created"})
            r.raise_for_status()
            d = r.json()
            for x in d["data"]:
                ap = x.get("approver") or {}
                art = x.get("articleNumber") or x.get("sapArticleId") or (x.get("bodyArticle") if kind == "BODY" else None)
                rows.append([kind, x.get("id"), art, x.get("sapArticleId"), x.get("approvalStatus"),
                             x.get("approvedAt"), x.get("createdAt"), x.get("approvedBy"), ap.get("name"), ap.get("email"),
                             x.get("userName"), x.get("source"), x.get("sapSyncStatus"), x.get("pptNumber"),
                             x.get("designNumber"), x.get("vendorCode"), x.get("vendorName"), x.get("division"),
                             x.get("subDivision"), x.get("majorCategory"), x.get("mcCode"), x.get("articleDescription"),
                             x.get("bodyArticle"), x.get("fabricArticleNumber")])
            m = d.get("meta") or {}
            if not d["data"] or page * 1000 >= int(m.get("total") or 0):
                break
            page += 1
        log(f"portal {kind}: {len(rows) - n0} approved items (meta total {m.get('total')})")
    return rows


def main():
    hdr = login()
    rows = pull(hdr)
    grid = pull_grid(hdr)
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.cur.execute("USE SCHEMA V2RETAIL.PUBLIC")
    if len(grid) < 100000:
        log(f"only {len(grid)} grid rows from portal - not replacing {GRID_TARGET}")
    else:
        sf.load("T_PORTAL_GRID", ["MAJ_CAT", "GRID", "VALUE"], [dict(zip(["MAJ_CAT", "GRID", "VALUE"], r)) for r in grid])
        sf.cur.execute(f"""CREATE OR REPLACE TABLE {GRID_TARGET} COPY GRANTS
          COMMENT = 'Article Creation portal FG major category grid value master (+ size master as MJ_SZ): MAJ_CAT x grid x value. Loaded by load_portal_created.py.'
        AS SELECT DISTINCT UPPER(TRIM(MAJ_CAT)) AS MAJ_CAT, GRID, UPPER(TRIM(VALUE)) AS VALUE,
                  CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::timestamp_ntz AS LOADED_AT
           FROM T_PORTAL_GRID WHERE NULLIF(TRIM(VALUE), '') IS NOT NULL""")
        sf.cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT MAJ_CAT) FROM {GRID_TARGET}")
        log(f"{GRID_TARGET}: rows / MAJ_CATs = {sf.cur.fetchone()}")
    if len(rows) < 1000:
        raise SystemExit(f"only {len(rows)} rows from portal - not replacing {TARGET}")
    sf.load("T_PORTAL_ART", COLS, [{c: ("" if v is None else str(v)) for c, v in zip(COLS, r)} for r in rows])
    sf.cur.execute(f"""CREATE OR REPLACE TABLE {TARGET} COPY GRANTS
      COMMENT = 'Article Creation portal (articlecreation.v2retail.net) Created lists (regular / body / fabric / GM): article x approver / uploaded by. Loaded by load_portal_created.py.'
    AS SELECT LIST_TYPE, ITEM_ID, NULLIF(ARTICLE_NUMBER, '') AS ARTICLE_NUMBER, NULLIF(SAP_ARTICLE_ID, '') AS SAP_ARTICLE_ID,
              APPROVAL_STATUS, CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', TRY_TO_TIMESTAMP_NTZ(APPROVED_AT)) AS APPROVED_AT_IST,
              CONVERT_TIMEZONE('UTC', 'Asia/Kolkata', TRY_TO_TIMESTAMP_NTZ(CREATED_AT)) AS CREATED_AT_IST,
              APPROVER_ID, APPROVER_NAME, APPROVER_EMAIL, UPLOADED_BY, SOURCE, SAP_SYNC_STATUS, PPT_NUMBER, DESIGN_NUMBER,
              VENDOR_CODE, VENDOR_NAME, DIVISION, SUB_DIVISION, MAJOR_CATEGORY, MC_CODE, ARTICLE_DESCRIPTION,
              NULLIF(BODY_ARTICLE, '') AS BODY_ARTICLE, NULLIF(FABRIC_ARTICLE, '') AS FABRIC_ARTICLE,
              CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::timestamp_ntz AS LOADED_AT
       FROM T_PORTAL_ART""")
    sf.cur.execute(f"SELECT COUNT(*), COUNT(DISTINCT ARTICLE_NUMBER), COUNT(APPROVER_NAME) FROM {TARGET}")
    log(f"{TARGET}: rows / articles / with approver = {sf.cur.fetchone()}")


if __name__ == "__main__":
    main()
