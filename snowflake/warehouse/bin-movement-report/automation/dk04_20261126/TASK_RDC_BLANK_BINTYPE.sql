create or replace task TASK_RDC_BLANK_BINTYPE
	warehouse=COMPUTE_WH
	schedule='USING CRON 0 6 * * * Asia/Kolkata'
	COMMENT='RDC blank bin type tab (Pulse dashboard 52bab60b) - daily 06:00 IST'
	as call V2RETAIL.GOLD.SP_RDC_BLANK_BINTYPE();