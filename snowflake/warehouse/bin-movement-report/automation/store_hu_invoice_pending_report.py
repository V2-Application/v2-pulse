"""
Store-created HU - Invoice Not Created report (Snowflake).

HUs packed AT a store (VEPO.WERKS = store, store storage location e.g. 0005 returns)
that have no valid billing document yet:
  - VPOBJ '12'  : HU not assigned to any delivery -> no invoice possible
  - VPOBJ '01'  : HU packed in a delivery sent from the store, but no VBRK/VBRP
                  (non-cancelled, not S1) references that delivery
DC-packed HUs destined for a store (store = delivery receiver) are excluded.

Output (Desktop\\BIN MOVEMENT REPORT):
  STORE_HU_INVOICE_PENDING_<date>.xlsx  -> Store Summary, HU Summary
  STORE_HU_INVOICE_PENDING_ARTICLE_DETAIL_<date>.csv -> HU x article x qty (too big for Excel)
"""
import csv
import datetime as dt
import json
import os

import snowflake.connector
import xlsxwriter

AUTO_DIR = r"C:\Users\anupam.singh\Desktop\MISC-DESKTOP\INVENTROY REPORT\automation"
OUT_DIR = r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT"

LIVE_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sap_live_vekp_changes.csv")

# Live SAP VEKP rows changed since the 18-08-2026 Snowflake baseline (pulled via RFC, VENUM/VPOBJ/VPOBJKEY/STATUS/AEDAT).
# Snowflake VEKP is never refreshed after a HU's creation day, so these override its VPOBJ/VPOBJKEY until the
# nightly Snowflake refresh carries the updates. If the CSV is missing the report falls back to Snowflake only.
LIVE_SETUP_SQL = [
    "create or replace temporary table T_SAP_LIVE_VEKP (VENUM varchar, VPOBJ varchar, VPOBJKEY varchar, STATUS varchar, AEDAT varchar)",
]
LIVE_COPY_SQL = ("copy into T_SAP_LIVE_VEKP from @%T_SAP_LIVE_VEKP "
                 "file_format = (type = csv skip_header = 1 field_optionally_enclosed_by = '\"')")

