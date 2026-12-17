// Inter Store Transfer - "Process guide" tab on /ist (user 24-10-2026: detailed process steps with examples and the
// masters used, for understanding and as the user manual). Static text; the example figures are from the 24-10-2026 run.
window.ISTGuide = (() => {
  const css = `<style>
.gd{max-width:1100px;font-size:13.5px;line-height:1.6}
.gd h3{font-size:15.5px;margin:22px 0 8px;color:var(--brand)} .gd h3:first-child{margin-top:0}
.gd h4{font-size:13.5px;margin:14px 0 4px}
.gd p{margin:6px 0} .gd ul,.gd ol{margin:6px 0;padding-left:22px} .gd li{margin:3px 0}
.gd .toc{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 4px} .gd .toc a{font-size:12.5px;font-weight:600;color:var(--brand);background:#e8eef6;border-radius:999px;padding:3px 10px;text-decoration:none}
.gd .step{border:1px solid var(--line);border-left:4px solid var(--brand2);border-radius:10px;padding:10px 14px;margin:10px 0;background:#fbfcfe}
.gd .step b.n{display:inline-block;background:var(--brand);color:#fff;border-radius:999px;min-width:24px;text-align:center;margin-right:6px;font-size:12px;padding:1px 7px}
.gd .f{font-family:var(--mono);background:#f2f5f9;border:1px solid var(--line);border-radius:6px;padding:6px 10px;margin:6px 0;display:block;white-space:pre-wrap;font-size:12.5px}
.gd .ex{border:1px dashed #c9d6e6;background:#f7fafd;border-radius:10px;padding:10px 14px;margin:8px 0}
.gd .ex .t{font-weight:700;color:var(--brand2);font-size:12.5px;text-transform:uppercase;letter-spacing:.03em}
.gd table{font-size:12.5px;margin:6px 0} .gd td,.gd th{white-space:normal;vertical-align:top} .gd th{cursor:default;position:static}
.gd .tw{max-height:none}
.gd .flow{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:8px 0}
.gd .flow span{border:1px solid var(--line);border-radius:8px;padding:6px 10px;background:#fff;font-size:12.5px} .gd .flow i{color:var(--ink2);font-style:normal}
.gd .warn{background:#fff8eb;border:1px solid #f3d19e;border-radius:8px;padding:8px 12px;margin:8px 0;font-size:13px}
@media print{header,.card:not(:has(.gd)),#tabs,.gd .noprint{display:none!important} .card{border:0} body{background:#fff}}
</style>`;
  const tbl = (head, rows) => `<div class="tw"><table><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>` +
    rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('') + '</tbody></table></div>';

  const html = css + `<div class="gd">
<div class="noprint" style="display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center">
  <div class="toc"><a href="#g1">1. Purpose</a><a href="#g2">2. Daily timeline</a><a href="#g3">3. Process steps</a><a href="#g4">4. Worked example</a>
    <a href="#g5">5. Grid plan</a><a href="#g6">6. Masters used</a><a href="#g7">7. Columns</a><a href="#g8">8. Rules &amp; exclusions</a><a href="#g9">9. FAQ</a><a href="#g10">10. How to use the page</a></div>
  <button class="btn" onclick="window.print()">🖨 Print / save as PDF</button>
</div>

<h3 id="g1">1. Purpose</h3>
<p>Inter Store Transfer (IST) finds stock that is <b>more than a store needs</b> in a major category and suggests moving it to the <b>nearest store that is short</b> in the
same major category. The list is built every day by major category (store × MAJ_CAT) and then split into the articles to pick at the sending store.</p>
<p><b>The page is view only.</b> It doesn't create anything in SAP. Use it to decide, then raise the store-to-store transfer in SAP as usual.</p>

<h3 id="g2">2. Daily timeline (IST)</h3>
<div class="flow"><span><b>14:00</b> input snapshot<br><i>PULSE.IST_BGT_INPUT</i></span><i>→</i><span><b>14:20</b> transfer list<br><i>PULSE.IST_NEAREST_FIRST</i></span><i>→</i>
<span><b>14:30</b> article list<br><i>PULSE.IST_NEAREST_FIRST_ART</i></span><i>→</i><span><b>14:40</b> grid prep<br><i>PULSE.IST_GRID_*</i></span><i>→</i><span><b>14:50</b> grid inputs saved<br><i>for fast grid plans</i></span></div>
<p>Stock is the <b>previous day's closing stock</b> (stock date shown at the top of the page). The "next 30 days plan sale" runs from today to today + 29 days, and moves forward every day.</p>

<h3 id="g3">3. Process steps</h3>

<div class="step"><b class="n">1</b><b>Collect the inputs for every store × major category</b>
<ul>
<li><b>Stock</b> = SLoc <b>0001 + 0002</b>. SLoc 0006 and 0017 are carried for information only and are not used.</li>
<li><b>Pipeline</b> = stock already on its way to the store: <b>in transit</b> (HUs dispatched, final destination = store) + <b>RDC pending</b> (DH24 / DW01 picking pending) + <b>hub pending</b> + <b>PTL</b>.</li>
<li><b>MBQ</b> = budget display quantity of the store for that major category.</li>
<li><b>30-day sale</b> = planned sale for the next 30 days. For a category with <b>MBQ 0</b>, it is the higher of the planned sale and the actual sale in the last 30 days.</li>
<li><b>Store location</b> (latitude / longitude, with corrections) and the store's <b>hub</b> (SAP ZWMHUB01).</li>
<li><b>Operating store</b> = the store sold something in the last 7 days.</li>
</ul></div>

<div class="step"><b class="n">2</b><b>Find the sending stores (excess)</b>
<span class="f">Keep   = MBQ + 30-day sale
Excess = MIN( stock + own pipeline − keep , stock )      → a sender when Excess ≥ 4 pc</span>
<ul>
<li>The sending store's own pipeline counts as its stock, because that stock is already coming. But only stock physically in the store can be moved, so excess is never more than the stock.</li>
<li>A category can send if its <b>MBQ &gt; 0</b>, <b>or</b> its MBQ is 0 but it <b>sold in the last 30 days</b> (active). In the MBQ-0 case the store keeps only its 30-day sale and sends the rest.</li>
<li>An MBQ-0 category with no sale in 30 days is not part of IST.</li>
</ul></div>

<div class="step"><b class="n">3</b><b>Find the receiving stores (short)</b>
<span class="f">Short = MBQ − stock − pipeline      → a receiver when Short ≥ 4 pc and the store is operating</span>
<ul><li>Pipeline is subtracted so a store isn't sent stock that is already on its way.</li>
<li>A store with MBQ 0 never receives, because there is no target to fill up to.</li></ul></div>

<div class="step"><b class="n">4</b><b>Pair senders with receivers, and set the order</b>
<ul>
<li>Pairs are made only within the <b>same major category</b>, at <b>any distance</b> (no km limit).</li>
<li>For each sending store, the short stores are grouped by their <b>hub</b>. The <b>nearest hub comes first</b>. A hub's distance is the km to its nearest short store.</li>
<li>Inside a hub the <b>nearest store is filled first</b>, then the second nearest, and so on. If two stores are the same distance, the one with the higher short goes first.</li>
<li>Distance = straight-line km between the two store locations.</li>
</ul></div>

<div class="step"><b class="n">5</b><b>Allocate the quantity (two passes)</b>
<ul>
<li><b>Pass 1, one sender per short store:</b> pairs are taken in the order above. A short store is filled by a sender only if that sender's remaining excess covers the store's <b>whole short</b>, in one line. This gives fewer, complete transfers.</li>
<li><b>Pass 2, the leftover:</b> short stores that no single sender could cover take whatever excess is left, in the same order. Here a store can get stock from more than one sender.</li>
<li>Every line is at least <b>4 pc</b>. A sender's excess and a receiver's short go down after each line, so nothing is sent twice.</li>
</ul></div>

<div class="step"><b class="n">6</b><b>Split each line into articles (article list)</b>
<p>For each sending store × major category, the lines are taken in order (nearest first). Each line picks articles from the stock still left at the sending store, in this order:</p>
<ol><li><b>NO SALE HERE, SELLS THERE</b>: the generic article had no sale at the sending store in 30 days but sold at the receiving store</li>
<li><b>NO SALE HERE</b>: the generic article had no sale at the sending store in 30 days</li>
<li><b>SLOW HERE</b>: the rest, slowest first (generic article stock ÷ 30-day sale, highest first)</li></ol>
<p>Within a rule: the receiving store's best seller first, then the biggest article stock. An article is sent <b>whole</b> (all its pieces) unless the line needs less.
Article stock = SLoc 0001 + 0002 of the stock date; sale = generic article sale qty of the last 30 days.</p></div>

<div class="step"><b class="n">7</b><b>Size list (information)</b>
<p>The size list adds up the articles of each line by size and shows each size against the receiving store's <b>size need</b> and the sending store's <b>size spare</b>:</p>
<span class="f">Size target (receiver) = MBQ × budget size contribution        Size need  = target − size stock − size pipeline
Size keep   (sender)   = (MBQ + 30-day sale) × size contribution  Size spare = size stock + pipeline − keep</span>
<p>The daily list doesn't check sizes, so a size can go over the need or the spare. For a size-checked list, build a grid plan with <b>Size</b> ticked (section 5).</p></div>

<div class="step"><b class="n">8</b><b>Act on it</b>
<p>Filter by your store / category / hub and download the Excel. The download has the transfer list, article list, size list, excess and short stores, and notes. Then raise the transfer in SAP.
To see a line's articles, click it in the Transfer list.</p></div>

<h3 id="g4">4. Worked example: HO46 BALASORE-2, M_JEANS (24-10-2026 run)</h3>
<div class="ex"><div class="t">Step 2: sending store HO46</div>
${tbl(['Stock 0001 + 0002', 'Own pipeline', 'MBQ', '30-day plan sale', 'Keep', 'Excess'],
      [['2,070 + 1 = <b>2,071</b>', '40', '770', '328', '770 + 328 = <b>1,098</b>', 'MIN(2,071 + 40 − 1,098, 2,071) = <b>1,013</b>']])}</div>
<div class="ex"><div class="t">Step 3: short stores in the same category (all in hub DO01 BHUBANESWAR)</div>
${tbl(['Store', 'KM from HO46', 'MBQ', 'Stock', 'Pipeline (in transit + RDC + hub + PTL)', 'Short = MBQ − stock − pipeline'],
      [['HO18 BLSRE', '0.7', '1,330', '853', '93 + 101 + 0 + 1 = 195', '1,330 − 853 − 195 = <b>282</b>'],
       ['HO19 BHADRAK', '59.9', '1,995', '1,430', '77 + 86 + 0 + 29 = 192', '1,995 − 1,430 − 192 = <b>373</b>'],
       ['HO26 BBSR-4 (RASULGARH)', '173.6', '1,400', '1,144', '59 + 88 + 0 + 7 = 154', '1,400 − 1,144 − 154 = <b>102</b>'],
       ['HO10 BBSR-1 (KRISHNA PLAZA)', '177.3', '1,400', '961', '146 + 39 + 4 + 93 = 282', '1,400 − 961 − 282 = <b>157</b>']])}</div>
<div class="ex"><div class="t">Steps 4–5: order and allocation, nearest store in the nearest hub first</div>
${tbl(['Order', 'To store', 'KM', 'Qty sent', 'HO46 excess left'],
      [['1', 'HO18', '0.7', '282 (whole short)', '1,013 − 282 = 731'], ['2', 'HO19', '59.9', '373 (whole short)', '731 − 373 = 358'],
       ['3', 'HO26', '173.6', '102 (whole short)', '358 − 102 = 256'], ['4', 'HO10', '177.3', '157 (whole short)', '256 − 157 = <b>99</b>']])}
<p>HO46 sends <b>914 of 1,013</b>. The 99 left over has no short store left to go to: the other M_JEANS shorts were already filled by other sending stores.</p></div>
<div class="ex"><div class="t">Step 6: articles on line HO46 → HO18 (first picks)</div>
${tbl(['Seq', 'Article', 'Size', 'Qty', 'HO46 generic sale 30D', 'HO18 generic sale 30D', 'Rule'],
      [['1', '1112108151003 MEDIUM BLUE', '32', '5', '0', '8', 'NO SALE HERE, SELLS THERE'],
       ['2', '1112108852007 LIGHT GREY', '32', '4', '0', '8', 'NO SALE HERE, SELLS THERE'],
       ['3', '1112108852008 LIGHT GREY', '34', '4', '0', '8', 'NO SALE HERE, SELLS THERE']])}
<p>Each article goes whole (all 5 or 4 pieces). This carries on until the line's 282 pc are picked.</p></div>
<div class="ex"><div class="t">MBQ-0 example: HM23, LS_F_AIR FRSHENR</div>
<p>MBQ = 0, stock 693, pipeline 1, 30-day sale kept = 117 (the higher of plan and actual) → excess = MIN(693 + 1 − 117, 693) = <b>577</b>. 575 pc are sent to 2 short stores.</p></div>

<h3 id="g5">5. Grid plan (optional, built on request)</h3>
<p>In the <b>Plan</b> card, tick one or more grids and press <b>Build grid plan</b>. The category-level rules (steps 1–5) stay the same, but every article must also fit each ticked grid at
<b>both ends</b>:</p>
<span class="f">Receiver need  (per grid value) = MBQ × contribution − stock − pipeline of that value
Sender spare   (per grid value) = stock + pipeline of that value − (MBQ + 30-day sale) × contribution
Article qty = MIN( article stock, line need, receiver need of each ticked value, sender spare of each ticked value )</span>
${tbl(['Grid', 'Meaning', 'Contribution from'],
  [['RNG_SEG', 'Range segment E / V / P / SP', 'ARS contribution master (GOLD.ARS_CONT_MASTER_SNAP)'], ['MERGE_RNG_SEG', 'Merged segment EV / PSP', 'same'],
   ['MERGE2_RNG_SEG', 'Merged segment E / VP / SP', 'same'], ['FIT', 'Fit', 'same'], ['M_YARN_02', 'Yarn', 'same'], ['WEAVE_2', 'Weave / print', 'same'],
   ['CLR', 'Colour (company level)', 'same, CO level'], ['FAB', 'Fabric (company level)', 'same, CO level'], ['M_VND_CD', 'Vendor (company level)', 'same, CO level'],
   ['SZ', 'Size', 'Budget size contribution (BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS), first month with data']])}
<ul><li>If there is no contribution row for a store × category × value, or the article has no value for a grid, that grid isn't checked for it.</li>
<li>Article pick order in a grid plan: not sold at the sending store first, then slowest, then biggest stock.</li>
<li>A build takes about 1–2 minutes. It runs on its own, so the page stays usable, and the plan is saved: pick it later under <b>Showing</b>. The last 12 plans are kept.</li></ul>
<div class="ex"><div class="t">Example: HO46 M_JEANS with RNG_SEG + SZ ticked</div>
${tbl(['Size', 'HO46 spare', 'Sent', 'Why'],
  [['28 / 30 / 32', '10 / 32 / 247', '10 / 32 / 247', 'Fully sent: these are the sizes short stores need'],
   ['34', '380', '261', 'Rest is segment E (HO46 has no E to spare) or P (short stores need little P), or the receivers\' size-34 need is filled'],
   ['36 / 38 / 40', '187 / 97 / 41', '0 / 10 / 0', 'Short stores already hold enough of these sizes']])}
<p>So the grid plan sends <b>560 pc</b> (HO18 132, HO19 106, HO26 67, HO10 61, HS01 148, HS10 46) where the category-level list sends 914. The rest doesn't fit what the receiving stores need by size and segment.
Because each nearby store takes fewer pieces, the plan also reaches stores further away (HS01, HS10).</p></div>

<h3 id="g6">6. Masters and sources used</h3>
<p>Most masters can be viewed in the <b>Masters</b> tab on this page.</p>
${tbl(['Master / data', 'Snowflake object', 'Used for', 'Refresh'],
  [['MBQ (budget display qty)', 'BRONZE.BUDGET_SALE_BGT_A_DISP_RAM_SIR (FINAL_AUTO_DISP_Q, by ST_CD × MJ)', 'Keep at sender, target at receiver', 'When the budget is reloaded'],
   ['Store stock SLoc 0001 + sale', 'SILVER.STORE_FILL_RATE (latest AS_OF_DT): STOCK_Q, SALE_Q_L7D, SALE_Q_L30D, ASP', 'Stock 0001; operating flag; MBQ-0 30-day sale', 'Daily ~13:30'],
   ['Store stock SLoc 0002 (0006, 0017 info)', 'BRONZE.DAY_WISE_ST_VAR_STOCK (KPI 0002 / 0006 / 0017)', 'Stock 0002', 'Daily'],
   ['Pipeline: in transit', 'GOLD.CO_INTRANSIT_HU_ART (FINAL_DEST_TYPE = STORE)', 'Receiver short, sender stock', 'Every 2 hours'],
   ['Pipeline: RDC / hub pending, PTL', 'BRONZE.DAY_WISE_ST_VAR_STOCK (KPI DH24_PRD + DW01_PRD, F_HUBPRD + G_HUBPRD, PTL)', 'Receiver short, sender stock', 'Daily'],
   ['30-day plan sale', 'AKS_GOLD.GLD_MONTH_PLAN_DAY_WISE_LIVE (PLAN_QTY, today … today + 29)', 'Sender keep', 'Daily'],
   ['Store location', 'PULSE.V_MST_STORE_LOCATION + PULSE.IST_STORE_COORD_FIX (corrections / exclusions)', 'Distance (km)', 'As maintained'],
   ['Store hierarchy', 'PULSE.V_STORE_HIERARCHY (zone, region, cluster)', 'Filters, same / cross zone', 'As maintained'],
   ['Hub mapping', 'BRONZE.ZWMHUB01 (PLANT → HUB)', 'Hub-first order, To hub filter', 'Daily'],
   ['Category hierarchy', 'BRONZE.ZMC_MASTER (segment, division, sub-division)', 'Grouping, filters', 'As maintained'],
   ['DC / hub plants', 'BRONZE.T001W (VLFKZ = B) and codes starting with D', 'Removed from IST', '—'],
   ['Article stock', 'BRONZE.DAY_WISE_ST_VAR_STOCK (SLoc 0001 + 0002, by article)', 'Article list', 'Daily'],
   ['Generic article sale 30D', 'PULSE.V_IST_GENART_SALE_L30D (over SILVER.HERO_SALE_DAILY)', 'Article pick order', 'Daily'],
   ['Grid contribution', 'GOLD.ARS_CONT_MASTER_SNAP', 'Grid plan need / spare', 'As loaded'],
   ['Size contribution', 'BRONZE.BUDGET_CONT_ST_MAJ_SZ_CONT_MENS_LADIES_GM / _KIDS', 'Size list, SZ grid', 'As loaded'],
   ['Article attributes', 'GOLD.V_VAR_ARTICLE_MASTER (segment), GOLD.DIM_PRODUCT_V2 (fit), ARS_BRONZE.MASTER_PRODUCT (yarn, weave, colour, vendor), ARS listing history (fabric)', 'Grid values of each article', 'As loaded'],
   ['Daily input snapshot', 'PULSE.IST_BGT_INPUT (from view PULSE.V_IST_BGT_INPUT_SRC)', 'All the above in one row per store × category', 'Daily 14:00']])}

<h3 id="g7">7. Main columns</h3>
${tbl(['Column', 'Meaning'],
  [['#', 'Order in which the line was allocated (lower = filled earlier)'], ['From stock / To stock', 'SLoc 0001 + 0002'],
   ['From pipeline / Pipeline', 'Stock on its way to that store (in transit + RDC pending + hub pending + PTL)'],
   ['From MBQ / To MBQ', 'Budget display quantity'], ['30D plan sale', 'Sale the sending store keeps (next 30 days plan; for MBQ 0 the higher of plan and last 30 days actual)'],
   ['Excess without 30D sale', 'MIN(stock + pipeline − MBQ, stock): for reference only'], ['Excess with 30D sale', 'What the sender can give: MIN(stock + pipeline − MBQ − 30D sale, stock)'],
   ['To short', 'MBQ − stock − pipeline of the receiving store'], ['Qty', 'Pieces to move on this line'],
   ['Category qty (grid plan)', 'What the line could take at category level, before the grid checks'], ['KM / Distance band', 'Straight-line distance between the stores'],
   ['To hub', "Receiving store's hub (ZWMHUB01)"], ['Value', "Qty × sending store's average stock value per piece"],
   ['Extra sale 30D', 'Qty × receiver sell-through (30D sale ÷ (sale + stock)) × receiver ASP: an estimate'],
   ['Pick rule (article list)', 'Why the article was chosen (step 6)']])}

<h3 id="g8">8. Rules and exclusions at a glance</h3>
<ul>
<li>Minimum <b>4 pc</b> per line. No distance limit.</li>
<li>Stock that counts: SLoc <b>0001 + 0002</b>. Negative stock is treated as 0.</li>
<li>Receivers must be <b>operating</b> (sold something in the last 7 days).</li>
<li>DC and hub codes are removed. Stores without a location can't be paired. HN40 and HN42 are excluded in the location fix list.</li>
<li>The same store never sends to itself, and only the same major category is matched.</li>
<li>Grid plans and the daily list use the same category rules. Grid plans add the grid checks.</li>
</ul>

<h3 id="g9">9. FAQ</h3>
<h4>Why is the whole excess not transferred?</h4>
<p>Excess only moves to stores that are short in the same category. If the short stores were already filled by other senders, or no store is short in that category, the rest stays.
In a grid plan, the size or other grid values must also be needed at the receiving store.</p>
<h4>Why does a far store come before a nearer one?</h4>
<p>Stores are grouped by hub, and the nearest hub's stores come first. A store in a nearer hub comes before a nearer store that is mapped to another hub. Some hubs cover large areas, so a far store can come early.</p>
<h4>Why is a size sent beyond the receiving store's size need?</h4>
<p>The daily list is at category level and doesn't check sizes. Build a grid plan with <b>Size</b> ticked for a size-checked list.</p>
<h4>A category has MBQ 0 at my store. Is it in the list?</h4>
<p>As a sender, yes, if it sold in the last 30 days. The store keeps its 30-day sale and sends the rest. As a receiver, no.</p>
<h4>When does today's list change?</h4>
<p>It is rebuilt once a day at 14:20 IST. Stock is the previous day's closing stock, and in-transit pipeline is as of the 14:00 snapshot.</p>

<h3 id="g10">10. How to use the page</h3>
<ol>
<li>Set the filters at the top (from store, to store, major category, hub, distance…). All tabs and the KPIs follow the filters.</li>
<li><b>Summary</b>: qty by distance band, zone, division, category. <b>Transfer list</b>: one line per sender → receiver × category; click a line for its articles.</li>
<li><b>Size list</b>: the article quantities by size, with size need and spare. <b>Article list</b>: what to pick at the sending store.</li>
<li><b>Excess stores</b> and <b>Short stores</b>: per store × category, how much goes out or comes in, and from or to whom.</li>
<li><b>Excess (all stores)</b>: information only. Every store's excess, store-wise (click a store for its major categories), whether or not a short store was found. Choose excess <b>after</b> or <b>before</b> the 30-day sale, and optionally include MBQ 0 categories with no sale. It shows what today's list sends out and what is left.</li>
<li><b>Masters</b>: view the masters used, with refresh dates. <b>Plan</b> card: build a grid plan and switch with <b>Showing</b>.</li>
<li><b>Download Excel</b> exports everything that matches the filters, including a NOTES sheet with the rules.</li>
</ol>
</div>`;
  return {html};
})();
