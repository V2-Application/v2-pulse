"""FA TRANSFER INVOICE vs GRN report: asset transfers raised on asset-transfer.v2retail.net (and manual ones) are
STOs of type ZSTA (EKKO.BSART). Chain per PO line: PO -> delivery (LIPS.VGBEL/VGPOS) -> PGI (LIKP.WADAT_IST) ->
invoice (VBFA delivery->M tax invoice ZGST / U local ZUB1, VBRK/VBRP; FKSTO = cancelled) -> GRN at destination (EKBE VGABE 1, mvt 101/102).
Portal POs are created by SAP_CLOUDAI, everything else is MANUAL.

All documents are pulled live from SAP prod (Snowflake BRONZE is a day behind and carries stale FKSTO on some
invoices). Store zone comes from GOLD.STORE_PLANT_MASTER when Snowflake is reachable, names fall back to T001W.
Aging: pending = today - invoice date; GRN done = GRN posting date - invoice date.
Writes V2RETAIL.GOLD.FA_TRANSFER_INV_GRN_LINE / _INVOICE (owner PROGRAMMER_DEV_ROLE) for the V2Pulse report
(PULSE views: fa_transfer_pulse_views.sql).
Usage: python build_fa_transfer.py [--xlsx]   (--xlsx also writes FA-TRANSFER-INV-GRN-<date>.xlsx in the parent folder)
"""
import datetime as dt
import os
import sys

import pandas as pd

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\SLOC INTRANSIT REPORT\automation")
import build_hub_intransit as h  # noqa: E402  (pull / pull_list over v2-universal-mcp, 72-char WHERE padding)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.dirname(HERE)
BUCKETS = ["0-3 DAYS", "4-7 DAYS", "8-15 DAYS", "16-30 DAYS", ">30 DAYS"]


