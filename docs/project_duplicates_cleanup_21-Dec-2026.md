# Project duplicate reports on V2Pulse: cleanup plan (21-Dec-2026)

**Status: PREPARED, NOT APPLIED.** Waiting for approval.

## What is wrong
The same Project Excel file reaches V2Pulse up to four times:
1. **Portal upload** (`prju-*`): uploaded once in the NSO portal on 16–20 Nov 2026 and never again.
2. **Built 12-Nov** (`prj-*` / `pln-*`): reads the main share file and is rebuilt every evening.
3. **Auto-filed share copy** (`prja-*` / `plna-*`): one per copy of the file found anywhere on the share, including personal, SOP, zone and old-month folders.

Users see 2–3 copies of a report under the same name. In two cases (PROJECT MOTHER DASHBOARD, NT ORDER DASHBOARD) the **current** copy isn't in any folder at all.

## How the changes are made
- **Hide** = set the report's status to `deprecated` in V2Pulse admin. Nobody except admins sees it any more, nothing is deleted, and the folder entry stays. **Undo:** set the status back to `live`.
- **Place** = add the report to a Project folder. **Undo:** remove that folder entry.
- Totals: **56 reports hidden, 17 placed** (14 + 3 for the Resolution Tracker decision below). Nothing changes in Snowflake or on the share.
- Nothing resets these changes: the auto-filing job leaves existing reports alone ("admins can rename, move or retire them").

---

## 1. PROJECT MOTHER DASHBOARD
Newest: main file `02-MOTHER DASHBOARD\00-PROJECT MOTHER DASHBOARD`, saved 18-Dec, rebuilt nightly. **Currently not in any folder.**

**Place** in `PROJECT / OPERATION / REPORT FORMATS / 00-PROJECT MOTHER DASHBOARD` (9):
`prj-project-mother-dashboard-main-dashboard`, `-done`, `-summary`, `-state`, `-old`, `-sheet2`, `-sheet3`, `-sheet5`, `-vba`

**Hide** (20):
| Copy | Last updated | Codes |
|---|---|---|
| Portal upload (Harsh) | 16 / 19 Nov | `prju-project-mother-dashboard-done`, `prju-project-mother-dashboard-main-dashboard` |
| `08-SOP\ALL SOP'S` copy | 3 Apr | `prja-project-mother-dashboard-done-59b231214a`, `-main-dashboard-a0959de5bd`, `-new-stores-st-co-c89737cb34`, `-old-6c000e3792`, `-state-e312ace192`, `-sheet2-a54581944f`, `-sheet3-5f168fbab6`, `-sheet5-f4ec2b1326`, `-vba-9603002900` |
| `06-PLANNING\01-DASHBOARD` copy | 11 Nov | `prja-project-mother-dashboard-done-9475759750`, `-main-dashboard-10517c4b0e`, `-old-be5804860b`, `-state-b0b1f60f9e`, `-sheet2-34cd842802`, `-sheet3-23c3ebd517`, `-sheet5-6f885f9169`, `-summary-213873da3e`, `-vba-b662253990` |

