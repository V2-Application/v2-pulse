create or replace task V2RETAIL.SILVER.TASK_CARRY_BAG_CONS
  warehouse = SHARED_XS_WH
  schedule = 'USING CRON 15 10,16 * * * Asia/Kolkata'
  comment = 'V2Pulse Carry Bag Consumption: rebuild SILVER.CARRY_BAG_CONS_LINE from BRONZE.MATDOC (MATDOC lands ~09:15 IST)'
as
  call V2RETAIL.SILVER.SP_CARRY_BAG_CONS_BUILD()
