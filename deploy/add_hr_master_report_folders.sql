-- Run in PostgreSQL (the V2Pulse database), NOT in Snowflake.
-- Reports > Retail Support > DEPT STRUCTURE > <department>: one folder for each HR MASTER (/hr-master) subject that has more than one report,
-- with that subject's reports only (31-Dec-2026, V64150: "for hyperlink more than one open the folder"; "that report folder"). Subjects with
-- the same reports share one folder. 63 folders, 129 entries. Only adds: the reports also stay where they are and keep their audience.
-- The reports in "own" are filed by their packs at every start, which drop any other report entry in this tree (sopchk.Pack exclusive,
-- rs_oneliners): they go in as links to the same page, and a folder with a restricted one gets that report's roles, as a link has none.
-- hrmaster.py links HL (n) to these folders. Running it again adds nothing.
create temp table want (f int, n int, dept text, name text, ref text) on commit drop;
insert into want values
  (1, 1, '06-RETAIL FINANCE', 'FBCJ ENTRY PENDING', 'fbcj-entry-gap'),
  (1, 2, '06-RETAIL FINANCE', 'FBCJ ENTRY PENDING', 'fbcj-entry-gap-one-liner'),
  (2, 3, '06-RETAIL FINANCE', 'DIESEL CONSP TRACKER', '/masters/view/admin-dg-daily-detail'),
  (2, 4, '06-RETAIL FINANCE', 'DIESEL CONSP TRACKER', '/masters/view/admin-dg-gap-avg-consumption'),
  (3, 5, '06-RETAIL FINANCE', 'MOP RECONCILIATION', '/reports/dynamic/bd429392-d7f3-40de-92f2-c6670dd1de68'),
  (3, 6, '06-RETAIL FINANCE', 'MOP RECONCILIATION', '/reports/dynamic/9d6425a2-8e50-4870-9bcb-faa917464c83'),
  (4, 7, '06-RETAIL FINANCE', 'SAP VS RXL (AXEPTA) RECO', '/reports/dynamic/e58f4eb1-9083-4333-abb2-95d75ed8d4ef'),
  (4, 8, '06-RETAIL FINANCE', 'SAP VS RXL (AXEPTA) RECO', '/reports/dynamic/06a53ea8-feb9-4627-8bcd-e2d26474ce08'),
  (5, 9, '06-RETAIL FINANCE', 'ANNUAL GL WISE PLAN', '/masters/view/pln-gl-wise-master'),
  (5, 10, '06-RETAIL FINANCE', 'ANNUAL GL WISE PLAN', '/masters/view/pln-gl-wise-summary'),
  (6, 11, '06-RETAIL FINANCE', 'SCRAP SALE ON SALE VALUE', 'audit-scrap-sale-summary'),
  (6, 12, '06-RETAIL FINANCE', 'SCRAP SALE ON SALE VALUE', '/reports/dynamic/8f65be1d-a073-48f4-b33e-a7498b7a18af'),
  (7, 13, '06-RETAIL FINANCE', 'MANPOWER COST GAP REPORT', 'mancost-oneliner'),
  (7, 14, '06-RETAIL FINANCE', 'MANPOWER COST GAP REPORT', 'mancost-dashboard'),
  (8, 15, '03-RETAIL HR', 'SEAT BGT VS ACT MANPOWER', '/masters/view/hr-seat-bgt-vs-act'),
  (8, 16, '03-RETAIL HR', 'SEAT BGT VS ACT MANPOWER', 'hr-seat-bgt-vs-act-one-liner'),
  (9, 17, '03-RETAIL HR', 'INTERVIEW PENDING REPORT', 'itrk-pending'),
  (9, 18, '03-RETAIL HR', 'INTERVIEW PENDING REPORT', 'itrk-summary'),
  (10, 19, '03-RETAIL HR', 'INTERVIEW ACTIVITY COMPANY WISE REPORT', 'itrk-gap-comp-det'),
  (10, 20, '03-RETAIL HR', 'INTERVIEW ACTIVITY COMPANY WISE REPORT', 'itrk-gap-comp'),
  (11, 21, '03-RETAIL HR', 'SALARY NEGOTIATION REPORT', 'hr-salary-negotiation'),
  (11, 22, '03-RETAIL HR', 'SALARY NEGOTIATION REPORT', 'hr-salary-negotiation-one-liner'),
  (12, 23, '03-RETAIL HR', 'DOCUMENT COLLECTION OF SM-ASM', 'docgx-summary'),
  (12, 24, '03-RETAIL HR', 'DOCUMENT COLLECTION OF SM-ASM', 'docgx-summary-one-liner'),
  (13, 25, '03-RETAIL HR', 'BGV STATUS COMPLAINCE REPORT', 'bgvx-summary'),
  (13, 26, '03-RETAIL HR', 'BGV STATUS COMPLAINCE REPORT', 'bgvx-summary-one-liner'),
  (14, 27, '03-RETAIL HR', 'OFFERED SALARY STRUCTURE ATR', 'hr-offered-salary-gap'),
  (14, 28, '03-RETAIL HR', 'OFFERED SALARY STRUCTURE ATR', 'hr-offered-salary-gap-one-liner'),
  (15, 29, '03-RETAIL HR', 'OFFER LETTER ISSUANCE REPORT', 'hr-offer-letter-gap'),
  (15, 30, '03-RETAIL HR', 'OFFER LETTER ISSUANCE REPORT', 'hr-offer-letter-gap-one-liner'),
  (16, 31, '03-RETAIL HR', 'OFFER LETTER TAT REPORT', 'hr-offer-letter-tat'),
  (16, 32, '03-RETAIL HR', 'OFFER LETTER TAT REPORT', 'hr-offer-letter-tat-one-liner'),
  (17, 33, '03-RETAIL HR', 'OFFER LETTER ACCEPTAINCE REPORT', 'hr-offer-acceptance'),
  (17, 34, '03-RETAIL HR', 'OFFER LETTER ACCEPTAINCE REPORT', 'hr-offer-acceptance-one-liner'),
  (18, 35, '03-RETAIL HR', 'OFFER TO JOINING REPORT', 'hr-offer-not-join'),
  (18, 36, '03-RETAIL HR', 'OFFER TO JOINING REPORT', 'hr-offer-not-join-one-liner'),
  (19, 37, '03-RETAIL HR', 'BGV BGT VS ACT REPORT REVIEW', 'hr-bgv-gap'),
  (19, 38, '03-RETAIL HR', 'BGV BGT VS ACT REPORT REVIEW', 'hr-bgv-gap-one-liner'),
  (20, 39, '03-RETAIL HR', 'SM-ASM E-CODE RELEASED', 'hr-smasm-gap'),
  (20, 40, '03-RETAIL HR', 'SM-ASM E-CODE RELEASED', 'hr-smasm-gap-one-liner'),
  (21, 41, '03-RETAIL HR', 'ATTRITION TREND REPORT', 'hr-att-tracker-dash'),
  (21, 42, '03-RETAIL HR', 'ATTRITION TREND REPORT', 'hr-att-store-rpt'),
  (22, 43, '03-RETAIL HR', 'GEO FACING /ATTENDANCE REPORT REVIEW', '/masters/view/hr-geo-attendance'),
  (22, 44, '03-RETAIL HR', 'GEO FACING /ATTENDANCE REPORT REVIEW', 'hr-geo-attendance-one-liner'),
  (23, 45, '03-RETAIL HR', 'ISSUE TRACKER COMPLAINCE', 'hr-issue-tracker-rpt'),
  (23, 46, '03-RETAIL HR', 'ISSUE TRACKER COMPLAINCE', 'hr-issue-tracker-dash'),
  (24, 47, '03-RETAIL HR', 'EMP-WISE-ABSCONING REPORT', 'HR-LOC-EMP-ABSCONDING-GAP-RPT'),
  (24, 48, '03-RETAIL HR', 'EMP-WISE-ABSCONING REPORT', 'HR-LOC-EMP-ABSCONDING-GAP-DASH'),
  (25, 49, '03-RETAIL HR', 'BGT VS ACT - EXCESS SALARY DEG WISE GAP REPORT', 'HR-SAL-BGT-RPT'),
  (25, 50, '03-RETAIL HR', 'BGT VS ACT - EXCESS SALARY DEG WISE GAP REPORT', 'HR-SAL-BGT-DASH'),
  (26, 51, '03-RETAIL HR', 'MANAGEMENT BGT VS ACT GAP REPORT', '/masters/view/hr-mngmt-gap-report'),
  (26, 52, '03-RETAIL HR', 'MANAGEMENT BGT VS ACT GAP REPORT', 'hr-mngmt-gap-report-one-liner'),
  (27, 53, '03-RETAIL HR', 'BGV LOCAL STAFF JOINNG APPROVAL PENDING GAP REPORT', '/masters/view/hr-local-staff-bgv-gap-report'),
  (27, 54, '03-RETAIL HR', 'BGV LOCAL STAFF JOINNG APPROVAL PENDING GAP REPORT', 'hr-local-staff-bgv-gap-report-one-liner'),
  (28, 55, '03-RETAIL HR', 'NON_MNGMT_GAP_REPORT', '/masters/view/hr-non-mngmt-gap-report'),
  (28, 56, '03-RETAIL HR', 'NON_MNGMT_GAP_REPORT', 'hr-non-mngmt-gap-report-one-liner'),
  (29, 57, '03-RETAIL HR', 'NAPS BGT VS ACT GAP REPORT', '/masters/view/hr-naps-bgt-vs-act'),
  (29, 58, '03-RETAIL HR', 'NAPS BGT VS ACT GAP REPORT', 'hr-naps-bgt-vs-act-one-liner'),
  (30, 59, '03-RETAIL HR', 'BASED LOCATION VS PUNCH LOCATION', '/masters/view/hr-punch-location-gap'),
  (30, 60, '03-RETAIL HR', 'BASED LOCATION VS PUNCH LOCATION', 'hr-punch-location-gap-one-liner'),
  (31, 61, '07-RETAIL ADMIN', 'UPS NOT WORKING', '/masters/view/admin-online-ups-nw-gap-wip-pending'),
  (31, 62, '07-RETAIL ADMIN', 'UPS NOT WORKING', '/masters/view/admin-online-ups-nw-gap-done'),
  (32, 63, '07-RETAIL ADMIN', 'CCTV NOT WORKING PAN INDIA', 'cctvx-summary'),
  (32, 64, '07-RETAIL ADMIN', 'CCTV NOT WORKING PAN INDIA', 'cctvx-loc'),
  (32, 65, '07-RETAIL ADMIN', 'CCTV NOT WORKING PAN INDIA', '/masters/view/admin-cctv-gap-wip-pending'),
  (33, 66, '07-RETAIL ADMIN', 'DG RUNNING CONSUMPTION REPORT', '/masters/view/admin-daily-dg-running-gap-summary'),
  (33, 67, '07-RETAIL ADMIN', 'DG RUNNING CONSUMPTION REPORT', '/masters/view/admin-dg-gap-avg-consumption'),
  (34, 68, '07-RETAIL ADMIN', 'ELECTRICITY BILL PARAMETERS WISE REPORT', '/masters/view/admin-elec-bill-detail'),
  (34, 69, '07-RETAIL ADMIN', 'ELECTRICITY BILL PARAMETERS WISE REPORT', '/reports/dynamic/79067d43-c86b-4722-9468-d03758484d7b'),
  (35, 70, '07-RETAIL ADMIN', 'DG NOT WORKING PAN INDIA', '/reports/dynamic/871c50b8-9ff0-55c1-a1e7-db24601c74f3'),
  (35, 71, '07-RETAIL ADMIN', 'DG NOT WORKING PAN INDIA', '/masters/view/admin-dg-issue-gap-wip-pend'),
  (35, 72, '07-RETAIL ADMIN', 'DG NOT WORKING PAN INDIA', '/masters/view/admin-dg-issue-gap-done'),
  (36, 73, '07-RETAIL ADMIN', 'SENSORMATIC NOT WORKING', '/reports/dynamic/e5411439-3d7e-5099-bc11-c2d4f9a87c43'),
  (36, 74, '07-RETAIL ADMIN', 'SENSORMATIC NOT WORKING', '/masters/view/lp-sensormatic_working_or_not_working_master'),
  (37, 75, '07-RETAIL ADMIN', 'RO NOT WORKING PAN INDIA', '/masters/view/admin-ro-nw-gap-wip-pending'),
  (37, 76, '07-RETAIL ADMIN', 'RO NOT WORKING PAN INDIA', '/masters/view/admin-ro-nw-gap-done'),
  (38, 77, '07-RETAIL ADMIN', 'AIR CURTAIN', '/masters/view/admin-air-curtain-nw-gap-wip-pending'),
  (38, 78, '07-RETAIL ADMIN', 'AIR CURTAIN', '/masters/view/admin-air-curtain-nw-gap-done'),
  (39, 79, '07-RETAIL ADMIN', 'PMS EXECUTION REPORT', '/masters/view/admin-pms-report-nov-26-report'),
  (39, 80, '07-RETAIL ADMIN', 'PMS EXECUTION REPORT', '/masters/view/admin-pms-report-nov-26-dash'),
  (40, 81, '07-RETAIL ADMIN', 'LDD TRACKER', '/reports/dynamic/997be60b-4095-517c-b307-7e5c677cc8b6'),
  (40, 82, '07-RETAIL ADMIN', 'LDD TRACKER', '/reports/dynamic/ae82434f-1e9d-56d6-8408-834f5e10e661'),
  (41, 83, '07-RETAIL ADMIN', 'LEASE AGREEMENT TRACKER', '/reports/dynamic/8c940269-00d5-5534-a7d6-0f8abbccf301'),
  (41, 84, '07-RETAIL ADMIN', 'LEASE AGREEMENT TRACKER', '/reports/dynamic/0fd38d52-38d1-5a4d-af44-b4b199f0d6d5'),
  (42, 85, '02-RETAIL PLANNING - TURNAROUND', 'DISPLAY BGT VS ACT DENSITY', 'alc-sm02'),
  (42, 86, '02-RETAIL PLANNING - TURNAROUND', 'DISPLAY BGT VS ACT DENSITY', 'alc-sm02-dash'),
  (43, 87, '02-RETAIL PLANNING - TURNAROUND', 'DIV WISE SPACE VS SALE CONTRIBUTION', 'div-ssn-space-sale-gap'),
  (43, 88, '02-RETAIL PLANNING - TURNAROUND', 'DIV WISE SPACE VS SALE CONTRIBUTION', 'div-ssn-space-sale-gap-one-liner'),
  (44, 89, '02-RETAIL PLANNING - TURNAROUND', 'SSN WISE SPACE VS SALE CONTRIBUTION', 'ssn-div-space-sale-gap'),
  (44, 90, '02-RETAIL PLANNING - TURNAROUND', 'SSN WISE SPACE VS SALE CONTRIBUTION', 'ssn-div-space-sale-gap-one-liner'),
  (45, 91, '10-RETAIL ALLOCATION', 'DIV WISE ALC', 'alc-mrst-div-summary'),
  (45, 92, '10-RETAIL ALLOCATION', 'DIV WISE ALC', 'alc-div-ssn-dash'),
  (46, 93, '10-RETAIL ALLOCATION', 'ALLOCATION GONDOLA PLAN VA INSTALLED GONDOLA', 'iga-st'),
  (46, 94, '10-RETAIL ALLOCATION', 'ALLOCATION GONDOLA PLAN VA INSTALLED GONDOLA', 'alc-st02'),
  (47, 95, '10-RETAIL ALLOCATION', 'MAJ CAT SH-EXCESS', 'CO_EXCESS_MAJCAT'),
  (47, 96, '10-RETAIL ALLOCATION', 'MAJ CAT SH-EXCESS', 'CO_EXCESS_MAJCAT_DASHBOARD'),
  (48, 97, '10-RETAIL ALLOCATION', 'OPTION SHRT', 'alc-st-mj-option-gap-rpt'),
  (48, 98, '10-RETAIL ALLOCATION', 'OPTION SHRT', 'alc-co-mj-option-gap-rpt'),
  (49, 99, '10-RETAIL ALLOCATION', 'INSTALED FIXTURE VS BGT FIX', 'fixbgt-oneliner'),
  (49, 100, '10-RETAIL ALLOCATION', 'INSTALED FIXTURE VS BGT FIX', 'fixbgt-flr-subdiv'),
  (50, 101, '10-RETAIL ALLOCATION', 'ALLOACTION VS DO REVIEW', '/masters/view/scm-alc-do-detail-gap'),
  (50, 102, '10-RETAIL ALLOCATION', 'ALLOACTION VS DO REVIEW', 'SCM_ALC_DO_DETAIL_GAP_DASHBOARD'),
  (51, 103, '10-RETAIL ALLOCATION', 'ART TO BE KILLED', 'MDM_APP_ART_ARCHIVE'),
  (51, 104, '10-RETAIL ALLOCATION', 'ART TO BE KILLED', 'MDM_APP_ART_ARCHIVE_ONE_LINER'),
  (52, 105, '10-RETAIL ALLOCATION', 'VV ARTICLE GAP REPORT WORKING & ATR', 'vvx-st'),
  (52, 106, '10-RETAIL ALLOCATION', 'VV ARTICLE GAP REPORT WORKING & ATR', 'MDM_POG_VV_ART'),
  (53, 107, '10-RETAIL ALLOCATION', 'VV MAJ CAT GAP REPORT', 'vvm-st'),
  (53, 108, '10-RETAIL ALLOCATION', 'VV MAJ CAT GAP REPORT', 'vvm-gap-summary'),
  (54, 109, '09-RETAIL INVENTORY', 'HIGH AGING PRD REPORT', 'WM_STORE_PRD_0005_DASHBOARD'),
  (54, 110, '09-RETAIL INVENTORY', 'HIGH AGING PRD REPORT', 'WM_STORE_PRD_0005_HU'),
  (55, 111, '11-RETAIL MARKETING', 'CUSTOMER LOYALTY PROGRAM', '/reports/dynamic/4502d1f1-90ce-4fde-8508-a8b326ec692b'),
  (55, 112, '11-RETAIL MARKETING', 'CUSTOMER LOYALTY PROGRAM', '/reports/dynamic/289e47fa-4e33-485a-9d8a-923c734a3fd6'),
  (56, 113, '08-RETAIL I.T', 'EXCESS MNPR REPORT', 'hr-sgap-shex-rpt'),
  (56, 114, '08-RETAIL I.T', 'EXCESS MNPR REPORT', 'hr-sgap-shex-dash'),
  (57, 115, '08-RETAIL I.T', 'ST MNGMNT - BGT VS ACT', '/masters/view/hr-mngmt-gap-report'),
  (57, 116, '08-RETAIL I.T', 'ST MNGMNT - BGT VS ACT', 'hr-mngmt-gap-report-one-liner'),
  (58, 117, '08-RETAIL I.T', 'NEW UPCOMING STORES MNPR FITMENT', 'hr-sgap-upc-rpt'),
  (58, 118, '08-RETAIL I.T', 'NEW UPCOMING STORES MNPR FITMENT', 'hr-sgap-upc-dash'),
  (58, 119, '08-RETAIL I.T', 'NEW UPCOMING STORES MNPR FITMENT', '/masters/view/nsou-upcoming-store-manpower-gap'),
  (59, 120, '12-RETAIL LOGISTICS', 'DC TO HUB-HU DIS VS GRC( GREATER THAN 2 DAYS AGEING)', 'WM_RDC_INV_HUB_DASHBOARD'),
  (59, 121, '12-RETAIL LOGISTICS', 'DC TO HUB-HU DIS VS GRC( GREATER THAN 2 DAYS AGEING)', 'WM_RDC_INV_HUB_HU'),
  (60, 122, '12-RETAIL LOGISTICS', 'HIGH AGEING PRD HU IN HUB( GREATER THAN 3 DAYS AGEING)', 'hub-cs-pend-dash'),
  (60, 123, '12-RETAIL LOGISTICS', 'HIGH AGEING PRD HU IN HUB( GREATER THAN 3 DAYS AGEING)', 'WM_HUB_PRD_DASHBOARD'),
  (61, 124, '12-RETAIL LOGISTICS', 'L ARTICLE PICKLIST STOCK TAGGING', 'lart-store'),
  (61, 125, '12-RETAIL LOGISTICS', 'L ARTICLE PICKLIST STOCK TAGGING', 'lart-gap-store'),
  (62, 126, '12-RETAIL LOGISTICS', '0002 FA (SHORT & EXCESS)', 'pln-fa-gap'),
  (62, 127, '12-RETAIL LOGISTICS', '0002 FA (SHORT & EXCESS)', 'pln-fa-gap-1l'),
  (63, 128, '03-RETAIL HR', 'GENDER GAP REPORT', 'hr-gender-ratio-tree'),
  (63, 129, '03-RETAIL HR', 'GENDER GAP REPORT', 'hr-gender-ratio-tree-one-liner');

