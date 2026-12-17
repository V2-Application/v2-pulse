import sys
sys.path.insert(0, r"C:\Users\anupam.singh\Desktop\BIN MOVEMENT REPORT\automation")
from build_bin_art_report import connect
c = connect().cursor()
for kind, name in [("procedure", "V2RETAIL.PULSE.SP_REFRESH_MSA_DO_SCAN()"), ("procedure","V2RETAIL.PULSE.SP_MSAX_DH24_REFRESH()")]:
    try:
        c.execute(f"select get_ddl('{kind}','{name}')")
        open(name.split('.')[-1].replace('()','') + ".sql", "w", encoding="utf-8").write(c.fetchone()[0])
        print("ok", name)
    except Exception as e:
        print("fail", name, e)
c.execute("select table_type, table_name from V2RETAIL.INFORMATION_SCHEMA.TABLES where table_schema='PULSE' and table_name in ('MSA_DO_PICK','MSA_DO_SCAN_PENDING','V_WM_DO_PEND_LINES_P','V_WM_DO_PEND_LINES')")
print(c.fetchall())
c.execute("select get_ddl('view','V2RETAIL.PULSE.V_WM_DO_PEND_LINES_P')"); print(c.fetchone()[0][:3000])