DETAIL_SQL = """
create or replace temporary table T_STORE_HU_INV_PENDING as
with inv as (
    select distinct p.vgbel
    from bronze.vbrp p join bronze.vbrk k on k.vbeln = p.vbeln
    where k.fkart <> 'S1' and coalesce(k.fksto,'') not in ('X','true') and p.vgbel is not null
),
h as (
    select v.venum, v.exidv, v.erdat,
           coalesce(s.vpobj, v.vpobj)       as vpobj,
           coalesce(s.vpobjkey, v.vpobjkey) as vpobjkey,
           s.status                         as sap_status,
           s.aedat                          as sap_aedat,
           iff(s.venum is not null, 'SAP live (changed after 18-08-2026)', 'Snowflake') as status_source,
           p.vepos, p.matnr, p.vemng, p.vemeh, p.werks, p.lgort
    from bronze.vekp v
    join bronze.vepo p on p.venum = v.venum
    join (select st_cd as werks, st_full_nm as store_name, zone, reg as region, state, st_stat as store_status
     from bronze.store_plant_master_dv2
     where st_typ = 'STORE'
     qualify row_number() over (partition by st_cd order by id desc) = 1) st on st.werks = p.werks
    left join T_SAP_LIVE_VEKP s on s.venum = v.venum
    where p.lgort <> '' and v.vpobj in ('01','12')
)
select
    h.werks                                   as STORE_CODE,
    st.store_name                             as STORE_NAME,
    st.zone                                   as ZONE,
    st.region                                 as REGION,
    st.state                                  as STATE,
    st.store_status                           as STORE_STATUS,
    ltrim(h.exidv,'0')                        as HU_NUMBER,
    h.venum                                   as INTERNAL_HU,
    to_date(h.erdat,'YYYYMMDD')               as HU_CREATION_DATE,
    datediff(day, to_date(h.erdat,'YYYYMMDD'), current_date()) as HU_AGE_DAYS,
    h.lgort                                   as STORAGE_LOC,
    ltrim(h.matnr,'0')                        as ARTICLE,
    a.article_desc                            as ARTICLE_DESC,
    z.seg                                     as SEGMENT,
    z.division                                as DIVISION,
    z.sub_division                            as SUB_DIVISION,
    z.maj_cat                                 as MAJOR_CATEGORY,
    z.sub_cat_desc                            as SUB_CATEGORY,
    a.material_group                          as MC_CODE,
    coalesce(z.mc_desc, a.material_group_desc) as MC_DESC,
    nullif(nullif(z.season,'NA'),'')          as SEASON_CODE,
    coalesce(ds.season_name, nullif(nullif(z.season,'NA'),'')) as SEASON,
    h.vemng::number(18,3)                     as QTY,
    h.vemeh                                   as UOM,
    iff(l.vbeln is null, 'At store - not in any delivery',
        'In delivery - invoice not created')  as HU_STATUS,
    l.vbeln                                   as DELIVERY_NO,
    l.lfart                                   as DELIVERY_TYPE,
    l.vstel                                   as DELIVERY_FROM_PLANT,
    l.werks                                   as DELIVERY_TO_PLANT,
    coalesce(try_to_date(l.erdat,'YYYYMMDD'), try_to_date(left(l.erdat,10),'YYYY-MM-DD')) as DELIVERY_DATE,
    coalesce(try_to_date(l.wadat_ist,'YYYYMMDD'), try_to_date(left(l.wadat_ist,10),'YYYY-MM-DD')) as PGI_DATE,
    case h.sap_status when '0020' then '0020 Stock at non-HU sloc' when '0040' then '0040 In transit'
         when '0050' then '0050 Posted for GI' when '0010' then '0010 Not posted as GR'
         when '0030' then '0030 Stock at HU sloc' else h.sap_status end as SAP_HU_STATUS,
    try_to_date(nullif(h.sap_aedat,'00000000'),'YYYYMMDD') as SAP_LAST_CHANGED,
    h.status_source                           as STATUS_SOURCE
from h
left join bronze.likp l on l.vbeln = h.vpobjkey
join (select st_cd as werks, st_full_nm as store_name, zone, reg as region, state, st_stat as store_status
     from bronze.store_plant_master_dv2
     where st_typ = 'STORE'
     qualify row_number() over (partition by st_cd order by id desc) = 1) st on st.werks = h.werks
left join silver.dim_article_v2 a on a.article_code = ltrim(h.matnr,'0')
left join gold.zmc_master z on z.matkl = a.material_group
left join gold.dim_season ds on ds.season_code = z.season
where coalesce(h.sap_status,'') <> '0060'                      -- deleted in SAP
  and coalesce(l.vbtyp,'') <> '7'                                -- inbound delivery (HID): received, never billed
  and not (l.vbeln is not null and (coalesce(l.werks,'') = h.werks or l.vbeln in (select vgbel from inv)))
"""

EXCLUDED_SQL = """
with inv as (
    select distinct p.vgbel from bronze.vbrp p join bronze.vbrk k on k.vbeln = p.vbeln
    where k.fkart <> 'S1' and coalesce(k.fksto,'') not in ('X','true') and p.vgbel is not null
)
select case when s.status = '0060' then 'Deleted in SAP'
            when l.vbtyp = '7' then 'Inbound delivery (HID) - no invoice applicable'
            when l.vbeln in (select vgbel from inv) then 'Invoiced'
            when l.werks = p.werks then 'Store is receiver' else 'Pending' end as bucket,
       count(distinct v.venum)
from bronze.vekp v
join (select distinct venum, werks from bronze.vepo where lgort <> '') p on p.venum = v.venum
join (select st_cd as werks, st_full_nm as store_name, zone, reg as region, state, st_stat as store_status
     from bronze.store_plant_master_dv2
     where st_typ = 'STORE'
     qualify row_number() over (partition by st_cd order by id desc) = 1) st on st.werks = p.werks
left join T_SAP_LIVE_VEKP s on s.venum = v.venum
left join bronze.likp l on l.vbeln = coalesce(s.vpobjkey, v.vpobjkey)
where v.vpobj in ('01','12')
group by 1 order by 2 desc
"""

