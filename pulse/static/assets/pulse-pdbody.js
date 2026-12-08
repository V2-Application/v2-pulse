/* pulse-pdbody.js - 30-Nov-2026 Pinku ("BODY FABRIC CONSUMPTION - PD": exactly Excel format, attractive UI, Excel colours).
   Only on the dynamic report 40330b25 (B&M > PRODUCT DEVELOPMENT). Static add-on, no server change, no data change.
   Colours = the Excel COMPILE SHEET OF BODY FAB CONSUMPTION (Office theme):
     headings #DDEBF7 (Blue accent 1, lighter 80%) bold Calibri, title #BDD7EE, band BODY DETAILS #92D050 (MACRO DETAILS),
     CMP COST #FFFF00, WIDTH IN INCH #F8CBAD (Orange accent 2, lighter 60%), CONSUMPTION #FFC000, SAM #92D050,
     thin grid lines, white cells, Excel "Good" / "Bad" styles for DONE / PENDING.
   Extras: filled width cells light green, empty cells blank, AVG CONS + TOTAL CMP COST highlighted, Excel-yellow row hover,
   grey S.NO row-header column like Excel's row numbers.
   03-Dec-2026 (V65022, PD update list): columns resize by dragging the heading's right edge (kept per browser, double-click
   the edge = auto width again); S.NO restarts per MAJ CAT as "1/30" (position / bodies of that MAJ CAT in the rows shown);
   DIV, SUB-DV and BODY SAP ART NO hidden; click a body row = popup with the body article, photo and every detail.
   03-Dec later: "Edit body" in the popup for the PD team (V2S192 + V2Pulse admins; /api/v1/pd-body-edits).
   07-Dec-2026 (Pinku: "same theme as the 8 T&A GAP reports" + "BODY SAP ART NO after MAJ CAT"): BODY SAP ART NO shown
   again; this report now also gets pulse-asnholdtheme.js (GRC PEND PO WISE look + toolbar). While that theme is on
   (html.ahx) this add-on leaves the look, column widths and card height to it and keeps the rest (hidden DIV / SUB-DV,
   S.NO "1/30", photos, body popup, Edit body, loading skeleton, KPI strips).
   07-Dec later (Pinku: "click a MAJ CAT row = all images of that category as a popup"): click a MAJ_CAT cell in the
   Excel view = gallery of every body of that MAJ CAT (photo + body article; no photo = grey tile); click a photo = the
   big picture with the body's details, as before. The S.NO "1/5" now counts the bodies of that MAJ CAT in the whole
   body master (was: rows loaded so far - the grid loads 200 at a time, so a body of the same MAJ CAT under another
   SUB-DV further down was missed), and each gallery tile shows the body's SUB-DV.
   08-Dec-2026 pb27 (Pinku): on BODY MASTER (EXCEL VIEW), "+ Add level" adds the field as a new column, not a drill
   level (SUB-DV, BODY STYLE, FIT, ...; see addCol). The DRILL-DOWN tab drills as before.
   Loaded from static/index.html: <script defer src="/assets/pulse-pdbody.js?v=..."></script>. Undo: remove that tag. */
