alter table V2RETAIL.PULSE.CEO_CKPT_CELL add column if not exists ST_GRP varchar default 'ALL';
alter table V2RETAIL.PULSE.CEO_CKPT_DRILL add column if not exists ST_GRP varchar default 'ALL';
