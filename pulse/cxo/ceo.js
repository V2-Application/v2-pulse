(function(){
  const $=id=>document.getElementById(id);
  // 08-Dec-2026 security: esc also encodes the single quote; Snowflake plant codes and dates are escaped where interpolated
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const num=v=>v===null||v===undefined||v===''||isNaN(+v)?null:+v;
  const f=(v,d=1)=>{v=num(v);return v===null?'–':v.toLocaleString('en-IN',{minimumFractionDigits:d,maximumFractionDigits:d});};
  const cr=(v,d=1)=>num(v)===null?'–':'₹'+f(v,d)+' Cr';
  const pct=(v,d=1)=>num(v)===null?'–':f(v*100,d)+'%';
  const lakhPcs=v=>num(v)===null?'–':f(Math.abs(v)/1e5,1)+' L pcs';
  const tile=(c,l,v,s)=>`<div class="tile ${c}"><div class="l">${l}</div><div class="v num">${v}</div><div class="s">${s||''}</div></div>`;
  const none=msg=>`<p class="na">No data${msg?': '+esc(String(msg).slice(0,160)):''}</p>`;

  // Charts are drawn at the box's real pixel width, so text stays 11px however wide the box is,
  // and axis/value labels are thinned out to whatever fits instead of overlapping.
  let CH=[];
  function bars(labels,series,opt={}){CH.push({labels,series,opt});return `<div class="chart" data-c="${CH.length-1}"></div>`;}
  const tw=s=>String(s).length*6.6;   // approximate width of 11px Segoe UI text
  function drawBars(W,{labels,series,opt}){
    const H=170,R=8,T=16,B=22;
    const all=series.flatMap(s=>s.vals.map(v=>Math.abs(+v||0)));const mx=Math.max(1e-9,...all)*1.05;
    const p=Math.pow(10,Math.floor(Math.log10(mx)));const m=mx/p;const top=(m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)*p;
    const ticks=[0,1,2,3,4].map(i=>(opt.fmt||(x=>f(x,0)))(top*i/4));
    const L=Math.ceil(Math.max(...ticks.map(tw)))+10,cw=W-L-R,chh=H-T-B;
    const y=v=>T+chh-(Math.max(0,v)/top)*chh;let g='';
    ticks.forEach((t,i)=>{const yy=y(top*i/4);g+=`<line class="gl" x1="${L}" x2="${W-R}" y1="${yy}" y2="${yy}"/><text x="${L-6}" y="${yy+4}" text-anchor="end">${t}</text>`;});
    const step=cw/labels.length,gw=step*0.72,bw=gw/series.length;
    const every=Math.max(opt.every||1,Math.ceil((Math.max(...labels.map(tw))+10)/step));
    const slot=series.length>1?bw:step;
    labels.forEach((lb,i)=>{const x0=L+i*step+(step-gw)/2;
      series.forEach((s,j)=>{const v=+s.vals[i]||0,t=f(v,opt.d??0);g+=`<rect class="${s.cls}" x="${x0+j*bw}" y="${y(v)}" width="${Math.max(1,bw-1.5)}" height="${T+chh-y(v)}" rx="1.5"><title>${esc(lb)} · ${esc(s.name||'')}: ${f(v,opt.d??1)}</title></rect>`;
        if(opt.labels&&tw(t)<=slot-2)g+=`<text class="lbl" x="${x0+j*bw+(bw-1.5)/2}" y="${y(v)-4}" text-anchor="middle">${t}</text>`;});
      if(i%every===0)g+=`<text x="${L+i*step+step/2}" y="${H-6}" text-anchor="middle">${esc(lb)}</text>`;});
    return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">${g}</svg>`;
  }
  function drawCharts(){
    document.querySelectorAll('.chart[data-c]').forEach(el=>{const w=Math.floor(el.clientWidth);
      if(w>0&&el.dataset.w!=w){el.dataset.w=w;el.innerHTML=drawBars(w,CH[+el.dataset.c]);}});
  }
  let rsz;window.addEventListener('resize',()=>{clearTimeout(rsz);rsz=setTimeout(drawCharts,150);});
  const D0=s=>new Date(String(s).slice(0,10)+'T00:00:00');
  const iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  const dshort=s=>{const d=D0(s);return isNaN(d)?String(s):d.getDate()+' '+d.toLocaleString('en-IN',{month:'short'});};
  const dlong=s=>{const d=D0(s);return isNaN(d)?'–':d.toLocaleDateString('en-IN',{day:'2-digit',month:'short',year:'numeric'});};
  const LIVE=['sales_store','sales_daily','inv_net','pur_otb','pur_po','fa_overdue'];

  // Period: MTD reads the daily snapshot; any other range is computed for that range in Snowflake.
  // Sales, margin and PO raised cover the range; net stock and overdue are as of its end date; OTB is always current.
  let SNAP=null, LATEST=null, P={key:'mtd'};
  function periodFor(key){
    const t=D0(LATEST);
    if(key==='day')return {key,from:LATEST,to:LATEST,short:dshort(LATEST),label:'Latest day · '+dlong(LATEST)};
    if(key==='ytd'){const fy=new Date(t.getMonth()>=3?t.getFullYear():t.getFullYear()-1,3,1);
      return {key,from:iso(fy),to:LATEST,short:'YTD',label:'YTD · '+dshort(iso(fy))+' '+fy.getFullYear()+' – '+dshort(LATEST)};}
    return {key:'mtd',from:iso(new Date(t.getFullYear(),t.getMonth(),1)),to:LATEST,short:'MTD',label:'MTD · 1–'+dshort(LATEST)};
  }

  function render(D){
    CH=[];
    const S=D.sections||{};
    const rows=k=>S[k]&&!S[k].error?S[k].rows||[]:null;
    const err=k=>S[k]?S[k].error:'not built';
    const PS=P.short, isMtd=P.key==='mtd';
    const nd=D0(P.to)-D0(P.from);const days=Math.round(nd/864e5)+1;
    $('asof').textContent=P.label;
    $('mtd').textContent=isMtd?'Data to '+dlong(LATEST):days+' day'+(days>1?'s':'')+' · data to '+dlong(P.to);
    if(D.built_at)$('built').textContent=new Date(String(D.built_at).replace(' ','T')).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit'});
    const failed=LIVE.filter(k=>(isMtd||k!=='pur_otb')&&(!S[k]||S[k].error));   // OTB always comes from the snapshot
    $('status').className='status'+(failed.length?' err':'');
    $('status').textContent=failed.length?`${P.label}. ${failed.length} section(s) could not be loaded (${failed.join(', ')}); they show "No data".`
      :`Live data from Snowflake · ${P.label}.`;

    // ---- sales: actuals for the period + Initial budget (Revised not in Snowflake yet)
    const ss=rows('sales_store'), sday=rows('sales_daily');
    const CO=ss&&ss.find(r=>r.GRP==='CO'), OLD=ss&&ss.find(r=>r.GRP==='OLD'), NEW=ss&&ss.find(r=>r.GRP==='NEW');
    const bgt=r=>isMtd?r.BGT_MONTH:r.BGT_PERIOD;
    const bgtLbl=isMtd?'Month budget':'Budget for period';
    // The Initial budget is in Snowflake only from BGT_FROM; a period starting earlier shows no budget.
    const bgtFrom=CO&&CO.BGT_FROM?D0(CO.BGT_FROM).toLocaleDateString('en-IN',{month:'short',year:'numeric'}):'';
    const noBgt=!isMtd&&CO&&num(CO.BGT_PERIOD)===null;
    const bgtNote=isMtd?'Revised budget not in Snowflake yet':noBgt?'Initial budget is in Snowflake from '+bgtFrom+' only':'Initial pro-rated by days · Revised not in Snowflake yet';
    if(CO){
      const diff=OLD&&NEW?NEW.ACH_PSF/OLD.ACH_PSF-1:null;
      let chart;
      if(sday&&sday.length>45){
        const m={};sday.forEach(r=>{const k=String(r.DT).slice(0,7);m[k]=(m[k]||0)+(+r.SALE||0);});
        const ks=Object.keys(m).sort();
        chart=`<h3>Monthly sales (₹ Cr)</h3>`+bars(ks.map(k=>D0(k+'-01').toLocaleString('en-IN',{month:'short'})),[{cls:'ba',name:'Sales',vals:ks.map(k=>m[k]/1e7)}],{labels:ks.length<=12,d:0});
      }else chart=`<h3>Daily sales (₹ Cr)</h3>`+(sday&&sday.length?bars(sday.map(r=>dshort(r.DT)),[{cls:'ba',name:'Sales',vals:sday.map(r=>(r.SALE||0)/1e7)}],{labels:sday.length<=12,d:1,every:sday.length>16?Math.ceil(sday.length/10):0}):none(err('sales_daily')));
      $('b-sales').innerHTML=`<div class="tiles" style="--n:4">
        ${tile('b','Co sales PSF / day','₹'+f(CO.ACH_PSF),PS+' sales '+cr(CO.SALE/1e7))}
        ${tile('',bgtLbl+' · Initial / Revised',(noBgt?'–':cr(bgt(CO)/1e7,0))+' / –',bgtNote)}
        ${tile('','Trading stores',f(CO.STORES,0),OLD&&NEW?`Old ${f(OLD.STORES,0)} · New ${f(NEW.STORES,0)}`:'')}
        ${tile(diff!==null&&diff<0?'r':'g','New vs Old PSF',diff===null?'–':(diff>0?'+':'')+f(diff*100,1)+'%',OLD&&NEW?`New ₹${f(NEW.ACH_PSF)} · Old ₹${f(OLD.ACH_PSF)}`:'')}
      </div>
      <div class="tw"><table><thead><tr><th></th><th class="n">Stores</th><th class="n">${esc(PS)} sale</th><th class="n">Sales PSF</th><th class="n">${isMtd?'Month bgt':'Period bgt'} · Initial</th><th class="n">${isMtd?'Month bgt':'Period bgt'} · Revised</th></tr></thead><tbody>
      ${[['Company',CO],['Old stores',OLD],['New stores',NEW]].filter(x=>x[1]).map(([n,r])=>`<tr><td>${n}</td><td class="n">${f(r.STORES,0)}</td><td class="n">${cr(r.SALE/1e7)}</td><td class="n">₹${f(r.ACH_PSF)}</td><td class="n">${noBgt?'–':cr(bgt(r)/1e7,0)}</td><td class="n"><span class="pill n">Not in Snowflake yet</span></td></tr>`).join('')}
      </tbody></table></div>
      <p class="foot-note">Achievement and all budget comparisons use the Revised budget; they appear once MIS publishes it to Snowflake.</p>
      <div class="box">${chart}</div>`;
      $('b-margin').innerHTML=`<div class="tiles" style="--n:3">
        ${tile('b','Co GP PSF / day','₹'+f(CO.GP_PSF,2),PS+' gross margin '+cr(CO.GM/1e7))}
        ${tile('','GM %',pct(CO.GM_PCT),'of '+PS+' sales')}
        ${tile('','GP PSF · Old / New',OLD&&NEW?'₹'+f(OLD.GP_PSF,1)+' / ₹'+f(NEW.GP_PSF,1):'–','per sq ft per day')}
      </div>
      <div class="box"><h3>GP PSF / day by store type (₹)</h3>${OLD&&NEW?bars(['Company','Old stores','New stores'],[{cls:'ba',name:'GP PSF',vals:[CO.GP_PSF,OLD.GP_PSF,NEW.GP_PSF]}],{labels:true,d:2,fmt:x=>f(x,0)}):none()}</div>`;
    }else{$('b-sales').innerHTML=none(err('sales_store'));$('b-margin').innerHTML=none(err('sales_store'));}

    // ---- inventory: net value as of the period end, SCM stock report basis
    const inv=rows('inv_net');
    const G=k=>inv&&inv.find(r=>r.GRP===k&&!r.PLANT);
    const TOT=G('TOTAL'), ST=G('STORES'), DC=G('DC'), HB=G('HUBS');
    const dcs=inv?inv.filter(r=>r.GRP==='DC'&&r.PLANT).sort((a,b)=>b.VAL_CR-a.VAL_CR):[];
    const stockAsOf=dlong(D.stock_date||P.to);
    $('b-inv').innerHTML=TOT?`<div class="tiles" style="--n:4">
        ${tile('b','Net stock value',cr(TOT.VAL_CR,0),'as of '+stockAsOf)}
        ${ST?tile('','Stores',cr(ST.VAL_CR,0),f(ST.PLANTS,0)+' stores'):''}
        ${DC?tile('','DCs',cr(DC.VAL_CR,0),dcs.map(r=>esc(r.PLANT)).join(' · ')):''}
        ${HB?tile('','Hubs',cr(HB.VAL_CR,0),f(HB.PLANTS,0)+' hubs'):''}
      </div>
      <div class="box"><h3>DC net value</h3><div class="tw"><table><thead><tr><th>DC</th><th class="n">Net value</th><th class="n">Qty</th></tr></thead><tbody>
        ${dcs.map(r=>`<tr><td>${esc(r.PLANT)}${r.WM_ADJUSTED?'':' <span class="pill a">interim not removed</span>'}</td><td class="n">${cr(r.VAL_CR,1)}</td><td class="n">${f(r.QTY/1e5,1)} L pcs</td></tr>`).join('')}
      </tbody></table></div>
      <p class="foot-note">Net value at cost (negative stock netted) on ${esc(stockAsOf)}, APP + GM, same basis as the SCM stock report. DC excludes short/excess (loc 44) and the warehouse interim area where Snowflake has warehouse data for that date (DK04 never; others for the last 30 days).</p></div>`:none(err('inv_net'));

    // ---- purchase: PO raised in the period; OTB is always the current plan
    const po=rows('pur_po'), otb=(SNAP&&SNAP.sections.pur_otb&&!SNAP.sections.pur_otb.error)?SNAP.sections.pur_otb.rows:null;
    const PO=po&&po[0];
    const ob=(h,t)=>{const r=otb&&otb.find(x=>x.H===h);return r?`<tr><td>${t}</td><td class="n">${lakhPcs(r.NEG_PCS)}</td><td class="n">${f(r.NEG_CATS,0)}</td><td class="n">${lakhPcs(r.POS_PCS)}</td><td class="n">${f(r.POS_CATS,0)}</td></tr>`:'';};
    const lt=D0(LATEST);
    const nm=new Date(lt.getFullYear(),lt.getMonth()+1,1).toLocaleString('en-IN',{month:'short'}), cm=lt.toLocaleString('en-IN',{month:'short'});
    $('b-pur').innerHTML=`${PO?`<div class="tiles" style="--n:3">
        ${tile('b','PO raised · '+esc(PS),cr(PO.PO_RAISED_GROSS_CR,0),f(PO.POS,0)+' POs')}
        ${tile('','PO raised · net of deletions',cr(PO.PO_RAISED_NET_CR,0),'lines deleted since left out')}
        ${tile('','Deleted since raised',cr(PO.PO_RAISED_GROSS_CR-PO.PO_RAISED_NET_CR,0),'of POs raised in the period')}
      </div>`:none(err('pur_po'))}
      <div class="box"><h3>Open to buy (pieces, major categories) · current</h3>${otb?`<div class="tw"><table><thead><tr><th>Horizon</th><th class="n">Over-bought</th><th class="n">Cats</th><th class="n">Open to buy</th><th class="n">Cats</th></tr></thead><tbody>
        ${ob('CUR_MONTH','This month ('+cm+')')}${ob('NEXT_MONTH','Next month ('+nm+')')}${ob('CUR_QUARTER','Quarter to end')}
        </tbody></table></div><p class="foot-note">From the PRPO OTB plan: budget − GRC − open PO, by expected GRC month. Always the current plan, whatever period is selected.</p>`:none('not loaded')}</div>`;

    // ---- overdue as of the period end
    const od=rows('fa_overdue');
    if(od){const TR=od.find(r=>r.SEG==='TRADING')||{};
      $('b-od').innerHTML=`<p class="foot-note">As of ${esc(dlong(P.to))}.</p><div class="tw"><table><thead><tr><th>Payables</th><th class="n">Outstanding</th><th class="n">Overdue</th><th class="n">Avg days</th></tr></thead><tbody>
        ${['TRADING','NON_TRADING'].map(k=>od.find(r=>r.SEG===k)).filter(Boolean).map(r=>`<tr><td><b>${r.SEG==='TRADING'?'Trading':'Non-trading'}</b></td><td class="n">${cr(r.OUTSTANDING_CR,0)}</td><td class="n">${cr(r.OVERDUE_CR)}</td><td class="n"><span class="pill ${r.WTD_AVG_DAYS_OVERDUE>45?'r':r.WTD_AVG_DAYS_OVERDUE>30?'a':'g'}">${f(r.WTD_AVG_DAYS_OVERDUE,0)} d</span></td></tr>`).join('')}
      </tbody></table></div>
      <div class="box"><h3>Trading overdue by days past due (₹ Cr)</h3>${bars(['1–30','31–60','61–90','>90'],[{cls:'bw',name:'₹ Cr',vals:[TR.OD_0_30,TR.OD_31_60,TR.OD_61_90,TR.OD_GT90]}],{labels:true})}</div>`;
    }else $('b-od').innerHTML=none(err('fa_overdue'));

    // ---- headline KPIs
    const OD=od&&od.find(r=>r.SEG==='TRADING');
    const k=(c,l,v,d,s)=>`<div class="kpi" style="--c:${c}"><div class="l">${l}</div><div class="v num">${v}</div><div class="d">${d}</div><div class="s">${s}</div></div>`;
    const dash=l=>k('var(--muted)',l,'–','No data','');
    $('kpis').innerHTML=[
      CO?k('var(--t-sales)',esc(PS)+' Sales',cr(CO.SALE/1e7,0),'₹'+f(CO.ACH_PSF)+' PSF / day',noBgt?`No budget before ${bgtFrom}`:`Initial bgt ${cr(bgt(CO)/1e7,0)} · Revised pending`):dash(esc(PS)+' Sales'),
      CO?k('var(--t-margin)',esc(PS)+' Gross Margin',cr(CO.GM/1e7,0),'GM '+pct(CO.GM_PCT),'₹'+f(CO.GP_PSF,2)+' GP PSF / day'):dash(esc(PS)+' Gross Margin'),
      OLD&&NEW?k('var(--t-sales)','Old vs New PSF','₹'+f(OLD.ACH_PSF,0)+' / ₹'+f(NEW.ACH_PSF,0),f(OLD.STORES,0)+' old · '+f(NEW.STORES,0)+' new','sales per sq ft per day'):dash('Old vs New PSF'),
      TOT?k('var(--t-inv)','Net Stock Value',cr(TOT.VAL_CR,0),f(TOT.QTY/1e7,2)+' Cr pcs','as of '+stockAsOf):dash('Net Stock Value'),
      ST&&DC?k('var(--t-inv)','Stores / DCs',cr(ST.VAL_CR,0)+' / '+cr(DC.VAL_CR,0),'net value',HB?'hubs '+cr(HB.VAL_CR,0):''):dash('Stores / DCs'),
      PO?k('var(--t-pur)','PO Raised '+esc(PS),cr(PO.PO_RAISED_GROSS_CR,0),f(PO.POS,0)+' POs','net '+cr(PO.PO_RAISED_NET_CR,0)):dash('PO Raised'),
      OD?k('var(--t-fa)','Trading Overdue',cr(OD.OVERDUE_CR,0),f(OD.WTD_AVG_DAYS_OVERDUE,0)+' days avg',`as of ${esc(dshort(P.to))}`):dash('Trading Overdue')
    ].join('');
    drawCharts();
  }

  function getJSON(url){
    return fetch(url,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(async r=>{
      const j=await r.json().catch(()=>({}));
      if(r.status===401){location.href='/';throw new Error('Signing in…');}
      if(!r.ok)throw new Error(r.status===403?'You do not have access to the CEO dashboard. Ask the Pulse admin to grant "cxo.ceo.view".':(j.detail||('Error '+r.status)));
      return j.data;
    });
  }
  function setBusy(on,msg){
    document.querySelectorAll('.pseg button,#pApply').forEach(b=>b.disabled=on);
    if(on){$('status').className='status';$('status').textContent=msg;}
  }
  function showError(e){$('status').className='status err';$('status').textContent=e.message;setBusy(false);}

  function choose(key,from,to){
    document.querySelectorAll('.pseg button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.p===key?'true':'false'));
    $('pCustom').hidden=key!=='custom';
    if(key==='custom'&&!(from&&to))return;   // wait for Apply
    if(key==='mtd'){P=periodFor('mtd');render(SNAP);return;}
    P=key==='custom'?{key,from,to,short:'Period',label:dshort(from)+' '+D0(from).getFullYear()+' – '+dshort(to)+' '+D0(to).getFullYear()}:periodFor(key);
    setBusy(true,'Loading '+P.label+' from Snowflake…');
    getJSON('/api/v1/cxo/ceo/period?from='+P.from+'&to='+P.to).then(d=>{setBusy(false);render(d);}).catch(showError);
  }

  document.querySelectorAll('.pseg button').forEach(b=>b.addEventListener('click',()=>choose(b.dataset.p)));
  $('pApply').addEventListener('click',()=>{
    const a=$('pFrom').value,b=$('pTo').value;
    if(!a||!b){showError(new Error('Pick both a From and a To date.'));return;}
    if(a>b){showError(new Error('The From date must be on or before the To date.'));return;}
    if(b>LATEST){showError(new Error('Data is available up to '+dlong(LATEST)+'. Pick a To date on or before it.'));return;}
    if((D0(b)-D0(a))/864e5>400){showError(new Error('Pick a range of up to 400 days.'));return;}
    choose('custom',a,b);
  });

  setBusy(true,'Loading the latest snapshot…');
  getJSON('/api/v1/cxo/ceo').then(d=>{
    if(!d||!d.sections||!Object.keys(d.sections).length)throw new Error('No snapshot has been built yet.');
    SNAP=d;LATEST=String(d.as_of).slice(0,10);
    $('pTo').max=LATEST;$('pFrom').max=LATEST;$('pFrom').min='2025-04-01';$('pTo').min='2025-04-01';
    $('pTo').value=LATEST;$('pFrom').value=LATEST.slice(0,8)+'01';
    setBusy(false);P=periodFor('mtd');render(SNAP);
  }).catch(showError);
})();