(function () {
  "use strict";
  if (window.__pulsePdBody) return;
  window.__pulsePdBody = true;
  var RID = "40330b25";
  var BAND = { "BODY DETAILS": "pdb-bb", "CMP COST": "pdb-bc", "WIDTH IN INCH": "pdb-bw", "STATUS": "pdb-bs" };
  var LEFT = { "DIV": 1, "SUB-DV": 1, "MAJ_CAT": 1, "MICRO BODY DESCRIPTION": 1, "BODY STYLE": 1 };
  // 03-Dec: columns not shown (still in the row, so the popup and the photo lookup can read them)
  // 07-Dec (Pinku): BODY SAP ART NO shown again, right after MAJ_CAT
  var HIDE = { "DIV": 1, "DIVISION": 1, "SUB-DV": 1, "SUB DIV": 1, "SUB-DIV": 1, "SUB_DIVISION": 1 };
  var F = "Calibri,Carlito,'Segoe UI',Arial,sans-serif";
  var CSS =
    // 03-Dec: hidden columns, S.NO "1/30", column resize handle, clickable body rows, details in the popup
    "html.pdbody table.data.tree.pdb .pdb-hide{display:none!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-sn{font-size:0!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-sn::after{content:attr(data-mc);font-size:11px}" +
    "html.pdbody table.data.tree.pdb thead th .pdb-rz{position:absolute;top:0;right:-3px;width:7px;height:100%;cursor:col-resize;z-index:4}" +
    "html.pdbody table.data.tree.pdb thead th .pdb-rz:hover,html.pdbody table.data.tree.pdb thead th .pdb-rz.on{background:rgba(47,85,151,.35)}" +
    "html.pdbody.pdb-rzing,html.pdbody.pdb-rzing *{cursor:col-resize!important;user-select:none!important}" +
    "html.pdbody.ahx table.data.tree.pdb thead th .pdb-rz{display:none!important}" +   // 07-Dec: the theme's own resize
    "html.pdbody table.data.tree.pdb tbody tr.pdb-click td{cursor:pointer}" +
    "#pdb-pop .pdb-pbody{display:flex;gap:0;max-height:84vh}" +
    "#pdb-pop .pdb-pbody .pdb-pimg{flex:0 0 auto}" +
    "#pdb-pop .pdb-pdet{overflow:auto;max-height:84vh;min-width:260px;max-width:420px;border-left:1px solid #9DC3E6;font:11px " + F + "}" +
    "#pdb-pop .pdb-pdet table{border-collapse:collapse;width:100%}" +
    "#pdb-pop .pdb-pdet th,#pdb-pop .pdb-pdet td{border-bottom:1px solid #DDEBF7;padding:3px 8px;text-align:left;vertical-align:top}" +
    "#pdb-pop .pdb-pdet th{background:#F2F6FC;color:#1F3864;font-weight:700;white-space:nowrap}" +
    "#pdb-pop .pdb-pdet td{color:#000;word-break:break-word}" +
    "#pdb-pop .pdb-pdet tr.pdb-pba td{font-weight:800;color:#C00000;font-size:12px}" +
    // 03-Dec: Edit body (PD team)
    "#pdb-pop .pdb-phead button.pdb-ebtn{width:auto;height:26px;border-radius:6px;padding:0 10px;font:700 12px " + F + ";background:#2F5597;color:#fff;margin-left:auto}" +
    "#pdb-pop .pdb-phead button.pdb-ebtn:hover{background:#1F3864;color:#fff}" +
    "#pdb-pop .pdb-enote{background:#FFF2CC;color:#7F6000;padding:5px 8px;font-weight:600;border-bottom:1px solid #FFE699}" +
    "#pdb-pop .pdb-ef{min-width:380px;max-width:520px;display:flex;flex-direction:column}" +
    "#pdb-pop .pdb-ef table{flex:1 1 auto}" +
    "#pdb-pop .pdb-ef td.pdb-eg{background:#DDEBF7;color:#1F3864;font-weight:800;letter-spacing:.3px}" +
    "#pdb-pop .pdb-ef input{width:100%;box-sizing:border-box;height:24px;font:11px " + F + ";border:1px solid #BFBFBF;border-radius:3px;padding:0 5px}" +
    "#pdb-pop .pdb-ef input:focus{outline:2px solid #9DC3E6;border-color:#2F5597}" +
    "#pdb-pop .pdb-ef input.pdb-edited{background:#FFF2CC}" +
    "#pdb-pop .pdb-eby{color:#7F6000;font-size:10px;margin-top:1px}" +
    "#pdb-pop .pdb-erst{border:1px solid #BFBFBF;background:#fff;border-radius:4px;width:24px;height:24px;cursor:pointer;color:#C00000;font-weight:700}" +
    "#pdb-pop .pdb-ebar{position:sticky;bottom:0;display:flex;gap:8px;align-items:center;padding:6px 8px;background:#F2F6FC;border-top:1px solid #9DC3E6}" +
    "#pdb-pop .pdb-emsg{flex:1;color:#C00000;font-weight:600}" +
    "#pdb-pop .pdb-ebar button{height:26px;border-radius:5px;padding:0 12px;font:700 12px " + F + ";cursor:pointer;border:1px solid #2F5597}" +
    "#pdb-pop .pdb-ebar .pdb-esave{background:#2F5597;color:#fff}" +
    "#pdb-pop .pdb-ebar .pdb-ecan{background:#fff;color:#2F5597}" +
    "#pdb-pop .pdb-ebar button:disabled{opacity:.5;cursor:wait}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb{font-family:" + F + ";font-size:11px;border-collapse:separate;border-spacing:0;color:#000}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb th,html.pdbody:not(.ahx) table.data.tree.pdb td{border:0!important;border-right:1px solid #BFBFBF!important;border-bottom:1px solid #BFBFBF!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th{background:#DDEBF7!important;color:#000!important;font-weight:700!important;text-align:center!important;vertical-align:middle!important;white-space:normal!important;line-height:1.15;padding:3px 5px!important;font-family:" + F + "}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th *{color:#000!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead tr:last-child th{height:44px;min-width:46px;border-bottom:2px solid #8EA9DB!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead tr:first-child th{height:24px;font-size:11.5px!important;letter-spacing:.4px;border-top:1px solid #BFBFBF!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead tr:first-child th{text-align:left!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead tr:first-child th .th-btn{position:sticky;left:172px;padding:0 10px}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-bb{background:#92D050!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-bc{background:#FFFF00!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-bw{background:#F8CBAD!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-bs{background:#FFC000!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-hcmp{font-weight:400!important;background:#FFFFCC!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-hw{background:#FCE4D6!important;min-width:40px}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-havg{background:#F4B084!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-hcons{background:#FFC000!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-hsam{background:#92D050!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead th.pdb-htot{background:#FFE699!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb thead tr:first-child th:first-child,html.pdbody:not(.ahx) table.data.tree.pdb thead tr:last-child th:first-child{background:#D9D9D9!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td{background:#fff!important;color:#000!important;padding:2px 6px!important;height:21px;text-align:center!important;white-space:nowrap;font-family:" + F + "}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-l{text-align:left!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td:first-child{background:#F2F2F2!important;color:#1F3864!important;font-weight:700;text-align:left!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb.pdb-flat tbody td:first-child{color:#595959!important;font-weight:600;text-align:center!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-cmp{background:#FFFFF2!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-tot{background:#FFF2CC!important;font-weight:700}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-w{background:#E2EFDA!important;color:#375623!important;font-weight:700}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-nil{color:transparent!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-avg{background:#FCE4D6!important;font-weight:700;color:#843C0C!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-avg.pdb-nil{background:#fff!important;color:transparent!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-ok{background:#C6EFCE!important;color:#006100!important;font-weight:700}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-bad{background:#FFC7CE!important;color:#9C0006!important;font-weight:700}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td.pdb-desc{max-width:340px;overflow:hidden;text-overflow:ellipsis}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:hover td{background:#FFF2CC!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:hover td.pdb-ok,html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:hover td.pdb-bad{filter:brightness(.97)}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:first-child td{background:#DDEBF7!important;font-weight:700;border-bottom:2px solid #8EA9DB!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:first-child td.pdb-nil,html.pdbody:not(.ahx) table.data.tree.pdb tbody tr:first-child td.pdb-w{background:#DDEBF7!important;color:#000!important}" +
    "html.pdbody:not(.ahx) table.data.tree.pdb tbody td a{color:#0563C1!important;text-decoration:underline}" +
    // PIC column: small photo, click = popup
    "html.pdbody table.data.tree.pdb tbody td.pdb-pic{padding:2px!important;overflow:visible}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-pic > :not(img){display:none!important}" +
    // never the "View" button in PIC; a shimmer box until the photo arrives
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc > button{display:none!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc{font-size:0!important;color:transparent!important}" +  // pb14: never show the photo path text, only the picture
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc.pdb-wait{padding:2px!important}" +
    // 07-Dec: pulse-pdpicup.js's upload button - under the sticky headings / Total row; its "Upload" replaces the "No photo" box
    "html.pdbody table.data.tree.pdb tbody td span.pdpu{z-index:0!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc.pdb-nopic:has(span.pdpu.none)::after{display:none}" +
    // 07-Dec (Pinku: "fix upload small icon"): change-photo = 18 px blue badge with an upload icon on the photo's
    // bottom-right corner (stronger on row hover); no photo = one tidy "Upload" pill with the same icon
    // pb25: badge fully inside the photo's bottom-right corner (photo 34 px, centred), drawn over the photo - the photo is
    // not positioned here, so it can never cover the badge whichever add-on drew last
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c img.pdb-th,html.pdbody table.data.tree.pdb tbody td.pdpu-c img.pdpu-th{position:static!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu:not(.none){position:absolute;left:calc(50% + 0px);right:auto;top:calc(50% + 0px);bottom:auto;line-height:0}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu:not(.none) button{width:16px;height:16px;border-radius:50%;border:1.5px solid #fff;background:#1F5FBF url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 16V5M7 10l5-5 5 5M5 19h14'/%3E%3C/svg%3E\") center/10px no-repeat;font-size:0!important;color:transparent;box-shadow:0 1px 4px rgba(15,23,42,.45);opacity:.9;box-sizing:border-box;display:block;transition:opacity .12s,transform .12s}" +
    "html.pdbody table.data.tree.pdb tbody tr:hover td.pdpu-c span.pdpu:not(.none) button{opacity:1}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu:not(.none) button:hover{transform:scale(1.15);background-color:#1F3864}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu.none button{display:inline-flex;align-items:center;gap:4px;height:22px;padding:0 8px 0 22px;border-radius:11px;border:1px solid #1F5FBF;background:#EEF4FD url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%231F5FBF' stroke-width='2.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M12 16V5M7 10l5-5 5 5M5 19h14'/%3E%3C/svg%3E\") 7px center/11px no-repeat;color:#1F5FBF;font:700 11px/20px Calibri,Carlito,'Segoe UI',sans-serif!important;opacity:1;box-shadow:none}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu.none button{font-size:0!important}html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu.none button::after{content:'Upload';font:700 11px/20px Calibri,Carlito,'Segoe UI',sans-serif}" +
    "html.pdbody table.data.tree.pdb tbody td.pdpu-c span.pdpu.none button:hover{background-color:#DCE8F8}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc.pdb-nopic::after{content:'No photo';display:flex;align-items:center;justify-content:center;margin:0 auto;width:34px;height:34px;border-radius:4px;border:1px dashed #cbd5e1;background:#F8FAFC;color:#94a3b8;font:600 8px/1.05 Calibri,Carlito,Arial,sans-serif;text-align:center}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-picc.pdb-wait::after{content:'';display:block;margin:0 auto;width:34px;height:34px;border-radius:4px;background:linear-gradient(90deg,#E7EEF8 25%,#F7FAFE 50%,#E7EEF8 75%);background-size:200% 100%;animation:pdbsh 1.1s linear infinite}" +
    "@keyframes pdbsh{from{background-position:200% 0}to{background-position:-200% 0}}" +
    // table loading skeleton
    "html.pdbody table.data.tree tbody tr.pdb-ldrow{display:none}" +
    ".pdb-skel{padding:6px 0 10px}.pdb-skel .pdb-sr{display:flex;gap:8px;padding:6px 8px;border-bottom:1px solid #EEF2F7}" +
    ".pdb-skel .pdb-sc{height:14px;border-radius:4px;background:linear-gradient(90deg,#E7EEF8 25%,#F7FAFE 50%,#E7EEF8 75%);background-size:200% 100%;animation:pdbsh 1.1s linear infinite}" +
    ".pdb-skel .pdb-sr:nth-child(odd) .pdb-sc{opacity:.75}" +
    ".pdb-skel .pdb-msg{font:600 12px " + F + ";color:#2F5597;padding:4px 10px 8px}" +
    "html.pdbody img.pdb-th{display:block;margin:0 auto;height:34px;width:34px;object-fit:cover;border-radius:4px;border:1px solid #9DC3E6;background:#fff;cursor:zoom-in;transition:transform .15s,box-shadow .15s;position:relative}" +
    // 07-Dec (Pinku: "remove hover on pic column"): no zoom on hover; click still opens the big picture
    "html.pdbody img.pdb-th:hover{transform:none;box-shadow:none}" +
    "#pdb-pop{position:fixed;inset:0;z-index:2147483000;background:rgba(15,23,42,.72);display:flex;align-items:center;justify-content:center;padding:16px;animation:pdbfade .15s ease-out}" +
    "@keyframes pdbfade{from{opacity:0}to{opacity:1}}" +
    "#pdb-pop .pdb-pbox{background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,.45);max-width:94vw;max-height:94vh;display:flex;flex-direction:column;border:2px solid #9DC3E6}" +
    "#pdb-pop .pdb-phead{display:flex;align-items:center;gap:12px;justify-content:space-between;padding:8px 10px 8px 14px;background:linear-gradient(90deg,#BDD7EE,#DDEBF7);border-bottom:1px solid #9DC3E6;font:700 13px " + F + ";color:#1F3864}" +
    "#pdb-pop .pdb-phead span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:70vw}" +
    "#pdb-pop .pdb-phead button{border:0;background:#fff;color:#1F3864;width:28px;height:28px;border-radius:50%;font-size:20px;line-height:26px;cursor:pointer;box-shadow:0 1px 3px rgba(0,0,0,.2)}" +
    "#pdb-pop .pdb-phead button:hover{background:#C00000;color:#fff}" +
    "#pdb-pop .pdb-pimg{display:flex;align-items:center;justify-content:center;min-width:280px;min-height:280px;background:#F2F2F2;position:relative}" +
    "#pdb-pop .pdb-pimg img{max-width:90vw;max-height:84vh;display:block;object-fit:contain}" +
    "#pdb-pop .pdb-pimg img.pdb-pblur{width:300px;height:300px;object-fit:contain;filter:blur(3px);opacity:.6}" +
    "#pdb-pop .pdb-pload{position:absolute;font:600 13px " + F + ";color:#1F3864;background:rgba(255,255,255,.85);padding:6px 12px;border-radius:6px}" +
    // 07-Dec: MAJ CAT gallery (click a MAJ_CAT cell)
    "html.pdbody table.data.tree.pdb tbody td.pdb-mcc{cursor:zoom-in!important}" +
    "html.pdbody table.data.tree.pdb tbody td.pdb-mcc:hover{text-decoration:underline;color:#1F5FBF!important}" +
    "#pdb-gal{position:fixed;inset:0;z-index:2147482990;background:rgba(15,23,42,.72);display:flex;align-items:center;justify-content:center;padding:16px;animation:pdbfade .15s ease-out}" +
    "#pdb-gal .pdb-gbox{background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 20px 60px rgba(0,0,0,.45);width:auto;min-width:340px;max-width:94vw;max-height:92vh;display:flex;flex-direction:column;border:2px solid #9DC3E6}" +
    "#pdb-gal .pdb-ghead{display:flex;align-items:center;gap:12px;padding:8px 10px 8px 14px;background:linear-gradient(90deg,#BDD7EE,#DDEBF7);border-bottom:1px solid #9DC3E6;font:700 13px " + F + ";color:#1F3864}" +
    "#pdb-gal .pdb-ghead .pdb-gt{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
    "#pdb-gal .pdb-ghead .pdb-gn{font-weight:600;color:#2F5597;font-size:12px}" +
    "#pdb-gal .pdb-ghead button{border:0;background:#fff;color:#1F3864;width:28px;height:28px;border-radius:50%;font-size:20px;line-height:26px;cursor:pointer;box-shadow:0 1px 3px rgba(0,0,0,.2)}" +
    "#pdb-gal .pdb-ghead button:hover{background:#C00000;color:#fff}" +
    "#pdb-gal .pdb-ggrid{overflow:auto;padding:12px;display:grid;grid-template-columns:repeat(auto-fill,160px);justify-content:center;gap:12px;background:#F7F9FC}" +
    "#pdb-gal .pdb-gt1{background:#fff;border:1px solid #D6E2F0;border-radius:8px;overflow:hidden;display:flex;flex-direction:column;cursor:zoom-in;transition:box-shadow .15s,transform .15s}" +
    "#pdb-gal .pdb-gt1:hover{box-shadow:0 6px 18px rgba(31,56,100,.25);transform:translateY(-2px)}" +
    "#pdb-gal .pdb-gt1.pdb-gno{cursor:default}#pdb-gal .pdb-gt1.pdb-gno:hover{box-shadow:none;transform:none}" +
    "#pdb-gal .pdb-gim{height:170px;display:flex;align-items:center;justify-content:center;background:#F2F2F2}" +
    "#pdb-gal .pdb-gim img{max-width:100%;max-height:100%;object-fit:contain;display:block}" +
    "#pdb-gal .pdb-gno .pdb-gim{color:#94a3b8;font:600 12px " + F + "}" +
    "#pdb-gal .pdb-gcap{padding:5px 8px;font:700 12px " + F + ";color:#1F3864;border-top:1px solid #E5ECF5;text-align:center}" +
    "#pdb-gal .pdb-gsd{display:block;font-weight:600;font-size:10.5px;color:#64748b;margin-top:1px}" +
    "#pdb-gal .pdb-gmsg{padding:30px;text-align:center;font:600 13px " + F + ";color:#2F5597;grid-column:1/-1}" +
    // card title = Excel title row (MAJ CAT WISE BODY MASTER)
    "html.pdbody:not(.ahx) .pdb-title{background:linear-gradient(90deg,#BDD7EE,#DDEBF7)!important;border-radius:8px;padding:6px 10px!important;border-left:5px solid #2F5597}" +
    "html.pdbody:not(.ahx) .pdb-title h3{color:#1F3864!important;font-weight:800!important;letter-spacing:.3px;font-family:" + F + "}" +
    "html.pdbody:not(.ahx) section.card.pdb-card{border:1px solid #9DC3E6!important;box-shadow:0 2px 10px rgba(47,85,151,.12)}" +
    // KPI tiles: Excel accent strip
    "html.pdbody section.card.pdb-kpi{border-top:4px solid var(--pdb-k)!important}" +
    // pb27: the column "Add level" just showed
    "html.pdbody table.data.tree.pdb thead th.pdb-flash{box-shadow:inset 0 0 0 2px #1F5FBF!important;background:#FFF2CC!important}";

  // ---- 30-Nov (Pinku, Pictures\show images.png): small photo in the PIC column, click = popup on the same page.
  // The R2 photo host is blocked by V2Pulse's CSP, so the photos come as data: URIs from the dataset
  // (x_thumb 72 px / x_big 800 px, table PULSE.PD_BODY_PHOTO, loader Desktop\reports\pd_body_photo_load.py).
  var DS = "pd_body_fab_cons", THUMBS = null, SNO = null, thumbsBusy = false;
  function csrf() { return decodeURIComponent((document.cookie.match(/(?:^|;\s*)pulse_csrf=([^;]+)/) || [])[1] || ""); }
  function q(body) {
    return fetch("/api/v1/bi/query", { method: "POST", credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() }, body: JSON.stringify(body) })
      .then(function (r) { return r.json(); }).then(function (j) { return ((j && (j.data || j)) || {}).rows || []; });
  }
  var MCCNT = null, mcBusy = false;   // 07-Dec: bodies per MAJ CAT in the whole body master (S.NO "x/N")
  function loadMcCnt() {
    if (MCCNT || mcBusy) return; mcBusy = true;
    q({ dataset: DS, dims: ["major_category"], measures: ["bodies"], limit: 5000 })
      .then(function (rows) { var m = {}; rows.forEach(function (r) { m[String(r[0])] = Number(r[1]) || 0; }); MCCNT = m; later(); })
      .catch(function () { setTimeout(function () { mcBusy = false; }, 30000); });
  }
  function loadThumbs() {
    if (THUMBS || thumbsBusy) return; thumbsBusy = true;
    // 30-Nov: also S.NO -> body article, so photos show even when BODY SAP ART NO is hidden (Columns)
    q({ dataset: DS, dims: ["s_no", "body_article"], measures: ["x_thumb"], filters: [{ dim: "has_photo", op: "in", values: ["Y"] }], limit: 5000 - (Math.floor(Date.now() / 3600000) % 50) })  // pb13: limit changes every hour so V2Pulse's query cache can't keep serving an old photo list (2,049 photos since 30-Nov)
      .then(function (rows) {
        var m = {}, s = {};
        rows.forEach(function (r) { if (r[2]) { m[String(r[1])] = r[2]; s[String(r[0])] = String(r[1]); } });
        THUMBS = m; SNO = s; later();
      })
      .catch(function () { setTimeout(function () { thumbsBusy = false; }, 30000); });
  }
  // details (03-Dec, row click): [[heading, value], ...] shown next to the photo
  function popup(ba, label, details) {
    var old = document.getElementById("pdb-pop"); if (old) old.remove();
    var ov = document.createElement("div"); ov.id = "pdb-pop";
    ov.innerHTML = '<div class="pdb-pbox"><div class="pdb-phead"><span></span><button type="button" aria-label="Close">×</button></div>' +
      '<div class="pdb-pbody"><div class="pdb-pimg"><div class="pdb-pload">Loading picture…</div></div></div></div>';
    ov.querySelector(".pdb-phead span").textContent = label || ba;
    if (details && details.length) {
      var det = document.createElement("div"), tb = document.createElement("table"); det.className = "pdb-pdet";
      details.forEach(function (d) {
        var tr = tb.insertRow(), th = document.createElement("th"), td = tr.insertCell(-1);
        th.textContent = d[0]; td.textContent = d[1]; tr.insertBefore(th, td);
        if (d[0] === "BODY ARTICLE") tr.className = "pdb-pba";
      });
      det.appendChild(tb); ov.querySelector(".pdb-pbody").appendChild(det);
      editor(ov, ba);
    }
    document.body.appendChild(ov);
    function close() { ov.remove(); document.removeEventListener("keydown", esc); }
    function esc(e) { if (e.key === "Escape") close(); }
    document.addEventListener("keydown", esc);
    ov.addEventListener("click", function (e) { if (e.target === ov || e.target.closest(".pdb-phead button")) close(); });
    var box = ov.querySelector(".pdb-pimg");
    if (THUMBS && THUMBS[ba]) { var pre = document.createElement("img"); pre.src = THUMBS[ba]; pre.className = "pdb-pblur"; box.appendChild(pre); }
    q({ dataset: DS, dims: ["body_article"], measures: ["x_big"], filters: [{ dim: "body_article", op: "in", values: [ba] }], limit: 1 })
      .then(function (rows) {
        var u = rows[0] && rows[0][1]; box.innerHTML = "";
        if (!u) { box.innerHTML = '<div class="pdb-pload">No picture for this body.</div>'; return; }
        var im = document.createElement("img"); im.src = u; im.alt = ba; box.appendChild(im);
      })
      .catch(function () { box.innerHTML = '<div class="pdb-pload">Could not load the picture. Try again.</div>'; });
  }
  // ---- 03-Dec (Shubham: "REQUIRE EDIT OF BODY & MODIFICATION"): Edit body in the popup, for the PD team only
  // (server decides: /api/v1/pd-body-edits, pulse/modules/pdbody_edit.py). Saved in V2Pulse only, Precise is not changed.
  function api(method, url, body) {
    return fetch(url, { method: method, credentials: "include", headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf() },
                        body: body ? JSON.stringify(body) : undefined })
      .then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (j) {
          if (!r.ok) throw new Error((j && (j.detail || j.title || (j.error && j.error.message))) || ("Error " + r.status));
          return (j && j.data) || j;
        });
      });
  }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function editor(ov, ba) {
    api("GET", "/api/v1/pd-body-edits/" + ba).then(function (info) {
      if (!document.body.contains(ov) || !info || !info.fields) return;
      var det = ov.querySelector(".pdb-pdet"), ed = info.fields.filter(function (f) { return f.edit; });
      if (ed.length && det) {
        var last = ed.slice().sort(function (a, b) { return String(b.edit.at).localeCompare(String(a.edit.at)); })[0].edit;
        det.insertBefore(el("div", "pdb-enote", ed.length + " value" + (ed.length > 1 ? "s" : "") + " edited in V2Pulse (" +
          ed.map(function (f) { return f.label; }).join(", ") + ") - last by " + (last.by || "?") + ", " + (last.at || "")), det.firstChild);
      }
      if (!info.can_edit || ov.querySelector(".pdb-ebtn")) return;
      var head = ov.querySelector(".pdb-phead"), btn = el("button", "pdb-ebtn", "✎ Edit body"); btn.type = "button";
      head.insertBefore(btn, head.lastElementChild);
      btn.addEventListener("click", function () { btn.remove(); form(ov, ba, info); });
    }).catch(function () { /* no edit button; the popup still shows the body */ });
  }
  function form(ov, ba, info) {
    var body = ov.querySelector(".pdb-pbody"), old = body.querySelector(".pdb-pdet"), box = el("div", "pdb-pdet pdb-ef");
    if (old) old.replaceWith(box); else body.appendChild(box);
    box.appendChild(el("div", "pdb-enote", "Edit body " + ba + " - saved in V2Pulse for everyone (Precise is not changed). Empty = blank."));
    var tb = el("table"), inputs = [], grp = "";
    info.fields.forEach(function (f) {
      if (f.group !== grp) { grp = f.group; var g = tb.insertRow(), gc = g.insertCell(-1); gc.colSpan = 3; gc.className = "pdb-eg"; gc.textContent = grp; }
      var tr = tb.insertRow(), th = el("th", null, f.label), td = tr.insertCell(-1), rc = tr.insertCell(-1);
      tr.insertBefore(th, td);
      var start = f.edit ? (f.edit.value == null ? "" : String(f.edit.value)) : (f.value == null ? "" : String(f.value));
      var inp = el("input"); inp.type = "text"; inp.value = start; inp.setAttribute("inputmode", f.type === "number" ? "decimal" : "text");
      inp.maxLength = f.type === "number" ? 14 : 200; if (f.edit) inp.className = "pdb-edited";
      td.appendChild(inp); inputs.push({ f: f, inp: inp, start: start });
      if (f.edit) {
        td.appendChild(el("div", "pdb-eby", "edited by " + (f.edit.by || "?") + ", " + (f.edit.at || "")));
        var rb = el("button", "pdb-erst", "↺"); rb.type = "button"; rb.title = "Back to the Precise value";
        rb.addEventListener("click", function () {
          if (!confirm("Remove the V2Pulse edit of " + f.label + " for body " + ba + " and show the Precise value again?")) return;
          send([{ body: ba, field: f.id, reset: true }]);
        });
        rc.appendChild(rb);
      }
    });
    box.appendChild(tb);
    var bar = el("div", "pdb-ebar"), msg = el("span", "pdb-emsg"), save = el("button", "pdb-esave", "Save changes"), cancel = el("button", "pdb-ecan", "Cancel");
    save.type = cancel.type = "button"; bar.appendChild(msg); bar.appendChild(cancel); bar.appendChild(save); box.appendChild(bar);
    cancel.addEventListener("click", function () { ov.remove(); });
    save.addEventListener("click", function () {
      var ch = inputs.filter(function (x) { return x.inp.value.trim() !== x.start.trim(); });
      if (!ch.length) { msg.textContent = "Nothing changed."; return; }
      var bad = ch.filter(function (x) { return x.f.type === "number" && x.inp.value.trim() !== "" && !/^\d+(\.\d+)?$/.test(x.inp.value.trim()); });
      if (bad.length) { msg.textContent = bad[0].f.label + " must be a number."; bad[0].inp.focus(); return; }
      if (!confirm("Save " + ch.length + " change" + (ch.length > 1 ? "s" : "") + " for body " + ba + "?\n\n" +
          ch.map(function (x) { return x.f.label + ": " + (x.start || "(blank)") + "  ->  " + (x.inp.value.trim() || "(blank)"); }).join("\n"))) return;
      send(ch.map(function (x) { return { body: ba, field: x.f.id, value: x.inp.value.trim() }; }));
    });
    function send(list) {
      save.disabled = cancel.disabled = true; msg.textContent = "Saving…";
      var i = 0;
      (function next() {
        if (i >= list.length) {
          msg.textContent = "";
          api("GET", "/api/v1/pd-body-edits/" + ba).then(function (fresh) { form(ov, ba, fresh); done(ov); }).catch(function () { done(ov); });
          return;
        }
        api("PUT", "/api/v1/pd-body-edits", list[i]).then(function () { i++; next(); })
          .catch(function (e) { save.disabled = cancel.disabled = false; msg.textContent = (i ? i + " saved, then: " : "") + e.message; });
      })();
    }
  }
  function done(ov) {
    var bar = ov.querySelector(".pdb-ebar"); if (!bar) return;
    var m = bar.querySelector(".pdb-emsg"), r = el("button", "pdb-esave", "Reload report"); r.type = "button";
    m.textContent = "Saved. Reload the report to see it in the grid.";
    r.addEventListener("click", function () { location.reload(); });
    bar.appendChild(r);
  }

  function paintPic(td, ba, label) {
    var url = THUMBS && THUMBS[ba], img = td.querySelector("img.pdb-th");
    td.classList.toggle("pdb-pic", !!url);
    if (!url) { if (img) img.remove(); return; }
    if (!img) {
      img = document.createElement("img"); img.className = "pdb-th"; img.alt = "photo";
      img.addEventListener("click", function (e) { e.preventDefault(); e.stopPropagation(); popup(img.getAttribute("data-ba"), img.getAttribute("data-label")); });
      td.appendChild(img);
    }
    if (img.getAttribute("data-ba") !== ba) { img.setAttribute("data-ba", ba); img.src = url; img.title = "Click to enlarge - " + ba; }
    if (img.getAttribute("data-label") !== label) img.setAttribute("data-label", label);
  }

  function on() { return location.pathname.indexOf("/reports/dynamic/" + RID) === 0; }
  function ahx() { return document.documentElement.classList.contains("ahx"); }   // 07-Dec: T&A GAP theme on
  function hname(th) { var sb = th.querySelector(".th-btn"); return txt(sb || th); }   // heading name without the theme's tools
  function txt(el) { return String(el && el.textContent || "").replace(/^[▾▸›‹\s]+/, "").replace(/[▲▼]\s*$/, "").trim(); }

  function paintTable(t) {
    var hd = t.tHead; if (!hd || !hd.rows.length) return;
    if (!t.classList.contains("pdb")) t.classList.add("pdb");
    var hr = hd.rows[hd.rows.length - 1];
    for (var hh = hd.rows.length - 1; hh >= 0; hh--) if (!/(^| )ahx-(fr|band)( |$)/.test(hd.rows[hh].className)) { hr = hd.rows[hh]; break; }
    t.classList.toggle("pdb-flat", !!(hr.cells[0] && /^S\.NO$/i.test(txt(hr.cells[0]))));
    // band row colours
    if (hd.rows.length > 1) {
      var br = bandOf(hd);
      for (var b = 0; b < br.cells.length; b++) {
        var bn = txt(br.cells[b]).replace(/\s*\(\d+\)$/, "").toUpperCase(), bc = BAND[bn];
        for (var k in BAND) if (BAND[k] !== bc && br.cells[b].classList.contains(BAND[k])) br.cells[b].classList.remove(BAND[k]);
        if (bc && !br.cells[b].classList.contains(bc)) br.cells[b].classList.add(bc);
      }
    }
    // column roles from the last heading row
    var role = [];
    for (var c = 0; c < hr.cells.length; c++) {
      var h = hname(hr.cells[c]).toUpperCase(), r = "";
      if (/^\d{2}$/.test(h)) r = "w";
      else if (h === "AVG CONS") r = "avg";
      else if (h === "TOTAL CMP COST") r = "tot";
      else if (/^(CUTTING_VAL|STITCHING_SAM|SAM_VAL|ST\. VAL|IRONING_SAM|FINISHING_SAM|FINISHING COST)$/.test(h)) r = "cmp";
      else if (h === "CONSUMPTION") r = "cons";
      else if (h === "SAM") r = "sam";
      else if (h === "MICRO BODY DESCRIPTION") r = "desc";
      else if (h === "PIC") r = "pic";
      else if (h === "BODY SAP ART NO") r = "ba";
      else if (LEFT[h]) r = "l";
      else if (c > 0) r = "x";   // other text columns (attributes, BODY SAP ART NO, PIC): blank when empty
      role.push(r);
      var th = hr.cells[c];
      th.classList.toggle("pdb-hw", r === "w"); th.classList.toggle("pdb-havg", r === "avg"); th.classList.toggle("pdb-htot", r === "tot");
      th.classList.toggle("pdb-hcmp", r === "cmp"); th.classList.toggle("pdb-hcons", r === "cons"); th.classList.toggle("pdb-hsam", r === "sam");
    }
    var rows = t.tBodies[0] ? t.tBodies[0].rows : [];
    var heads = [].map.call(hr.cells, function (x) { return hname(x).toUpperCase(); });
    hideCols(t, hd, hr, heads, rows);
    resizers(t, hr, heads);
    t.__pdb = { heads: heads, role: role };
    skeleton(t, hr, rows.length < 3);
    var picAt = role.indexOf("pic"), baAt = role.indexOf("ba");
    if (picAt > 0) loadThumbs();
    for (var i = 0; i < rows.length; i++) {
      var cells = rows[i].cells; if (cells.length !== role.length) continue;
      if (picAt > 0 && i > 0) {
        var pc = cells[picAt], lab = cells[0].textContent.trim();
        if (!pc.classList.contains("pdb-picc")) pc.classList.add("pdb-picc");
        var m = /^(\d{10})\b/.exec(baAt > 0 ? cells[baAt].textContent.trim() : lab), ba = m ? m[1] : null;
        if (!ba && SNO && /^\d+$/.test(lab)) ba = SNO[lab] || null;   // flat sheet: S.NO -> body article
        var hasBtn = !!pc.querySelector("button");
        pc.classList.toggle("pdb-wait", !!(hasBtn && !THUMBS));      // photo exists, thumbs still loading -> shimmer box
        if (ba) paintPic(pc, ba, ba + (baAt > 1 ? " · " + cells[baAt - 1].textContent.trim() : /^\d+$/.test(lab) ? "" : " · " + lab.replace(/^\d{10}\s*-\s*/, "")));
        // 07-Dec (Pinku: PIC filter Blank -> empty cells): photos loaded and none for this body = grey "No photo" box
        // (SNO maps only bodies with a photo, so an unknown S.NO on the flat sheet = no photo too)
        var nop = !!(THUMBS && (/^\d+$/.test(lab) || ba) && !(ba && THUMBS[ba]) && !pc.querySelector("img.pdpu-th"));   // pdpu-th = just uploaded (pulse-pdpicup.js)
        if (pc.classList.contains("pdb-nopic") !== nop) pc.classList.toggle("pdb-nopic", nop);
      }
      for (var j = 1; j < cells.length; j++) {
        var rr = role[j], td = cells[j];
        if (!rr) { if (td.classList.contains("pdb-nil")) td.classList.remove("pdb-nil"); continue; }
        var v = td.textContent.trim(), nil = v === "—" || v === "" || v === "-";
        td.classList.toggle("pdb-nil", !!(nil && (rr === "w" || rr === "avg" || rr === "cmp" || rr === "tot" || rr === "l" || rr === "desc" || rr === "x" || rr === "pic" || rr === "ba")));
        td.classList.toggle("pdb-w", !!(rr === "w" && !nil));
        td.classList.toggle("pdb-avg", rr === "avg");
        td.classList.toggle("pdb-tot", rr === "tot");
        td.classList.toggle("pdb-cmp", rr === "cmp");
        td.classList.toggle("pdb-l", rr === "l" || rr === "desc");
        td.classList.toggle("pdb-desc", rr === "desc");
        td.classList.toggle("pdb-ok", !!((rr === "cons" || rr === "sam") && v === "DONE"));
        td.classList.toggle("pdb-bad", !!((rr === "cons" || rr === "sam") && v === "PENDING"));
        if (rr === "desc" && td.title !== v && !nil) td.title = v;
      }
    }
    serialNo(t, heads, rows, role.length);
    var card = t.closest("section.card");
    // 30-Nov (Pinku, Pictures\remove this space.png): the card is 22 grid rows tall but the table box stops at the
    // window height -> shrink the card to end just below the table (Excel view + drill-down tables only)
    if (card && !ahx() && /WIDTH IN INCH/.test(bandOf(hd).textContent)) fitCard(card, t);
    if (card) {
      if (!card.classList.contains("pdb-card")) card.classList.add("pdb-card");
      var h3 = card.querySelector("h3"), bar = h3 && h3.parentElement;
      if (bar && !bar.classList.contains("pdb-title")) bar.classList.add("pdb-title");
    }
  }

  // ---- 03-Dec (PD update list) -------------------------------------------------------------------------------------
  // DIV / SUB-DV / BODY SAP ART NO hidden (display:none, the cells stay so the popup can read them); the band row above
  // (BODY DETAILS ...) loses one colspan per hidden column. data-pdb-cs = the grid's own colspan, data-pdb-set = ours.
  function bandOf(hd) {   // the report's own band row (BODY DETAILS ...), not the theme's
    for (var i = 0; i < hd.rows.length; i++) if (!/(^| )ahx-(fr|band)( |$)/.test(hd.rows[i].className)) return hd.rows[i];
    return hd.rows[0];
  }
  function hideCols(t, hd, hr, heads, rows) {
    var sh = shownCols();   // pb27: DIV / SUB-DV brought back with "Add level"
    var hid = heads.map(function (h, c) { return c > 0 && !!HIDE[h] && !sh[h]; });
    for (var c = 0; c < hr.cells.length; c++) if (hr.cells[c].classList.contains("pdb-hide") !== hid[c]) hr.cells[c].classList.toggle("pdb-hide", hid[c]);
    for (var i = 0; i < rows.length; i++) {
      var cs = rows[i].cells; if (cs.length !== heads.length) continue;
      for (var j = 1; j < cs.length; j++) if (cs[j].classList.contains("pdb-hide") !== hid[j]) cs[j].classList.toggle("pdb-hide", hid[j]);
    }
    var fr = hd.querySelector("tr.ahx-fr");   // 07-Dec: the theme's filter row hides the same columns
    if (fr && fr.cells.length === heads.length)
      for (var f = 1; f < fr.cells.length; f++) if (fr.cells[f].classList.contains("pdb-hide") !== hid[f]) fr.cells[f].classList.toggle("pdb-hide", hid[f]);
    if (hd.rows.length < 2) return;
    var br = bandOf(hd), pos = 0;
    for (var b = 0; b < br.cells.length; b++) {
      var cell = br.cells[b], cur = cell.colSpan || 1;
      if (cell.getAttribute("data-pdb-set") !== String(cur)) cell.setAttribute("data-pdb-cs", String(cur));   // the grid re-rendered it
      var span = parseInt(cell.getAttribute("data-pdb-cs"), 10) || 1, n = 0;
      for (var k = pos; k < pos + span; k++) if (hid[k]) n++;
      pos += span;
      var want = span - n;
      if (want > 0 && cell.colSpan !== want) cell.colSpan = want;
      cell.setAttribute("data-pdb-set", String(cell.colSpan || 1));
      if (cell.classList.contains("pdb-hide") !== (want === 0)) cell.classList.toggle("pdb-hide", want === 0);
    }
  }

  // ---- pb27, 08-Dec (Pinku: "user adds a level like SUB-DIV, CONSUMPTION STATUS -> add a new column, not a drill"):
  // on the BODY MASTER (EXCEL VIEW) card, picking a field in "+ Add level" (click or Enter) shows that field as a column
  // instead of adding a drill level: a column hidden in the grid is ticked in the grid's own Columns list, DIV / SUB-DV
  // (hidden by this add-on) are let through (kept per browser, pdb-show-v1), a column removed with the theme's x comes
  // back; a column already on screen is scrolled to and outlined. The DRILL-DOWN tab keeps the grid's normal levels.
  var LVLCOL = { "DIV": "DIV", "SUB-DV": "SUB-DV", "MAJ CAT": "MAJ_CAT", "BODY": "BODY SAP ART NO", "BODY STYLE": "BODY STYLE",
                 "CONSUMPTION STATUS": "CONSUMPTION", "SAM STATUS": "SAM", "FIT": "M_FIT", "NECK TYPE": "M_NECK_TYPE", "LENGTH": "M_LENGTH" };
  var SKEY = "pdb-show-v1." + RID;
  function shownCols() { try { return JSON.parse(localStorage.getItem(SKEY) || "{}") || {}; } catch (e) { return {}; } }
  function masterCard(el) {
    var c = el && el.closest("section.card"), h = c && c.querySelector("h3");
    return h && /BODY MASTER/i.test(h.textContent) ? c : null;
  }
  function levelPop(el) {   // the "+ Add level" drop-down (its search box says "Find a field (colour, size, fabric...)")
    var p = el.closest("div.card");
    return p && p.querySelector('input[placeholder^="Find a field (colour"]') ? p : null;
  }
  function clearFind(pop) {   // empty the drop-down's search box the way typing does (the grid keeps it otherwise)
    var inp = pop && pop.querySelector('input[placeholder^="Find a field (colour"]'); if (!inp || !inp.value) return;
    var set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
    set.call(inp, ""); inp.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function addCol(card, label, pop) {
    var col = LVLCOL[label.toUpperCase()] || label.toUpperCase();
    clearFind(pop);
    var ab =card.querySelector('button[aria-haspopup="listbox"][aria-expanded="true"]'); if (ab) ab.click();   // close the drop-down
    try {
      if (HIDE[col]) { var s = shownCols(); s[col] = 1; localStorage.setItem(SKEY, JSON.stringify(s)); }
      var m = /\/reports\/dynamic\/([0-9a-f-]{36})/.exec(location.pathname), h3 = card.querySelector("h3");   // the theme's x
      var tk = "ahx.layout." + (m ? m[1] : "") + "." + (h3 ? h3.textContent.trim() : "table"), st = JSON.parse(localStorage.getItem(tk) || "null");
      if (st && st.hide && st.hide[col]) { delete st.hide[col]; localStorage.setItem(tk, JSON.stringify(st)); }
    } catch (e) { /* private window: the grid's Columns list below still works */ }
    var cb = [].filter.call(card.querySelectorAll('button[aria-haspopup="dialog"]'), function (b) { return /^Columns/.test(b.textContent.trim()); })[0];
    if (cb && cb.getAttribute("aria-expanded") !== "true") cb.click();
    setTimeout(function () {
      var dlg = card.querySelector('[role="dialog"][aria-label="Columns"]');
      if (dlg) {
        var ls = dlg.querySelectorAll("label");
        for (var i = 0; i < ls.length; i++) {
          var sp = ls[i].querySelector("span"), cbx = ls[i].querySelector('input[type="checkbox"]');
          if (sp && cbx && sp.textContent.trim().toUpperCase() === col) { if (!cbx.checked) cbx.click(); break; }
        }
      }
      if (cb && cb.getAttribute("aria-expanded") === "true") cb.click();
      later();
      setTimeout(function () { flashCol(card, col); }, 500);
    }, 40);
  }
  function flashCol(card, col) {
    var ths = card.querySelectorAll("table.data.tree.pdb thead th");
    for (var i = 0; i < ths.length; i++) {
      if (hname(ths[i]).toUpperCase() !== col || ths[i].offsetParent === null) continue;
      var th = ths[i];
      try { th.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" }); } catch (e) { th.scrollIntoView(); }
      th.classList.add("pdb-flash"); setTimeout(function () { th.classList.remove("pdb-flash"); }, 1800);
      return;
    }
  }
  document.addEventListener("click", function (e) {
    if (!on() || !e.target.closest) return;
    var b = e.target.closest('[role="listbox"] button'), p = b && levelPop(b), card = p && masterCard(p);
    if (!card) return;
    e.preventDefault(); e.stopImmediatePropagation();
    addCol(card, b.textContent.trim(), p);
  }, true);
  document.addEventListener("keydown", function (e) {   // Enter in the search box = the first field listed
    if (e.key !== "Enter" || !on() || !e.target.closest || !e.target.matches('input[placeholder^="Find a field (colour"]')) return;
    var p = levelPop(e.target), card = p && masterCard(p), first = p && p.querySelector('[role="listbox"] button');
    if (!card || !first) return;
    e.preventDefault(); e.stopImmediatePropagation();
    addCol(card, first.textContent.trim(), p);
  }, true);

  // Column widths: drag the right edge of a heading; kept in this browser (localStorage) per heading, for every table of
  // the report; double-click the edge = back to the automatic width.
  var WKEY = "pdb-colw-v1", WD = null, TID = 0;
  function widths() { if (!WD) { try { WD = JSON.parse(localStorage.getItem(WKEY) || "{}") || {}; } catch (e) { WD = {}; } } return WD; }
  function saveW() { try { localStorage.setItem(WKEY, JSON.stringify(widths())); } catch (e) { /* private mode: widths last for this visit */ } }
  function resizers(t, hr, heads) {
    if (!t.getAttribute("data-pdb-tid")) t.setAttribute("data-pdb-tid", String(++TID));
    for (var c = 0; c < hr.cells.length; c++) {
      var th = hr.cells[c], h = th.querySelector(":scope > .pdb-rz");
      if (!h) {
        if (getComputedStyle(th).position === "static") th.style.position = "relative";
        h = document.createElement("span"); h.className = "pdb-rz"; h.title = "Drag to change the width - double-click = automatic width";
        th.appendChild(h);
      }
      if (h.getAttribute("data-h") !== heads[c]) h.setAttribute("data-h", heads[c]);
    }
    colCss(t, heads);
  }
  function colCss(t, heads) {
    var id = t.getAttribute("data-pdb-tid"), w = ahx() ? {} : widths(), css = "", sel = 'html.pdbody table.pdb[data-pdb-tid="' + id + '"]';
    heads.forEach(function (h, c) {
      var px = w[h]; if (!px) return;
      var n = c + 1;
      css += sel + " > thead > tr:last-child > th:nth-child(" + n + ")," + sel + " > tbody > tr > td:nth-child(" + n + ")" +
        "{width:" + px + "px!important;min-width:" + px + "px!important;max-width:" + px + "px!important;overflow:hidden;text-overflow:ellipsis}";
    });
    t.__pdbCss = css;
    var all = "", ts = document.querySelectorAll("table.pdb[data-pdb-tid]");
    for (var i = 0; i < ts.length; i++) all += ts[i].__pdbCss || "";
    var st = document.getElementById("pdb-colw-css");
    if (!st) { st = document.createElement("style"); st.id = "pdb-colw-css"; document.head.appendChild(st); }
    if (st.textContent !== all) st.textContent = all;
  }
  function refreshCss() {
    var ts = document.querySelectorAll("table.pdb[data-pdb-tid]");
    for (var i = 0; i < ts.length; i++) if (ts[i].__pdb) colCss(ts[i], ts[i].__pdb.heads);
  }
  document.addEventListener("mousedown", function (e) {
    var h = e.target.closest && e.target.closest(".pdb-rz"); if (!h || !on()) return;
    e.preventDefault(); e.stopPropagation();
    var th = h.parentElement, key = h.getAttribute("data-h"), x0 = e.clientX, w0 = th.getBoundingClientRect().width;
    h.classList.add("on"); document.documentElement.classList.add("pdb-rzing");
    function mv(ev) { widths()[key] = Math.max(28, Math.round(w0 + ev.clientX - x0)); refreshCss(); }
    function up() {
      document.removeEventListener("mousemove", mv, true); document.removeEventListener("mouseup", up, true);
      h.classList.remove("on"); document.documentElement.classList.remove("pdb-rzing"); saveW();
    }
    document.addEventListener("mousemove", mv, true); document.addEventListener("mouseup", up, true);
  }, true);
  document.addEventListener("click", function (e) {   // a click on the edge must not sort the column
    if (e.target.closest && e.target.closest(".pdb-rz")) { e.preventDefault(); e.stopPropagation(); }
  }, true);
  document.addEventListener("dblclick", function (e) {
    var h = e.target.closest && e.target.closest(".pdb-rz"); if (!h) return;
    e.preventDefault(); e.stopPropagation(); delete widths()[h.getAttribute("data-h")]; saveW(); refreshCss();
  }, true);

  // S.NO per MAJ CAT: "1/30" = 1st of the 30 bodies of that MAJ CAT among the rows shown (follows filters and sort).
  // The cell text stays the grid's S.NO (the photo lookup reads it); the label is drawn by CSS from data-mc.
  function serialNo(t, heads, rows, ncol) {
    var flat = t.classList.contains("pdb-flat"), mc = heads.indexOf("MAJ_CAT"), cnt = {}, seen = {}, i, cs, key;
    if (flat && mc > 0) loadMcCnt();
    var num = function (td) { return /^\d+$/.test(td.textContent.trim()); };
    if (flat && mc > 0) for (i = 0; i < rows.length; i++) {
      cs = rows[i].cells; if (cs.length !== ncol || !num(cs[0])) continue;
      key = cs[mc].textContent.trim(); cnt[key] = (cnt[key] || 0) + 1;
    }
    for (i = 0; i < rows.length; i++) {
      cs = rows[i].cells; if (cs.length !== ncol) continue;
      var td = cs[0], lab = "";
      if (flat && mc > 0 && num(td)) { key = cs[mc].textContent.trim(); seen[key] = (seen[key] || 0) + 1; lab = seen[key] + "/" + Math.max(cnt[key], (MCCNT && MCCNT[key]) || 0); }
      if (td.classList.contains("pdb-sn") !== !!lab) td.classList.toggle("pdb-sn", !!lab);
      if (lab && td.getAttribute("data-mc") !== lab) td.setAttribute("data-mc", lab);
      var mcc = !!(flat && mc > 0 && num(td) && cs[mc].textContent.trim());   // 07-Dec: MAJ_CAT cell = gallery
      if (mc > 0 && cs[mc].classList.contains("pdb-mcc") !== mcc) { cs[mc].classList.toggle("pdb-mcc", mcc); cs[mc].title = mcc ? "Click: all photos of " + cs[mc].textContent.trim() : ""; }
      var click = !!bodyOf(t, cs);
      if (rows[i].classList.contains("pdb-click") !== click) rows[i].classList.toggle("pdb-click", click);
    }
  }
  function bodyOf(t, cs) {
    var p = t.__pdb; if (!p) return null;
    var baAt = p.heads.indexOf("BODY SAP ART NO"), lab = txt(cs[0]);
    var m = /^(\d{10})\b/.exec(baAt > 0 && cs[baAt] ? cs[baAt].textContent.trim() : lab);
    if (m) return m[1];
    if (/^\d+$/.test(lab)) { if (!SNO) loadThumbs(); return SNO ? SNO[lab] || null : null; }
    return null;
  }
  // ---- 07-Dec (Pinku): click a MAJ_CAT cell = every body of that MAJ CAT with its photo
  function gallery(mc) {
    var old = document.getElementById("pdb-gal"); if (old) old.remove();
    var ov = document.createElement("div"); ov.id = "pdb-gal";
    ov.innerHTML = '<div class="pdb-gbox"><div class="pdb-ghead"><span class="pdb-gt"></span><span class="pdb-gn"></span>' +
      '<button type="button" aria-label="Close">×</button></div><div class="pdb-ggrid"><div class="pdb-gmsg">Loading photos…</div></div></div>';
    ov.querySelector(".pdb-gt").textContent = mc;
    document.body.appendChild(ov);
    function close() { ov.remove(); document.removeEventListener("keydown", esc); }
    function esc(e) { if (e.key === "Escape" && !document.getElementById("pdb-pop")) close(); }   // Esc closes the big picture first
    document.addEventListener("keydown", esc);
    ov.addEventListener("click", function (e) { if (e.target === ov || e.target.closest(".pdb-ghead button")) close(); });
    var grid = ov.querySelector(".pdb-ggrid");
    q({ dataset: DS, dims: ["body_article", "sub_division"], measures: ["x_thumb"], filters: [{ dim: "major_category", op: "in", values: [mc] }], limit: 3000 })
      .then(function (rows) {
        if (!ov.isConnected) return;
        var list = rows.map(function (r) { return { ba: String(r[0] || ""), sd: String(r[1] || ""), th: r[2] || (THUMBS && THUMBS[String(r[0])]) || "" }; })
          .filter(function (x) { return /^\d+$/.test(x.ba); })
          .sort(function (a, b) { return (b.th ? 1 : 0) - (a.th ? 1 : 0) || (a.sd < b.sd ? -1 : a.sd > b.sd ? 1 : 0) || (a.ba < b.ba ? -1 : 1); });
        var np = list.filter(function (x) { return x.th; }).length;
        ov.querySelector(".pdb-gn").textContent = list.length + (list.length === 1 ? " body · " : " bodies · ") + np + " with photo";
        // 07-Dec (Pinku: "popup width according to images"): as many 160 px columns as tiles, up to what the window fits
        var fitC = Math.max(1, Math.floor((window.innerWidth * 0.94 - 28 + 12) / 172));
        grid.style.gridTemplateColumns = "repeat(" + Math.min(list.length || 1, fitC) + ",160px)";
        grid.innerHTML = "";
        if (!list.length) { grid.innerHTML = '<div class="pdb-gmsg">No bodies found for this MAJ CAT.</div>'; return; }
        list.forEach(function (x) {
          var tile = el("div", "pdb-gt1" + (x.th ? "" : " pdb-gno")), im = el("div", "pdb-gim");
          if (x.th) { var img = document.createElement("img"); img.src = x.th; img.alt = x.ba; img.loading = "lazy"; im.appendChild(img); tile.title = "Click to enlarge - " + x.ba; }
          else im.textContent = "No photo";
          var cap = el("div", "pdb-gcap", x.ba); if (x.sd) cap.appendChild(el("span", "pdb-gsd", "SUB-DV " + x.sd));
          tile.appendChild(im); tile.appendChild(cap);
          if (x.th) tile.addEventListener("click", function () { popup(x.ba, x.ba + " · " + mc); });
          grid.appendChild(tile);
        });
        // sharper pictures: swap the 72 px thumbs for the big ones, a few at a time
        var want = list.filter(function (x) { return x.th; }).map(function (x) { return x.ba; }), imgs = grid.querySelectorAll(".pdb-gt1 img");
        var byBa = {}; [].forEach.call(imgs, function (im2) { byBa[im2.alt] = im2; });
        (function next(i) {
          if (i >= want.length || !ov.isConnected) return;
          var part = want.slice(i, i + 12);
          q({ dataset: DS, dims: ["body_article"], measures: ["x_big"], filters: [{ dim: "body_article", op: "in", values: part }], limit: part.length + 1 })
            .then(function (rs) { rs.forEach(function (r) { var im3 = byBa[String(r[0])]; if (im3 && r[1]) im3.src = r[1]; }); next(i + 12); })
            .catch(function () { /* keep the thumbs */ });
        })(0);
      })
      .catch(function () { grid.innerHTML = '<div class="pdb-gmsg">Could not load the photos. Try again.</div>'; });
  }
  document.addEventListener("click", function (e) {
    if (!on() || !e.target.closest) return;
    var td = e.target.closest("table.data.tree.pdb > tbody > tr > td.pdb-mcc"); if (!td) return;
    if (e.target.closest("a,button,input,select,textarea,img,label,.pdb-rz,.ahx-rz")) return;
    if (window.getSelection && String(window.getSelection())) return;
    e.preventDefault(); e.stopImmediatePropagation();   // 07-Dec: one popup - pulse-pdmajpics.js's MAJ_CAT grid does not open too
    gallery(td.textContent.trim());
  }, true);
  // Click a body row = popup: photo + body article + every column of the row (hidden ones too)
  document.addEventListener("click", function (e) {
    if (!on() || e.defaultPrevented || !e.target.closest) return;
    var td = e.target.closest("table.data.tree.pdb > tbody > tr > td"); if (!td) return;
    if (e.target.closest("a,button,input,select,textarea,img,label,.pdb-rz")) return;
    if (window.getSelection && String(window.getSelection())) return;   // selecting text, not opening
    var tr = td.parentElement, t = tr.closest("table"), p = t && t.__pdb;
    if (!p || !tr.classList.contains("pdb-click")) return;
    var cs = tr.cells, ba = bodyOf(t, cs), flat = t.classList.contains("pdb-flat"); if (!ba) return;
    var det = [["BODY ARTICLE", ba]], desc = "";
    for (var c = 0; c < cs.length && c < p.heads.length; c++) {
      var h = p.heads[c], v = c === 0 && cs[0].getAttribute("data-mc") && flat ? cs[0].getAttribute("data-mc") : (c === 0 ? txt(cs[0]) : cs[c].textContent.trim());
      if (!h || h === "PIC" || h === "BODY SAP ART NO" || v === "" || v === "—" || v === "-") continue;
      if (h === "MICRO BODY DESCRIPTION") desc = v;
      det.push([c === 0 && !flat ? "BODY" : /^\d{2}$/.test(h) ? "WIDTH " + h : h, v]);
    }
    popup(ba, ba + (desc ? " · " + desc : ""), det);
  });

  // 30-Nov (Pinku: "loading skeleton when the report table reloads"): while the table has no data rows yet, shimmer rows
  // shaped like its columns under the headings; removed as soon as the rows arrive (gives up after 40 s)
  function skeleton(t, hr, loading) {
    var box = t.parentElement; if (!box) return;
    var sk = box.querySelector(":scope > .pdb-skel");
    if (loading && !t.__pdbSkelT) t.__pdbSkelT = Date.now();
    if (!loading) t.__pdbSkelT = 0;
    var show = loading && Date.now() - (t.__pdbSkelT || 0) < 40000;
    // the grid's own one-line "Loading ..." row is hidden while the skeleton shows
    var rs = t.tBodies[0] ? t.tBodies[0].rows : [];
    for (var i = 0; i < rs.length; i++) { var lr = /^Loading/.test(rs[i].textContent.trim()); rs[i].classList.toggle("pdb-ldrow", !!(lr && show)); }
    if (!show) { if (sk) sk.remove(); return; }
    if (sk) return;
    sk = document.createElement("div"); sk.className = "pdb-skel";
    var ws = [].map.call(hr.cells, function (c) { return Math.max(40, Math.min(260, c.offsetWidth || 80)); });
    var msg = document.createElement("div"); msg.className = "pdb-msg"; msg.textContent = "Loading body master…"; sk.appendChild(msg);
    for (var r = 0; r < 12; r++) {
      var row = document.createElement("div"); row.className = "pdb-sr";
      ws.forEach(function (w, k) { var c = document.createElement("div"); c.className = "pdb-sc"; c.style.width = Math.round(w * (k ? 0.55 + ((r * 7 + k * 3) % 5) / 12 : 0.4)) + "px"; c.style.flex = "0 0 auto"; c.style.marginRight = Math.round(w * 0.3) + "px"; row.appendChild(c); });
      sk.appendChild(row);
    }
    box.appendChild(sk);
  }

  function fitCard(card, t) {
    var box = t.parentElement, grid = card.parentElement; if (!box || !grid) return;
    if (card.style.alignSelf !== "start") card.style.alignSelf = "start";
    if (card.style.height !== "auto") card.style.height = "auto";
    var gs = getComputedStyle(grid), rowH = parseFloat(gs.gridAutoRows) || 56, gap = parseFloat(gs.rowGap) || 12;
    var want = box.getBoundingClientRect().bottom - card.getBoundingClientRect().top + 14;
    // 30-Nov (Pinku: "fix height"): while the rows are still loading the box is tiny -> keep the card at its full
    // (one screen) height, so the page does not jump when the rows arrive
    var nRows = t.tBodies[0] ? t.tBodies[0].rows.length : 0;
    if (nRows < 3) want = Math.max(want, window.innerHeight + 10);
    var mh = nRows < 3 ? Math.round(want) + "px" : "";
    if (card.style.minHeight !== mh) card.style.minHeight = mh;
    if (!(want > 100)) return;
    var span = Math.max(4, Math.ceil((want + gap) / (rowH + gap)));
    var start = String(getComputedStyle(card).gridRowStart).trim();
    var val = (/^\d+$/.test(start) ? start + " / " : "") + "span " + span;
    if (card.style.gridRow !== val) card.style.gridRow = val;
  }

  var KCOL =["#5B9BD5", "#70AD47", "#ED7D31", "#92D050", "#C00000", "#FFC000"];
  function paintKpis() {
    var ks = document.querySelectorAll("section.card"), n = 0;
    for (var i = 0; i < ks.length; i++) {
      var c = ks[i]; if (c.querySelector("table,canvas") || c.offsetHeight > 170) { c.classList.remove("pdb-kpi"); continue; }
      if (!/BODIES|CONSUMPTION|SAM|CMP/i.test(c.textContent.slice(0, 60))) continue;
      if (!c.classList.contains("pdb-kpi")) c.classList.add("pdb-kpi");
      var col = /PENDING/i.test(c.textContent.slice(0, 40)) ? "#C00000" : KCOL[n % KCOL.length];
      if (c.style.getPropertyValue("--pdb-k") !== col) c.style.setProperty("--pdb-k", col);
      n++;
    }
  }

  function paint() {
    var root = document.documentElement;
    if (!on()) { root.classList.remove("pdbody"); return; }
    root.classList.add("pdbody");
    if (!document.getElementById("pdbody-css")) { var s = document.createElement("style"); s.id = "pdbody-css"; s.textContent = CSS; document.head.appendChild(s); }
    var ts = document.querySelectorAll("table.data.tree");
    for (var i = 0; i < ts.length; i++) paintTable(ts[i]);
    paintKpis();
  }
  var tmr = null, busy = false;
  function later() { if (busy) return; clearTimeout(tmr); tmr = setTimeout(function () { busy = true; try { paint(); } finally { setTimeout(function () { busy = false; }, 0); } }, 120); }
  new MutationObserver(later).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  window.addEventListener("popstate", later);
  window.addEventListener("resize", later);
  later();
})();
