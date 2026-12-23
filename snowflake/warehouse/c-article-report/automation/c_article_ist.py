"""C-ARTICLE REPORT (user 22-12-2026): C-article inter store transfer -> GOLD.C_ARTICLE_IST (store pair x variant article).
"if for a store the C-article is not performing, transfer it to another nearest store where C-article stock is less";
"if the same article is performing well at the destination, no C discount there, sell as fresh article".
SEND  : active C-article (ZDISC_ARTL flag Y), C-tagged >= MIN_TAG_DAYS, stock > 0 (0001+0002+0006+0017), no net sale in last 30 days.
RECEIVE: operating, not SPGR1 01; same article sold there in last 30 days and L30D sale > its stock (short of 30 days cover);
         and the store holds LESS C-article stock in that MAJ_CAT than the sender.
ROUTE : via hub (user 22-12-2026 "send via hub mapped store"): FROM store -> its hub -> only stores mapped to the SAME hub
         (BRONZE.ZWMHUB01, latest extract).
SELL_AS: C-ARTICLE = active on the C list at the destination too; FRESH = not on it (sell without C discount).
QTY   : nearest store first, up to L30D sale - stock, never the same piece twice; store pairs below MIN_LOT dropped and
        their pieces re-offered to the remaining pairs. In-transit to the destination is NOT counted.
No sale in 30 days = confirmed by user 22-12-2026; tag age 30 days and min 10 pcs are Claude's defaults. Run by load_zdisc_artl.py rebuild(); standalone: python c_article_ist.py"""
import collections, csv, gzip, os, sys, tempfile

sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect  # noqa: E402

MIN_TAG_DAYS, MIN_LOT = 30, 10
G = "V2RETAIL.GOLD."
B = "V2RETAIL.BRONZE."

STAGE_SQL = [f"""CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_ART AS
SELECT ARTICLE, COALESCE(MAX(MAJ_CAT), 'NOT GIVEN') AS MJ FROM {G}C_ARTICLE GROUP BY 1""",
f"""CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_POS AS
WITH td AS (SELECT MAX(DT) D FROM {B}DAY_WISE_ST_VAR_SALE WHERE DT >= CURRENT_DATE - 10),
sd AS (SELECT MAX(DT) D FROM {B}DAY_WISE_ST_VAR_STOCK WHERE KPI = '0001'),
c AS (SELECT PLANT, ARTICLE, MAX(UPDATED_ON) UD FROM {G}C_ARTICLE WHERE PLANT_TYPE = 'STORE' AND FLAG = 'Y' GROUP BY 1, 2),
a AS (SELECT DISTINCT ARTICLE FROM c),
k AS (SELECT ST_CD PLANT, TO_VARCHAR(ARTICLE_NUMBER) ARTICLE, SUM(GREATEST(STOCK_Q, 0)) Q FROM {B}DAY_WISE_ST_VAR_STOCK, sd
      WHERE DT = sd.D AND KPI IN ('0001', '0002', '0006', '0017') GROUP BY 1, 2),
s AS (SELECT ST_CD PLANT, TO_VARCHAR(ARTICLE_NUMBER) ARTICLE, SUM(SALE_Q) L30 FROM {B}DAY_WISE_ST_VAR_SALE, td
      WHERE DT BETWEEN td.D - 29 AND td.D GROUP BY 1, 2),
u AS (SELECT PLANT, ARTICLE FROM k WHERE Q > 0 UNION SELECT PLANT, ARTICLE FROM s WHERE L30 > 0)
SELECT u.PLANT, u.ARTICLE, COALESCE(k.Q, 0) Q, COALESCE(s.L30, 0) L30, c.PLANT IS NOT NULL IS_C, c.UD, sd.D STK_DT, td.D SALE_DT
FROM u CROSS JOIN sd CROSS JOIN td JOIN a USING (ARTICLE) LEFT JOIN k USING (PLANT, ARTICLE)
LEFT JOIN s USING (PLANT, ARTICLE) LEFT JOIN c USING (PLANT, ARTICLE)""",
f"""CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_GEO AS
SELECT i.ST_CD PLANT, MAX(i.ST_NM) NM, MAX(LAT)::FLOAT LAT, MAX(LON)::FLOAT LON, MAX(OPERATING_F) OPF, MAX(IFF(w.SPGR1 = '01', 1, 0)) INACT
FROM V2RETAIL.PULSE.IST_BGT_INPUT i LEFT JOIN {G}STORE_SPGR1_LIVE w ON w.LOCNR = i.ST_CD GROUP BY 1
HAVING MAX(LAT) IS NOT NULL AND MAX(LON) IS NOT NULL""",
f"""CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_HUB AS
SELECT UPPER(TRIM(PLANT)) PLANT, MAX(UPPER(TRIM(HUB))) HUB, MAX(HUB_NAME) HUB_NM FROM {B}ZWMHUB01
WHERE EXTRACT_DATE = (SELECT MAX(EXTRACT_DATE) FROM {B}ZWMHUB01) AND NULLIF(TRIM(HUB), '') IS NOT NULL GROUP BY 1""",
f"""CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_MJ AS
SELECT PLANT, MJ, SUM(Q) CQ FROM {G}T_IST_POS JOIN {G}T_IST_ART USING (ARTICLE) WHERE IS_C GROUP BY 1, 2"""]