HU_SQL = """
select STORE_CODE, STORE_NAME, ZONE, REGION, STATE, HU_NUMBER, HU_CREATION_DATE, HU_AGE_DAYS,
       case when HU_AGE_DAYS <= 7 then '0-7' when HU_AGE_DAYS <= 30 then '8-30'
            when HU_AGE_DAYS <= 90 then '31-90' when HU_AGE_DAYS <= 180 then '91-180'
            else '180+' end as AGE_BUCKET,
       STORAGE_LOC, HU_STATUS, DELIVERY_NO, DELIVERY_TYPE, DELIVERY_TO_PLANT, PGI_DATE,
       listagg(distinct DIVISION, ', ') within group (order by DIVISION) as DIVISIONS,
       listagg(distinct MAJOR_CATEGORY, ', ') within group (order by MAJOR_CATEGORY) as MAJOR_CATEGORIES,
       listagg(distinct SEASON, ', ') within group (order by SEASON) as SEASONS,
       count(distinct ARTICLE) as ARTICLE_COUNT, sum(QTY) as TOTAL_QTY
from T_STORE_HU_INV_PENDING
group by all
order by STORE_CODE, HU_CREATION_DATE, HU_NUMBER
"""

STORE_SQL = """
select STORE_CODE, STORE_NAME, ZONE, REGION, STATE,
       count(distinct HU_NUMBER) as HU_COUNT,
       count(distinct iff(HU_STATUS like 'At store%', HU_NUMBER, null)) as HU_NOT_IN_DELIVERY,
       count(distinct iff(HU_STATUS like 'In delivery%', HU_NUMBER, null)) as HU_IN_DELIVERY_NO_INVOICE,
       sum(QTY) as TOTAL_QTY,
       count(distinct iff(HU_AGE_DAYS <= 30, HU_NUMBER, null)) as HU_0_30_DAYS,
       count(distinct iff(HU_AGE_DAYS between 31 and 90, HU_NUMBER, null)) as HU_31_90_DAYS,
       count(distinct iff(HU_AGE_DAYS > 90, HU_NUMBER, null)) as HU_90_PLUS_DAYS,
       min(HU_CREATION_DATE) as OLDEST_HU_DATE, max(HU_CREATION_DATE) as LATEST_HU_DATE
from T_STORE_HU_INV_PENDING
group by all
order by HU_COUNT desc
"""

DETAIL_EXPORT_SQL = "select * from T_STORE_HU_INV_PENDING order by STORE_CODE, HU_CREATION_DATE, HU_NUMBER, ARTICLE"


def connect():
    with open(os.path.join(AUTO_DIR, "snowflake_config.json")) as f:
        cfg = json.load(f)
    return snowflake.connector.connect(
        account=cfg["account"], user=cfg["user"], warehouse=cfg["warehouse"], role=cfg["role"],
        database="V2RETAIL", schema="PUBLIC", authenticator="SNOWFLAKE_JWT",
        private_key_file=os.path.join(AUTO_DIR, "keys", "anupam_rsa.p8"),
    )


def write_sheet(wb, name, cur, fmts):
    ws = wb.add_worksheet(name)
    cols = [d[0] for d in cur.description]
    for c, h in enumerate(cols):
        ws.write(0, c, h, fmts["hdr"])
        ws.set_column(c, c, max(10, min(40, len(h) + 2)))
    r = 0
    while True:
        rows = cur.fetchmany(50000)
        if not rows:
            break
        for row in rows:
            r += 1
            for c, v in enumerate(row):
                if isinstance(v, dt.date):
                    ws.write_datetime(r, c, dt.datetime(v.year, v.month, v.day), fmts["date"])
                elif v is None:
                    continue
                elif hasattr(v, "is_integer"):  # Decimal / float
                    ws.write_number(r, c, float(v))
                else:
                    ws.write(r, c, v)
    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, r, len(cols) - 1)
    return r