create temp table own on commit drop as
select r.code, r.name, r.url, r.audience_roles from rpt.report r where r.kind = 'link' and r.code in ('itrk-pending', 'itrk-summary', 'itrk-gap-comp-det',
  'itrk-gap-comp', 'docgx-summary', 'bgvx-summary', 'hr-salary-negotiation', 'hr-offered-salary-gap', 'hr-offer-letter-gap', 'hr-offer-letter-tat',
  'hr-offer-acceptance', 'hr-offer-not-join');

insert into nav.folder (id, section, tree, parent_id, name, description, path, sort_order)
select v.id, 'reports', d.tree, d.id, v.name, '', d.path || v.id || '/', 1000 + v.f * 10
  from (select distinct f, dept, name, ('31122026-0000-4000-8000-' || lpad(f::text, 12, '0'))::uuid id from want) v
  join nav.folder a on a.tree = 'custom:retailsupport' and a.section = 'reports' and a.parent_id is null and a.name = 'DEPT STRUCTURE' and not a.is_archived
  join nav.folder d on d.parent_id = a.id and d.name = v.dept and not d.is_archived
 where not exists (select 1 from nav.folder x where x.id = v.id or (x.parent_id = d.id and lower(x.name) = lower(v.name) and not x.is_archived));

insert into nav.item (id, folder_id, kind, report_id, master_id, url, title, sort_order)
select ('31122026-0000-4000-9000-' || lpad(w.n::text, 12, '0'))::uuid, t.id, case when o.code is null then s.kind else 'link' end,
       case when o.code is null then s.report_id end, s.master_id, coalesce(o.url, s.url), coalesce(o.name, s.title), w.n * 10
  from want w
  join nav.folder t on t.id = ('31122026-0000-4000-8000-' || lpad(w.f::text, 12, '0'))::uuid
  join nav.folder d on d.id = t.parent_id
  cross join lateral (
    select i.* from nav.item i join nav.folder g on g.id = i.folder_id and not g.is_archived and g.path like d.path || '%'
      left join rpt.report r on r.id = i.report_id left join mst.master m on m.id = i.master_id
     where w.ref in (r.code, '/masters/view/' || m.code, replace(split_part(i.url, '?', 1), 'https://v2pulse.v2retail.com', ''))
     order by length(g.path), i.sort_order limit 1) s
  left join own o on o.code = w.ref
 where not exists (select 1 from nav.item x where x.id = ('31122026-0000-4000-9000-' || lpad(w.n::text, 12, '0'))::uuid);

update nav.folder t set audience_roles = o.audience_roles
  from want w join own o on o.code = w.ref and cardinality(o.audience_roles) > 0
 where t.id = ('31122026-0000-4000-8000-' || lpad(w.f::text, 12, '0'))::uuid and t.audience_roles is distinct from o.audience_roles;

-- Undo (removes only these folders and their entries; the reports stay in the department folders):
-- delete from nav.folder where id::text like '31122026-0000-4000-8000-%';