PAIR_SQL = f"""SELECT d.PLANT, r.PLANT, d.ARTICLE, d.Q::FLOAT, (r.L30 - r.Q)::FLOAT, HAVERSINE(gf.LAT, gf.LON, gt.LAT, gt.LON) KM
FROM {G}T_IST_POS d
JOIN {G}T_IST_POS r ON r.ARTICLE = d.ARTICLE AND r.PLANT <> d.PLANT AND r.L30 > r.Q
JOIN {G}T_IST_GEO gf ON gf.PLANT = d.PLANT
JOIN {G}T_IST_GEO gt ON gt.PLANT = r.PLANT AND gt.OPF = 1 AND gt.INACT = 0
JOIN {G}T_IST_HUB hf ON hf.PLANT = d.PLANT
JOIN {G}T_IST_HUB ht ON ht.PLANT = r.PLANT AND ht.HUB = hf.HUB
JOIN {G}T_IST_ART m ON m.ARTICLE = d.ARTICLE
JOIN {G}T_IST_MJ mf ON mf.PLANT = d.PLANT AND mf.MJ = m.MJ
LEFT JOIN {G}T_IST_MJ mt ON mt.PLANT = r.PLANT AND mt.MJ = m.MJ
WHERE d.IS_C AND d.L30 <= 0 AND d.Q > 0 AND d.UD <= CURRENT_DATE - {MIN_TAG_DAYS} AND COALESCE(mt.CQ, 0) < mf.CQ
ORDER BY KM, 1, 2, 3"""

FINAL_SQL = f"""CREATE OR REPLACE TABLE {G}C_ARTICLE_IST COPY GRANTS
COMMENT = 'C-ARTICLE REPORT: non-selling C-articles -> nearest store that sells them and has less C-stock; SELL_AS FRESH / C-ARTICLE. Rebuilt daily by c_article_ist.py.'
AS WITH am AS (
  SELECT ARTICLE, MAX(ARTICLE_DESC) ARTICLE_DESC, MAX(GEN_ARTICLE) GEN_ARTICLE, MAX(COLOR) COLOR, MAX(SIZE) SIZE, MAX(SEG) SEG, MAX(DIV) AS DIVN,
         MAX(SUB_DIV) SUB_DIV, MAX(MAJ_CAT) MAJ_CAT, MAX(SEASON) SEASON, MAX(MRP) MRP FROM {G}C_ARTICLE GROUP BY 1),
dc AS (SELECT PLANT, ARTICLE, MAX(DISC_PCT) DISC_PCT, MAX(DISCOUNT_TYPE) DISCOUNT_TYPE FROM {G}C_ARTICLE WHERE FLAG = 'Y' GROUP BY 1, 2)
SELECT l.F AS FROM_ST, gf.NM AS FROM_NM, h.HUB, h.HUB_NM, l.T AS TO_ST, gt.NM AS TO_NM, l.KM, l.A AS ARTICLE, am.ARTICLE_DESC, am.GEN_ARTICLE, am.COLOR, am.SIZE,
       am.SEG, am.DIVN, am.SUB_DIV, COALESCE(am.MAJ_CAT, 'NOT GIVEN') AS MAJ_CAT, am.SEASON, am.MRP,
       IFF(r.IS_C, 'C-ARTICLE', 'FRESH') AS SELL_AS, l.U AS TRF_Q, l.U * am.MRP AS TRF_MRP_V,
       dc.DISC_PCT AS FROM_DISC, dc.DISCOUNT_TYPE AS FROM_DISC_TYPE, d.UD AS FROM_TAG_DT, d.Q AS FROM_ART_STK,
       r.Q AS TO_ART_STK, r.L30 AS TO_ART_L30, mf.CQ AS FROM_MJ_C_STK, COALESCE(mt.CQ, 0) AS TO_MJ_C_STK, d.STK_DT, d.SALE_DT,
       CONVERT_TIMEZONE('Asia/Kolkata', CURRENT_TIMESTAMP())::TIMESTAMP_NTZ AS REFRESHED_AT
FROM {G}T_IST_LINES l
JOIN {G}T_IST_POS d ON d.PLANT = l.F AND d.ARTICLE = l.A JOIN {G}T_IST_POS r ON r.PLANT = l.T AND r.ARTICLE = l.A
JOIN {G}T_IST_GEO gf ON gf.PLANT = l.F JOIN {G}T_IST_GEO gt ON gt.PLANT = l.T
JOIN {G}T_IST_HUB h ON h.PLANT = l.F
JOIN am ON am.ARTICLE = l.A JOIN {G}T_IST_ART m ON m.ARTICLE = l.A
LEFT JOIN dc ON dc.PLANT = l.F AND dc.ARTICLE = l.A
JOIN {G}T_IST_MJ mf ON mf.PLANT = l.F AND mf.MJ = m.MJ LEFT JOIN {G}T_IST_MJ mt ON mt.PLANT = l.T AND mt.MJ = m.MJ"""