def log(m):
    line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {m}"
    print(line, flush=True)
    with open(os.path.join(HERE, "fa_transfer_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def d8(s):
    return pd.to_datetime(s, format="%Y%m%d", errors="coerce")


def ts(d, t):
    return pd.to_datetime(d.str.cat(t.str.zfill(6)), format="%Y%m%d%H%M%S", errors="coerce")


def num(s):
    return pd.to_numeric(s, errors="coerce").fillna(0)


def df(rows, cols):
    return pd.DataFrame(rows, columns=cols)


def bucket(days):
    if pd.isna(days):
        return None
    return BUCKETS[0] if days <= 3 else BUCKETS[1] if days <= 7 else BUCKETS[2] if days <= 15 \
        else BUCKETS[3] if days <= 30 else BUCKETS[4]


def store_master(plants):
    t001w = df(h.pull_list("T001W", ["WERKS", "NAME1"], "WERKS", plants), ["WERKS", "NAME1"])
    names = dict(zip(t001w.WERKS, t001w.NAME1))
    zone = {}
    try:
        from build_bin_art_report import connect
        cur = connect().cursor()
        for cd, nm, zn in cur.execute("SELECT ST_CD, ST_NM, ZONE FROM V2RETAIL.GOLD.STORE_PLANT_MASTER"):
            if cd in plants:
                names[cd] = nm or names.get(cd)
                zone[cd] = zn
    except Exception as e:   # zone is a nice-to-have, the report stands without it
        log(f"store master from Snowflake skipped: {e!r}")
    return names, zone


def inventory_link(twins):
    """Asset article (1519 '-NV' paper twin the STO moves) -> actual inventory article. SAP keeps the link in
    MARA.BISMT only on the early twins; for the rest take the one non-twin, non-scrap article with the same material
    group whose description is the twin's without '-NV' (agrees with BISMT 21/21 where both exist). Several or no
    candidates -> left blank, never guessed. The portal itself holds the real link but exposes no API to us."""
    mara = df(h.pull_list("MARA", ["MATNR", "MATKL", "BISMT"], "MATNR", [t.zfill(18) for t in twins]),
              ["MATNR", "MATKL", "BISMT"])
    mara["ASSET"] = mara.MATNR.str.lstrip("0")
    mara["BISMT"] = mara.BISMT.str.lstrip("0")
    tdesc = df(h.pull_list("MAKT", ["MATNR", "MAKTX"], "MATNR", list(mara.MATNR), ("SPRAS = 'E' AND",)), ["MATNR", "MAKTX"])
    mara = mara.merge(tdesc, on="MATNR", how="left")
    from build_bin_art_report import connect
    grp = ", ".join(f"'{g}'" for g in sorted(set(mara.MATKL)))
    cand = pd.DataFrame(connect().cursor().execute(f"""
        SELECT DISTINCT LTRIM(a.MATNR, '0'), a.MATKL, t.MAKTX FROM V2RETAIL.BRONZE.MARA a
        JOIN V2RETAIL.BRONZE.MAKT t ON t.MATNR = a.MATNR
        WHERE a.MATKL IN ({grp}) AND LTRIM(a.MATNR, '0') NOT LIKE '1519%' AND t.MAKTX NOT ILIKE '%SCRAP%'""").fetchall(),
        columns=["REAL", "MATKL", "MAKTX"])
    out = []
    for r in mara.itertuples():
        if r.BISMT:
            out.append((r.ASSET, r.BISMT, "SAP (MARA BISMT)"))
            continue
        d = r.MAKTX or ""
        base = d[:-3] if d.endswith("-NV") else d[:-2] if d.endswith("-N") else d[:-1] if d.endswith("-") else d
        c = cand[(cand.MATKL == r.MATKL) & ((cand.MAKTX == base) | ((len(d) >= 40) & cand.MAKTX.str.startswith(base)))]
        reals = sorted(set(c.REAL))
        out.append((r.ASSET, reals[0], "DESCRIPTION MATCH") if len(reals) == 1 else
                   (r.ASSET, None, ("NOT LINKED - candidates: " + ", ".join(reals) if len(reals) <= 5
                                    else f"NOT LINKED - {len(reals)} candidates") if reals else "NOT LINKED - no match"))
    link = pd.DataFrame(out, columns=["ASSET_ARTICLE", "INVENTORY_ARTICLE", "INVENTORY_LINK"])
    reals = sorted(set(link.INVENTORY_ARTICLE.dropna()))
    rdesc = df(h.pull_list("MAKT", ["MATNR", "MAKTX"], "MATNR", [x.zfill(18) for x in reals], ("SPRAS = 'E' AND",)),
               ["MATNR", "MAKTX"])
    rdesc = dict(zip(rdesc.MATNR.str.lstrip("0"), rdesc.MAKTX))
    link["INVENTORY_ARTICLE_DESC"] = link.INVENTORY_ARTICLE.map(rdesc)
    log(f"inventory article link: {link.INVENTORY_LINK.str.split(' - ').str[0].value_counts().to_dict()}")
    return link


def build():
    ekko = df(h.pull("EKKO", ["EBELN", "BEDAT", "ERNAM", "RESWK", "LOEKZ"], "BSART = 'ZSTA'"),
              ["EBELN", "BEDAT", "ERNAM", "RESWK", "LOEKZ"])
    ekko = ekko[ekko.LOEKZ == ""]
    pos = list(ekko.EBELN)
    ekpo = df(h.pull_list("EKPO", ["EBELN", "EBELP", "WERKS", "MATNR", "TXZ01", "MENGE", "MEINS", "LOEKZ"], "EBELN", pos),
              ["EBELN", "EBELP", "WERKS", "MATNR", "TXZ01", "MENGE", "MEINS", "LOEKZ"])
    ekpo = ekpo[ekpo.LOEKZ == ""]
    ekbe = df(h.pull_list("EKBE", ["EBELN", "EBELP", "VGABE", "BELNR", "BUDAT", "CPUDT", "CPUTM", "MENGE", "SHKZG"],
                          "EBELN", pos, ("( VGABE = '1' OR VGABE = '8' ) AND",)),
              ["EBELN", "EBELP", "VGABE", "BELNR", "BUDAT", "CPUDT", "CPUTM", "MENGE", "SHKZG"])
    dlvs = sorted(set(ekbe.loc[ekbe.VGABE == "8", "BELNR"]))
    log(f"ZSTA POs {len(pos)}, lines {len(ekpo)}, deliveries {len(dlvs)}")

    lips = df(h.pull_list("LIPS", ["VBELN", "POSNR", "VGBEL", "VGPOS", "LFIMG"], "VBELN", dlvs),
              ["VBELN", "POSNR", "VGBEL", "VGPOS", "LFIMG"])
    likp = df(h.pull_list("LIKP", ["VBELN", "WADAT_IST"], "VBELN", dlvs), ["VBELN", "WADAT_IST"])
    vbfa = df(h.pull_list("VBFA", ["VBELV", "VBELN"], "VBELV", dlvs, ("( VBTYP_N = 'M' OR VBTYP_N = 'U' ) AND",)), ["VBELV", "VBELN"])
    invs = sorted(set(vbfa.VBELN))
    vbrk = df(h.pull_list("VBRK", ["VBELN", "FKART", "FKDAT", "ERDAT", "ERZET", "FKSTO"], "VBELN", invs),
              ["VBELN", "FKART", "FKDAT", "ERDAT", "ERZET", "FKSTO"])
    vbrp = df(h.pull_list("VBRP", ["VBELN", "POSNR", "VGBEL", "VGPOS", "FKIMG", "NETWR"], "VBELN", invs),
              ["VBELN", "POSNR", "VGBEL", "VGPOS", "FKIMG", "NETWR"])
    log(f"invoices {len(invs)} ({(vbrk.FKSTO == 'X').sum()} cancelled)")

    # PO line -> delivery item -> latest non-cancelled invoice item (a cancelled-only line keeps its cancelled one)
    lines = ekpo.merge(ekko[["EBELN", "BEDAT", "ERNAM", "RESWK"]], on="EBELN")
    lines["k_po"] = lines.EBELP.astype(int)
    lips["k_po"] = lips.VGPOS.astype(int)
    lips = lips.merge(likp, on="VBELN", how="left")
    lines = lines.merge(lips.rename(columns={"VBELN": "DLV", "POSNR": "DLV_POS", "VGBEL": "EBELN"})
                        [["EBELN", "k_po", "DLV", "DLV_POS", "WADAT_IST"]], on=["EBELN", "k_po"], how="left")
    vbrp = vbrp.merge(vbrk, on="VBELN")
    vbrp["CANCELLED"] = vbrp.FKSTO == "X"
    vbrp["INV_AT"] = ts(vbrp.ERDAT, vbrp.ERZET)
    vbrp["k_dl"] = vbrp.VGPOS.astype(int)
    lines["k_dl"] = pd.to_numeric(lines.DLV_POS, errors="coerce")
    lines = lines.merge(vbrp.rename(columns={"VBELN": "INV", "VGBEL": "DLV"})
                        [["DLV", "k_dl", "INV", "FKART", "FKDAT", "INV_AT", "FKIMG", "NETWR", "CANCELLED"]],
                        on=["DLV", "k_dl"], how="left")
    lines = (lines.sort_values(["CANCELLED", "INV_AT"], ascending=[True, False], na_position="last")
             .drop_duplicates(["EBELN", "EBELP"]))

    gr = ekbe[ekbe.VGABE == "1"].copy()
    gr["k_po"] = gr.EBELP.astype(int)
    gr["Q"] = num(gr.MENGE) * gr.SHKZG.map(lambda s: -1 if s == "H" else 1)
    gr["AT"] = ts(gr.CPUDT, gr.CPUTM)
    gr = gr.groupby(["EBELN", "k_po"]).agg(GRN_QTY=("Q", "sum"), GRN_DATE=("BUDAT", "max"), GRN_AT=("AT", "max"),
                                          GRN_DOC=("BELNR", lambda s: ", ".join(sorted(set(s))))).reset_index()
    lines = lines.merge(gr, on=["EBELN", "k_po"], how="left")

    today = pd.Timestamp(dt.date.today())
    L = pd.DataFrame({
        "SRC_STORE": lines.RESWK, "DEST_STORE": lines.WERKS,
        "CREATED_VIA": lines.ERNAM.map(lambda u: "PORTAL" if u == "SAP_CLOUDAI" else "MANUAL"),
        "PO_NO": lines.EBELN, "PO_LINE": lines.k_po, "PO_DATE": d8(lines.BEDAT),
        "ASSET_ARTICLE": lines.MATNR.str.lstrip("0"), "ASSET_ARTICLE_DESC": lines.TXZ01, "UOM": lines.MEINS, "PO_QTY": num(lines.MENGE),
        "DELIVERY_NO": lines.DLV.str.lstrip("0"), "PGI_DATE": d8(lines.WADAT_IST),
        "INVOICE_NO": lines.INV.str.lstrip("0"), "INVOICE_TYPE": lines.FKART, "INVOICE_CANCELLED": lines.CANCELLED.map({True: "YES", False: "NO"}),
        "INVOICE_DATE": d8(lines.FKDAT), "INVOICE_CREATED_AT": lines.INV_AT,
        "INVOICE_QTY": num(lines.FKIMG), "INVOICE_VALUE": num(lines.NETWR),
        "GRN_QTY": lines.GRN_QTY.fillna(0), "GRN_DATE": d8(lines.GRN_DATE), "GRN_CREATED_AT": lines.GRN_AT, "GRN_DOC_NO": lines.GRN_DOC,
    })
    has_inv = L.INVOICE_NO.notna() & (L.INVOICE_CANCELLED == "NO")
    done = has_inv & (L.GRN_QTY >= L.INVOICE_QTY) & (L.INVOICE_QTY > 0)
    L["PENDING_QTY"] = (L.INVOICE_QTY.where(has_inv, 0) - L.GRN_QTY).clip(lower=0)
    L["PENDING_VALUE"] = (L.INVOICE_VALUE * L.PENDING_QTY / L.INVOICE_QTY.where(L.INVOICE_QTY > 0)).fillna(0).round(2)
    L["STATUS"] = "GRN PENDING"
    L.loc[has_inv & (L.GRN_QTY > 0) & ~done, "STATUS"] = "GRN PARTIAL"
    L.loc[done, "STATUS"] = "GRN DONE"
    L.loc[L.INVOICE_CANCELLED == "YES", "STATUS"] = "INVOICE CANCELLED"
    L.loc[L.INVOICE_NO.isna(), "STATUS"] = "INVOICE NOT CREATED"
    L["AGING_DAYS"] = ((L.GRN_DATE.where(done, today) - L.INVOICE_DATE).dt.days).where(has_inv)
    L["AGING_BUCKET"] = L.AGING_DAYS.map(bucket)

    link = inventory_link(sorted(set(L.ASSET_ARTICLE)))
    L = L.merge(link, on="ASSET_ARTICLE", how="left")
    pos_ = list(L.columns).index("ASSET_ARTICLE_DESC") + 1
    L = L[list(L.columns[:pos_]) + ["INVENTORY_ARTICLE", "INVENTORY_ARTICLE_DESC", "INVENTORY_LINK"]
          + [c for c in L.columns[pos_:] if not c.startswith("INVENTORY_")]]

    plants = sorted(set(L.SRC_STORE) | set(L.DEST_STORE))
    names, zone = store_master(plants)
    L.insert(1, "SRC_STORE_NAME", L.SRC_STORE.map(names))
    L.insert(3, "DEST_STORE_NAME", L.DEST_STORE.map(names))
    L.insert(4, "DEST_ZONE", L.DEST_STORE.map(zone))
    return L.sort_values(["DEST_STORE", "INVOICE_DATE", "PO_NO", "PO_LINE"]).reset_index(drop=True)


def invoice_wise(L):
    g = L[L.INVOICE_NO.notna()].groupby(
        ["DEST_STORE", "DEST_STORE_NAME", "DEST_ZONE", "SRC_STORE", "SRC_STORE_NAME", "CREATED_VIA", "INVOICE_NO",
         "INVOICE_TYPE", "INVOICE_CANCELLED", "INVOICE_DATE", "INVOICE_CREATED_AT"], dropna=False)
    I = g.agg(PO_NO=("PO_NO", lambda s: ", ".join(sorted(set(s)))), PO_DATE=("PO_DATE", "min"),
              DELIVERY_NO=("DELIVERY_NO", "first"), PGI_DATE=("PGI_DATE", "min"), ARTICLES=("ASSET_ARTICLE", "nunique"),
              INVOICE_QTY=("INVOICE_QTY", "sum"), INVOICE_VALUE=("INVOICE_VALUE", "sum"), GRN_QTY=("GRN_QTY", "sum"),
              PENDING_QTY=("PENDING_QTY", "sum"), PENDING_VALUE=("PENDING_VALUE", "sum"),
              FIRST_GRN_DATE=("GRN_DATE", "min"), LAST_GRN_DATE=("GRN_DATE", "max"), GRN_CREATED_AT=("GRN_CREATED_AT", "max"),
              GRN_DOC_NO=("GRN_DOC_NO", lambda s: ", ".join(sorted({x for v in s.dropna() for x in v.split(", ")}))),
              N_DONE=("STATUS", lambda s: (s == "GRN DONE").sum()), N=("STATUS", "size")).reset_index()
    I["STATUS"] = I.apply(lambda r: "INVOICE CANCELLED" if r.INVOICE_CANCELLED == "YES" else "GRN DONE" if r.N_DONE == r.N
                          else "GRN PENDING" if r.GRN_QTY <= 0 else "GRN PARTIAL", axis=1)
    today = pd.Timestamp(dt.date.today())
    I["AGING_DAYS"] = (I.LAST_GRN_DATE.where(I.STATUS == "GRN DONE", today) - I.INVOICE_DATE).dt.days
    I.loc[I.STATUS == "INVOICE CANCELLED", "AGING_DAYS"] = None
    I["AGING_BUCKET"] = I.AGING_DAYS.map(bucket)
    I.loc[I.STATUS == "GRN DONE", "AGING_BUCKET"] = "GRN DONE"
    return I.drop(columns=["N_DONE", "N"]).sort_values(["DEST_STORE", "INVOICE_DATE"]).reset_index(drop=True)


def store_summary(I, side):
    code, name = (f"{side}_STORE", f"{side}_STORE_NAME")
    v = I[I.STATUS != "INVOICE CANCELLED"].copy()
    pend = v.STATUS != "GRN DONE"
    v["DONE_DAYS"] = v.AGING_DAYS.where(~pend)
    v["PEND_DAYS"] = v.AGING_DAYS.where(pend)
    keys = [code, name] + (["DEST_ZONE"] if side == "DEST" else [])
    S = v.groupby(keys, dropna=False).agg(
        INVOICES=("INVOICE_NO", "nunique"), INVOICE_QTY=("INVOICE_QTY", "sum"), INVOICE_VALUE=("INVOICE_VALUE", "sum"),
        GRN_DONE=("STATUS", lambda s: (s == "GRN DONE").sum()), GRN_PARTIAL=("STATUS", lambda s: (s == "GRN PARTIAL").sum()),
        GRN_PENDING=("STATUS", lambda s: (s == "GRN PENDING").sum()),
        PENDING_QTY=("PENDING_QTY", "sum"), PENDING_VALUE=("PENDING_VALUE", "sum"),
        AVG_INV_TO_GRN_DAYS=("DONE_DAYS", "mean"), MAX_PENDING_AGING=("PEND_DAYS", "max"),
        OLDEST_PENDING_INV_DATE=("INVOICE_DATE", lambda s: s[pend.loc[s.index]].min())).reset_index()
    b = pd.crosstab(v.loc[pend, code], v.loc[pend, "AGING_BUCKET"]).reindex(columns=BUCKETS, fill_value=0)
    b.columns = [f"PEND {c}" for c in b.columns]
    S = S.merge(b, left_on=code, right_index=True, how="left")
    S[b.columns] = S[b.columns].fillna(0).astype(int)
    S["AVG_INV_TO_GRN_DAYS"] = S.AVG_INV_TO_GRN_DAYS.round(1)
    return S.sort_values(["PENDING_VALUE", "GRN_PENDING"], ascending=False).reset_index(drop=True)


def write(L, I, out):
    sd, ss = store_summary(I, "DEST"), store_summary(I, "SRC")
    with pd.ExcelWriter(out, engine="xlsxwriter", datetime_format="dd-mm-yyyy hh:mm", date_format="dd-mm-yyyy") as xw:
        wb = xw.book
        hdr = wb.add_format({"bold": True, "bg_color": "#1F4E78", "font_color": "white", "border": 1, "text_wrap": True,
                             "valign": "vcenter"})
        for sheet, d in (("DEST STORE SUMMARY", sd), ("SRC STORE SUMMARY", ss), ("INVOICE WISE", I), ("ARTICLE DETAIL", L)):
            d = d.copy()
            for c in d.columns:   # dates without a time part read better as plain dates
                if pd.api.types.is_datetime64_any_dtype(d[c]) and not c.endswith("_AT"):
                    d[c] = d[c].dt.date
            d.to_excel(xw, sheet_name=sheet, index=False, startrow=1)
            ws = xw.sheets[sheet]
            ws.write(0, 0, f"FA transfer (ZSTA STO) - invoice vs destination GRN, live SAP as of {dt.datetime.now():%d-%m-%Y %H:%M}")
            for i, c in enumerate(d.columns):
                ws.write(1, i, c, hdr)
                ws.set_column(i, i, min(max(len(c), 10) + 2, 40))
            ws.freeze_panes(2, 2)
            ws.autofilter(1, 0, len(d) + 1, len(d.columns) - 1)
    return sd


def sf_type(s):
    if pd.api.types.is_datetime64_any_dtype(s):
        return "TIMESTAMP_NTZ" if s.name.endswith("_AT") else "DATE"
    return "NUMBER(18,3)" if pd.api.types.is_numeric_dtype(s) else "VARCHAR"


def to_gold(cur, table, d):
    """Replace a GOLD table with the frame (owner PROGRAMMER_DEV_ROLE, read by PULSE views)."""
    d = d.copy()
    d["REFRESHED_AT"] = pd.Timestamp(dt.datetime.now())
    cols = ", ".join(f'"{c}" {sf_type(d[c])}' for c in d.columns)
    cur.execute(f"CREATE OR REPLACE TABLE {table} ({cols})")
    rows = [[None if pd.isna(v) else v.to_pydatetime() if isinstance(v, pd.Timestamp) else v for v in r]
            for r in d.astype(object).itertuples(index=False)]
    cur.executemany(f"INSERT INTO {table} VALUES ({', '.join(['%s'] * len(d.columns))})", rows)
    cur.execute(f"GRANT SELECT ON TABLE {table} TO ROLE DATA_PLATFORM_ADMIN")   # CREATE OR REPLACE drops grants


def main():
    L = build()
    I = invoice_wise(L)
    from build_bin_art_report import connect
    cur = connect().cursor()
    cur.execute(f"USE ROLE {h.GOLD_ROLE}")
    to_gold(cur, "V2RETAIL.GOLD.FA_TRANSFER_INV_GRN_LINE", L)
    to_gold(cur, "V2RETAIL.GOLD.FA_TRANSFER_INV_GRN_INVOICE", I)
    log(f"GOLD.FA_TRANSFER_INV_GRN_LINE / _INVOICE: {len(L)} lines, {I.INVOICE_NO.nunique()} invoices; "
        f"status {I.STATUS.value_counts().to_dict()}")
    if "--xlsx" in sys.argv:
        out = os.path.join(OUT_DIR, f"FA-TRANSFER-INV-GRN-{dt.date.today():%d.%m.%Y}.xlsx")
        sd = write(L, I, out)
        log(f"{out}: {len(sd)} destination stores")


if __name__ == "__main__":
    main()