(The SOP copy's NEW STORES ST-CODE sheet doesn't exist in the main file. It's 8 months old.)

## 2. NT ORDER DASHBOARD
Newest: `04-REPORTS\12- NT AC DG PANEL SERVO`, saved 15-Dec. Its main sheets (`pln-*`, Project Planning) **aren't in any folder**.

**Place** in `PROJECT / PLANNING / REPORT FORMATS / 04-REPORTS / 12- NT AC DG PANEL SERVO` (5):
`pln-nt-order-dashboard-updated-order-sheet`, `-summary`, `-working-sheet`, `-zoning-status`, `-sheet6`
(Already there and kept: `plna-...-opened-stores-9aea875eaf`, `plna-...-sheet1-12611a62e2`.)

**Hide** (12):
| Copy | Last updated | Codes |
|---|---|---|
| Portal upload | 16 Nov | `prju-nt-order-dashboard-updated-order-sheet`, `-summary`, `-working-sheet` |
| `03-GAP-REPORTS\JULY-26` copy | 31 Jul | `plna-nt-order-dashboard-updated-order-sheet-afbf63097f`, `-summary-2961fda82a`, `-sheet1-cd90006048`, `-sheet2-3dfbaff54b`, `-sheet3-34ece43d45`, `-working-sheet-c594eb0774` |
| Punit's personal folder `17-MY-FOLDER` | 22 Jun | `prja-nt-order-dashboard-updated-order-sheet-5a31844b5a`, `-summary-9945605ebf`, `-working-sheet-72ea2a741e` |

## 3. PROJECT TRACKER
Newest: main `13-PROJECT-TRACKER\0.1- PROJECT TRACKER`, saved 17-Dec. **Kept** (already in `OPERATION / PROJECT / 0.1- PROJECT TRACKER`): `prj-project-tracker-done-2`, `prj-project-tracker-done`, `prj-project-tracker-sheet1`, `prja-project-tracker-pending-wip-9ff7c26bba`

**Hide** (4): portal (19 Nov) `prju-project-tracker-done`, `prju-project-tracker-pending-wip`; Zone-2 Rahul `JUN-26` (16 Jun) `prja-project-tracker-all-8c47d8e671`, `prja-project-tracker-done-1528f8f4f6`

## 4. RESOLUTION TRACKER
Newest: main `15-RESOLUTION-TRACKER`, saved 7-Dec. **Kept** (in `PROJECT / Other / 15-RESOLUTION-TRACKER`): `prj-resolution-tracker-done`, `-wip`, `-nov-21`

**Hide** (7): portal (19 Nov, in `OPERATION / ISSUE TRACKER`) `prju-resolution-tracker-done`, `prju-resolution-tracker-wip`; Zone-1 Aatish (23 Feb) `prja-resolution-tracker-done-ba0e738192`, `-wip-abd6904d09`, `-nov-21-c2332f4b9a`; Zone-2 Rahul `JUNE-26` (16 Jun) `prja-resolution-tracker-wip-088441f596`, `-nov-21-a553113add`

> **Decision:** the portal copies are the ones in `OPERATION / ISSUE TRACKER`. Once they're hidden, that folder has no Resolution Tracker. This plan also places the 3 kept reports in `OPERATION / ISSUE TRACKER` (3 placements, included in the 17).

Not touched: `RESOLUTION TRACKER - Sheet1` of Zone-6 Adarsh and Zone-7 Aayush. Those are their own trackers, not copies.

## 5. CAPITALISATION TRACKER
Newest: `04-REPORTS\03 - CAPITALISATION`, saved 16-Dec. **Kept:** `prja-capitalisation-tracker-summary-ddddb60e5f`, `prja-capitalisation-tracker-sheet1-5fbac00b7f`

**Hide** (4): portal (16 Nov) `prju-capitalisation-tracker-summary`, `prju-capitalisation-tracker-sheet1`; Zone-1 Aatish (21 Feb) `prja-capitalisation-tracker-summary-2b2c3624f4`, `prja-capitalisation-tracker-sheet1-87db747051`

## 6. VENDOR ADVANCE
Newest: share `02 - PO & PAYMENT`, saved 18-Dec. **Kept:** `prja-vendor-advance-bill-given-to-ac-959a3fed6e`, `prja-vendor-advance-vendor-advance-0632ab7003`

**Hide** (2): portal (20 Nov) `prju-vendor-advance-bill-given-to-account`, `prju-vendor-advance-vendor-advance`

## 7. ELECTRICITY CONN. GAP REPORT
Newest: share `03-GAP-REPORTS\04-ELECTRICITY CONN. GAP REPORT`, saved 15-Dec. **Kept:** `prja-electricity-conn-gap-repor-done-f8e568e1ec`, `prja-electricity-conn-gap-repor-pending-0e2092c076`

**Hide** (3): portal (16 Nov) `prju-electricity-conn-gap-report-pending`, plus 2 unplaced portal reports `prju-electricity-conn-master-done`, `prju-electricity-conn-master-pending`

## 8. GAP REPORT (Zone-1 / Zone-2 copies)
Both zone files were last saved 11-May and have identical rows. The live report is **PROJECT PENDING GAP REPORT** (`prj-project-pending-gap-report-*`, rebuilt nightly, kept).

**Hide** (4): `prja-gap-report-done-016b1cfa08`, `prja-gap-report-pending-2363e49806` (Zone-1 Aatish); `prja-gap-report-done-9a8afa8995`, `prja-gap-report-pending-04e6736a33` (Zone-2 Rahul)

---

## Not in this plan (follow-up)
- **Stop new duplicates:** the share copier and the auto-filing job should skip `17-MY-FOLDER`, `08-SOP`, month folders (`JUN-26`, `JULY-26`, ...) and zone copies of central files. Otherwise new copies appear as people save files there.
- **NT ORDER** is a Project Planning file shown in the Project tree. The Planning owner should agree to item 2's hide list.

## How "newest" was decided
- Share copies: the date the file was last saved on the share (copier log `BRONZE.DEPT_DASHBOARD_FILES`).
- Portal copies: the upload date (`SILVER.VW_RTG_UPLOAD_LIST`).
- `prj-*` / `pln-*`: the Snowflake auto job marks each sheet of the main files as already "covered" by these reports (`PULSE.SHARE_AUTO_SHEET`), and their tables were rebuilt on 20-Dec.
