HUB PRD DAILY DUMP - install on 192.168.151.27 (DataCenter.v2rd.com)

What it does: every day at 06:00 it writes ALL-HUB-PRD-HU-ART-REPORT-<date>.xlsx to
\\file\01-CENTRAL- REPORTS\01-DAILY\10-STOCK_SUMMARY\01-MR-ST-MJ-VERTICAL-RPT\01-HUB-PRD
from Snowflake table V2RETAIL.GOLD.HUB_PRD_HU_ART_DAILY. That table is refreshed at 05:45 IST
by the Snowflake task GOLD.TASK_HUB_PRD_HU_ART_DAILY.

Steps:
1. Copy this folder to the server, e.g. D:\Automation\HUB-PRD\
2. Python 3.10+ must be installed on the server.
3. Fill config.json (account, user, role, warehouse) and put the Snowflake private key in keys\rsa_key.p8.
   Use a service user rather than a personal login. It needs only SELECT on GOLD.HUB_PRD_HU_ART_DAILY.
4. Open PowerShell as admin in the folder:   .\install_task.ps1 -RunAs V2RD\<service-account>
   (that account must be able to write to the \\file folder)
5. Test now:  Start-ScheduledTask -TaskName HUB-PRD-DAILY-DUMP   then check hub_prd_dump.log and the share.

One run takes about 3-4 minutes and the file is about 110 MB.
