-- Finance Hub carry bag snapshot tables (BRONZE). As live in Snowflake on 02-Dec-2026 (GET_DDL).
-- FH_CARRY_BAG_LINES is filled once by the snapshot load (see README.md); FH_CARRY_BAG_ARTICLE by 02_articles.sql.
create table if not exists V2RETAIL.BRONZE.FH_CARRY_BAG_LINES (
	BIZ_DATE DATE,
	STORE VARCHAR(10),
	ARTICLE VARCHAR(20),
	ISSUED_POS NUMBER(14,3),
	POSTED_NOW NUMBER(14,3),
	ALREADY_POSTED NUMBER(14,3),
	NOT_POSTED NUMBER(14,3),
	STATUS VARCHAR(30),
	LAST_RUN_IST TIMESTAMP_NTZ(9),
	SNAPSHOT_AT TIMESTAMP_NTZ(9)
) COMMENT='ONE-TIME SNAPSHOT (not refreshed automatically) of Finance Hub (Supabase FinanceHUB) public.carry_bag_post_lines: env prod, testrun false, latest line per store+day+article. Read-only copy taken 02-Dec-2026 10:50 IST (piyush via Claude). ISSUED_POS = free bags given at POS (demand), POSTED = POSTED_NOW + ALREADY_POSTED (SAP consumption), NOT_POSTED = short.';

create table if not exists V2RETAIL.BRONZE.FH_CARRY_BAG_ARTICLE (
	ARTICLE VARCHAR(20),
	ART_DESC VARCHAR(200)
) COMMENT='Carry bag article descriptions from Finance Hub carry_bag_post_lines.maktx (snapshot 02-Dec-2026).';
