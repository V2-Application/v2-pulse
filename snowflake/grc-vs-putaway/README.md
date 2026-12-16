# GRC vs Putaway / RDC GRC dashboards - 14-Dec-2026

## Code (pulse/, on this branch)
| Commit | Change |
|---|---|
| 9788567 | `bi.py`: a table's sort can have `then` (extra keys for rows that tie) |
| 140a59d | `bi.py` filter op `contains`; column filter asks the server when its list is full |
| d5c15ea | Tables up to 100,000 rows (`TABLE_MAX_ROWS`, Canvas `mt`); value lists stay 5,000 |
| f579baf | Column filter search works like Excel (matches ticked, OK = ticked matches) |
| 06642f4 | Column filter lists every value of the column |

## Snowflake
- `V_WM_GRC_PUTAWAY_GRC_CRATES.sql` - every row of the dashboard table "Date wise - GRC no wise crate count"
  (S_NO = date newest first, then crate count). Used by report master `wm-grc-putaway-grc-crates`
  (catalog `WM_GRC_PUTAWAY_GRC_CRATES`, RDC-OPS > REPORTS > INBOUND > GRC vs Putaway).

## Dashboard settings (V2Pulse, saved on live - not files in this repo)
GRC vs Putaway Pending Dashboard `2d5dcb88-68b7-4289-9d78-394909d54944`:
- Day Wise (`t2`): sort grc_date desc, then grc_crates desc.
- Date wise - GRC no wise crate count (`g1`): sort grc_date desc, then crate_cnt desc; limit 100000; new title.

RDC GRC DAY WISE Dashboard `b3e9d62b-787a-4eeb-8d18-a187e085bbe7`:
- Vendor x PO (`v2`): limit 100000 (52,460 rows).

Tables ask for more than 5,000 rows only once the code above is live; until then the page asks for 5,000.

Open point: the GRC vs Putaway tabs filter `crate <= 'SB~'`, which hides SC-/IH/RE.. crates
(504 PO/GRC with pending crates only on those codes) - not changed, waiting for the user.

## 14-Dec-2026 (later): SEGMENT

- `V_ART_SEASON_LIVE` (and table `ART_SEASON_SNAP`) now carry SEGMENT from
  `V_DIM_PRODUCT_V2.SEG` (blank -> `NA`).
- `V_WM_GRC_VS_PUTAWAY_LINES_SSN` adds SEGMENT per line.
- `V_WM_PUTAWAY_PENDING_CRATES_SEG` and `V_WM_GRC_VS_PUTAWAY_PO_SEG`: the
  pending-crates and GRC-vs-putaway PO reports with a SEGMENT column (distinct
  segments of the crate/PO, comma separated). Masters
  `wm-putaway-pending-crates` and `wm-grc-vs-putaway-po` point to them.
- Dashboard 2d5dcb88: SEGMENT slicer after Season, SEGMENT column in the table
  (V2Pulse dataset/dashboard settings, already applied on live).
