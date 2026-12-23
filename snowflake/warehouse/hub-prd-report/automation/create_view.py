import sys, re
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
c = connect().cursor()
c.execute("show objects like 'V_HUB_PRD_HU_ART' in schema V2RETAIL.GOLD")
print("existing:", c.fetchall())
body = open("hub_prd.sql").read()
body = body.replace("(RWERKS = '@@HUB@@' OR '@@HUB@@' = 'ALL')\n    AND ", "").replace(" WHERE (RWERKS = '@@HUB@@' OR '@@HUB@@' = 'ALL'))", ")")
body = re.sub(r"\nORDER BY .*$", "", body.strip())
assert "@@" not in body, body
comment = ("Hub PRD report at HU x article grain with article hierarchy: HUs GRC'd at hub, PGI to store pending. "
           "Source BRONZE.ZWM_PRD_HUB (daily harvest of SAP ZPRD_REPORT_HUB_ART_WISE), latest PUR_DATE only. "
           "Hierarchy from SILVER.V_VAR_ARTICLE_MASTER, fallback DIM_ARTICLE_V2 + DIM_MERCH_HIERARCHY. "
           "Created 2026-10-05 for anupam.singh; same SQL as Desktop\HUB PRD REPORT\automation\hub_prd.sql.")
ddl = f"CREATE VIEW V2RETAIL.GOLD.V_HUB_PRD_HU_ART COMMENT = '{comment.replace(chr(39), chr(39)*2)}' AS\n{body}"
c.execute(ddl); print(c.fetchall())
c.execute("""select PUR_DATE, count(*), count(distinct HUB), count(distinct HUB||HU), sum(QTY), sum(VALUE), count_if(MAJ_CAT is null)
from V2RETAIL.GOLD.V_HUB_PRD_HU_ART group by 1""")
print(c.fetchall())
c.execute("select * from V2RETAIL.GOLD.V_HUB_PRD_HU_ART where HUB='DB03' limit 2")
print([d[0] for d in c.description]); print(c.fetchall())