def main():
    today = dt.date.today().isoformat()
    xlsx_path = os.path.join(OUT_DIR, f"STORE_HU_INVOICE_PENDING_{today}.xlsx")
    csv_path = os.path.join(OUT_DIR, f"STORE_HU_INVOICE_PENDING_ARTICLE_DETAIL_{today}.csv")

    conn = connect()
    cur = conn.cursor()
    for q in LIVE_SETUP_SQL:
        cur.execute(q)
    live_used = os.path.exists(LIVE_CSV)
    if live_used:
        cur.execute(f"put 'file://{LIVE_CSV.replace(os.sep, '/')}' @%T_SAP_LIVE_VEKP auto_compress=true overwrite=true")
        cur.execute(LIVE_COPY_SQL)
        cur.execute("select count(*) from T_SAP_LIVE_VEKP")
        print("live SAP VEKP rows loaded:", cur.fetchone()[0])
    cur.execute(DETAIL_SQL)
    cur.execute(EXCLUDED_SQL)
    buckets = cur.fetchall()
    print("store-created HU buckets:", buckets)

    wb = xlsxwriter.Workbook(xlsx_path, {"constant_memory": True})
    fmts = {"hdr": wb.add_format({"bold": True, "bg_color": "#DDEBF7", "border": 1}),
            "date": wb.add_format({"num_format": "dd-mm-yyyy"})}
    cur.execute(STORE_SQL)
    n_store = write_sheet(wb, "Store Summary", cur, fmts)
    cur.execute(HU_SQL)
    n_hu = write_sheet(wb, "HU Summary", cur, fmts)
    cur.execute("select count(*) from T_STORE_HU_INV_PENDING")
    if cur.fetchone()[0] < 1_048_000:
        cur.execute(DETAIL_EXPORT_SQL)
        write_sheet(wb, "Article Detail", cur, fmts)
    notes = wb.add_worksheet("Notes")
    for i, line in enumerate([
        f"Generated {dt.datetime.now():%d-%m-%Y %H:%M} from Snowflake V2RETAIL (BRONZE VEKP/VEPO/LIKP/VBRK/VBRP).",
        "Scope: HUs packed at a store (VEPO plant = ST_TYP 'STORE' in BRONZE.STORE_PLANT_MASTER_DV2, store storage location e.g. 0005) with no invoice.",
        "HU not assigned to delivery = VEKP.VPOBJ 12 (no delivery, so no invoice).",
        "In delivery - invoice not created = HU's delivery has no non-cancelled billing document (ZGST/ZUB1 etc.).",
        "Product hierarchy & season from GOLD.ZMC_MASTER (SAP MC master) on article MC; season names from GOLD.DIM_SEASON (MW/HW shown as code).",
        "Excluded: DC-packed HUs sent TO a store, HUs in inbound deliveries (HID, received - never billed), HUs deleted in SAP.",
        "Snowflake VEKP is loaded once per HU on its creation day (full load 18-08-2026) and is not refreshed.",
        ("HU delivery/status was overridden with live SAP VEKP for every HU changed since 18-08-2026 "
         "(see STATUS_SOURCE column); HUs deleted in SAP (status 0060) are excluded." if live_used else
         "WARNING: live SAP override file not found - recent HUs may be shown as not in delivery when they have moved."),
        "Store-created HU buckets (distinct HUs): " + ", ".join(f"{b}={n:,}" for b, n in buckets),
        "Article-level detail (HU x article x qty): Article Detail sheet (when under the Excel row limit) and the _ARTICLE_DETAIL_ CSV.",
    ]):
        notes.write(i, 0, line)
    notes.set_column(0, 0, 120)
    wb.close()

    cur.execute(DETAIL_EXPORT_SQL)
    n_det = 0
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([d[0] for d in cur.description])
        while True:
            rows = cur.fetchmany(100000)
            if not rows:
                break
            w.writerows([[v.strftime("%d-%m-%Y") if isinstance(v, dt.date) else v for v in r] for r in rows])
            n_det += len(rows)
    conn.close()
    print(f"stores={n_store} hus={n_hu} detail_lines={n_det}")
    print(xlsx_path)
    print(csv_path)


if __name__ == "__main__":
    main()
