"""V01 PENDING - HU x article (user 16-11-2026: "this report in a separate tab HU and article wise, in V01").
Live SAP VEKP (by delivery = VPOBJKEY) + VEPO (by HU) for every delivery that has stock in V01 (GOLD.DT_V01_PENDING),
cached in V2RETAIL.GOLD.V01_DLV_HU. A delivery is pulled once (GR done -> packing final); deliveries without any HU get
one marker row (VENUM ''). Snowflake BRONZE.VEKP/VEPO are not used: they keep the FIRST delivery of an HU (DC -> hub),
not the hub -> store delivery it was moved to.
Usage: python build_v01_hu.py [max_deliveries]
"""
import datetime as dt
import os
import sys

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = "V2RETAIL.GOLD.V01_DLV_HU"
BATCH = 1000
COLS = ["DELIVERY", "VENUM", "EXIDV", "VPOBJ", "MATNR", "VEMNG"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "v01_hu_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main(limit=None):
    sf = h.SF()
    sf.cur.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    sf.cur.execute("USE SECONDARY ROLES ALL")
    sf.q(f"CREATE TABLE IF NOT EXISTS {CACHE} (DELIVERY VARCHAR, VENUM VARCHAR, EXIDV VARCHAR, VPOBJ VARCHAR, "
         "MATNR VARCHAR, VEMNG NUMBER(15,3), LOADED_AT TIMESTAMP_NTZ)")
    sf.q(f"GRANT SELECT ON TABLE {CACHE} TO ROLE PULSE_SVC_ROLE")
    new = [r[0] for r in sf.q(
        "SELECT DISTINCT LPAD(DELIVERY, 10, '0') FROM V2RETAIL.GOLD.DT_V01_PENDING WHERE COALESCE(DELIVERY, '') <> '' AND (SEG IN ('APP', 'GM', 'MKT') OR MAJ_CAT ILIKE 'CO_CARRY_BAG%') "
        f"AND LPAD(DELIVERY, 10, '0') NOT IN (SELECT DELIVERY FROM {CACHE}) ORDER BY 1 DESC")]
    if limit:
        new = new[:limit]
    log(f"V01 deliveries not cached yet: {len(new)}")
    for i in range(0, len(new), BATCH):
        keys = new[i:i + BATCH]
        vekp = h.pull_list("VEKP", ["VENUM", "EXIDV", "VPOBJ", "VPOBJKEY"], "VPOBJKEY", keys)
        hus = {r["VENUM"]: r for r in vekp}
        vepo = h.pull_list("VEPO", ["VENUM", "MATNR", "VEMNG"], "VENUM", list(hus)) if hus else []
        rows, seen = [], set()
        for p in vepo:
            k = hus.get(p["VENUM"])
            if not k or not p["MATNR"]:   # nested HU line (no material)
                continue
            rows.append(dict(DELIVERY=k["VPOBJKEY"], VENUM=k["VENUM"], EXIDV=k["EXIDV"].lstrip("0"), VPOBJ=k["VPOBJ"],
                             MATNR=p["MATNR"].lstrip("0"), VEMNG=p["VEMNG"] or "0"))
            seen.add(k["VPOBJKEY"])
        rows += [dict(DELIVERY=d, VENUM="", EXIDV="", VPOBJ="", MATNR="", VEMNG="0") for d in keys if d not in seen]
        sf.load("T_V01_HU", COLS, rows)
        sf.q(f"INSERT INTO {CACHE} SELECT DELIVERY, VENUM, EXIDV, VPOBJ, MATNR, TRY_TO_NUMBER(VEMNG, 15, 3), "
             "CURRENT_TIMESTAMP()::timestamp_ntz FROM T_V01_HU")
        log(f"{i + len(keys)}/{len(new)} deliveries: {len(hus)} HUs, {len(rows)} rows, {len(keys) - len(seen)} without HU")
    log("done")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