def allocate(pairs):
    """pairs in km order. Round 1 = plain nearest first; round 2 = only store pairs that reached MIN_LOT, from full stock again."""
    def once(ok):
        left, need, out, tot = {}, {}, [], collections.Counter()
        for f, t, a, q, n, km in pairs:
            if ok is not None and (f, t) not in ok:
                continue
            x = int(min(left.get((f, a), q), need.get((t, a), n)))
            if x > 0:
                left[(f, a)] = left.get((f, a), q) - x
                need[(t, a)] = need.get((t, a), n) - x
                out.append((f, t, a, x, round(km, 1)))
                tot[(f, t)] += x
        return out, {p for p, v in tot.items() if v >= MIN_LOT}
    out, ok = once(None)
    while True:   # a pair can shrink when another one is dropped -> repeat until all pairs hold MIN_LOT
        out, ok2 = once(ok)
        if ok2 == ok:
            return out
        ok = ok2


def build(cur, log=print):
    for q in STAGE_SQL:
        cur.execute(q)
    pairs = cur.execute(PAIR_SQL).fetchall()
    lines = allocate(pairs)
    if not lines:
        raise RuntimeError("C-article transfer: 0 lines - old table kept")
    with tempfile.TemporaryDirectory() as td:
        fn = os.path.join(td, "c_article_ist.csv.gz")
        with gzip.open(fn, "wt", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(lines)
        cur.execute(f"CREATE OR REPLACE TEMPORARY TABLE {G}T_IST_LINES (F VARCHAR, T VARCHAR, A VARCHAR, U NUMBER, KM FLOAT)")
        cur.execute(f"PUT 'file://{fn.replace(os.sep, '/')}' @~/c_article_ist/ OVERWRITE=TRUE AUTO_COMPRESS=FALSE")
    cur.execute(f"COPY INTO {G}T_IST_LINES FROM @~/c_article_ist/ FILE_FORMAT=(TYPE=CSV COMPRESSION=GZIP) PURGE=TRUE")
    cur.execute(FINAL_SQL)
    n, q = cur.execute(f"SELECT COUNT(*), SUM(TRF_Q) FROM {G}C_ARTICLE_IST").fetchone()
    if n != len(lines) or q != sum(x[3] for x in lines):
        raise RuntimeError(f"C-article transfer: table {n}/{q} vs allocated {len(lines)}/{sum(x[3] for x in lines)}")
    cur.execute(f"GRANT SELECT ON TABLE {G}C_ARTICLE_IST TO ROLE DATA_PLATFORM_ADMIN")
    log(f"OK {G}C_ARTICLE_IST: {n} lines, {q} pcs (from {len(pairs)} candidate pairs)")


if __name__ == "__main__":
    c = connect().cursor()
    c.execute("USE SCHEMA V2RETAIL.GOLD")
    c.execute("USE ROLE PROGRAMMER_DEV_ROLE")
    build(c)
