/* 28-Dec-2026 (user: "add the dowload option"): VEHICLE TAT (master scm-vehicle-tat) - a download icon beside the table's Columns
   button. The page's own export button sits in the header and scrolls out of sight; this one presses it, so search, filters and the
   visible columns are handled exactly as there.
   Same icon in the table a KPI card opens: Excel of that table as shown (picked tab, all its rows - the app loads up to 500). */
(function(){
  var CODE='scm-vehicle-tat';
  function top(){return document.querySelector('a[href*="/masters/'+CODE+'/export"]')}
  var SVG='<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg>';
  var MON={Jan:'01',Feb:'02',Mar:'03',Apr:'04',May:'05',Jun:'06',Jul:'07',Aug:'08',Sep:'09',Oct:'10',Nov:'11',Dec:'12'};
  function val(td,num){var v=td.textContent.trim(),m;if(v==='\u2014')return'';if(num)return v.replace(/[,%]/g,'');   // the % sign is in the heading
    return(m=/^(\d{2})-([A-Z][a-z]{2})-(\d{4})$/.exec(v))&&MON[m[2]]?m[3]+'-'+MON[m[2]]+'-'+m[1]:v}
  async function card(sec){
    var t=sec.querySelector('table'),ths=t?[].slice.call(t.querySelectorAll('thead th')):[];
    if(!t||!window.__pulseXlsxBook){window.alert('No rows to download.');return}
    var num=ths.map(function(h){return h.classList.contains('num')}),tab=sec.querySelector('.chip[aria-pressed="true"]');
    var name=sec.getAttribute('aria-label').split(' \u00b7 ')[0]+(tab?' - '+tab.textContent.replace(/\s*\(.*\)\s*$/,''):'');
    var R=[].map.call(t.querySelectorAll('tbody tr'),function(tr){return [].map.call(tr.children,function(td,i){return val(td,num[i])})});
    var blob=await window.__pulseXlsxBook([{name:name,h:ths.map(function(h){return h.textContent.trim()}),R:R}]),d=new Date();
    var a=document.createElement('a');a.href=URL.createObjectURL(blob);
    a.download='VEHICLE TAT - '+name+' '+d.getFullYear()+('0'+(d.getMonth()+1)).slice(-2)+('0'+d.getDate()).slice(-2)+'.xlsx';
    document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(a.href)},6e4);
  }
  function placeCard(){
    if(location.pathname.indexOf('/masters/view/'+CODE)<0||!top())return;   // no export button on the page = no export right
    document.querySelectorAll('main section button[aria-label="Close details"]').forEach(function(x){
      if(x.parentNode.querySelector('.px-tat-cdl'))return;
      var b=document.createElement('button');b.type='button';b.className='btn btn-sm px-tat-cdl';b.setAttribute('aria-label','Download this table');
      b.title='Download this table as Excel';b.innerHTML=SVG;
      b.addEventListener('click',function(){card(b.closest('section')).catch(function(e){window.alert('Download failed: '+(e&&e.message||e))})});
      x.parentNode.insertBefore(b,x)})
  }
  function placeOne(){   // the one-liner dashboard (pulse/vtat), beside Favourite
    if(document.querySelector('.px-tat-one'))return;
    var f=null;document.querySelectorAll('main button').forEach(function(b){if(!f&&/^\s*Favourite/.test(b.textContent))f=b});if(!f)return;
    var a=document.createElement('a');a.href='/vehicle-tat-oneliner';a.className='btn btn-sm px-tat-one';a.style.whiteSpace='nowrap';a.textContent='One-liner dashboard';
    f.parentNode.insertBefore(a,f)}
  function place(){
    var old=document.querySelector('.px-tat-dl');
    if(location.pathname.indexOf('/masters/view/'+CODE)<0){if(old)old.remove();var o1=document.querySelector('.px-tat-one');if(o1)o1.remove();return}
    placeOne();
    if(old||!top())return;
    var cols=null;document.querySelectorAll('main button').forEach(function(b){if(!cols&&/^\s*Columns\s*\d*\s*$/.test(b.textContent)&&b.getAttribute('role')!=='tab')cols=b});
    if(!cols)return;
    var host=cols.parentNode,ref=cols;
    if(getComputedStyle(host).display.indexOf('flex')<0&&host.parentNode){ref=host;host=host.parentNode}   // the button's popover wrapper
    var b=document.createElement('button');b.type='button';b.className='btn btn-sm px-tat-dl';b.setAttribute('aria-label','Download Excel');
    b.title='Download all vehicles that match your search and filters as Excel';
    b.innerHTML=SVG;
    b.addEventListener('click',function(){var a=top();if(a)a.click()});
    host.insertBefore(b,ref.nextSibling);
  }
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;place();placeCard()},300)}).observe(document.documentElement,{childList:true,subtree:true});
})();
/* 29-Dec-2026 (user: "need to add filter option in vehicle TAT report"): a filter row above the VEHICLE TAT table - exit dates, month, DC,
   own / hired, transporter, size, statuses, vehicle no. It sets the page's own ?f= filters, so the chips, Clear all, column funnels,
   paging, Excel download and the KPI cards all follow. Each list shows only values left by the other filters and the search box. */
(function(){
  var CODE='scm-vehicle-tat',RE=/^\/masters\/view\/scm-vehicle-tat\/?$/i,ID='px-tat-fl';
  var SEL=[['MONTH_NAME','MONTH'],['SHIP_POINT','SHIP POINT (DC)'],['FLEET','OWN / HIRED'],['TPT','TRANSPORTER'],['LORRY_SIZE','LORRY SIZE'],['VEH_STATUS','VEH STATUS'],['TAT_STATUS','TAT STATUS']];
  var DT=[['gte','EXIT DT FROM'],['lte','EXIT DT TO']],MINE=SEL.map(function(s){return s[0]}).concat('EXIT_DT','VEHICLE_NO');
  var MON={JAN:1,FEB:2,MAR:3,APR:4,MAY:5,JUN:6,JUL:7,AUG:8,SEP:9,OCT:10,NOV:11,DEC:12},cache={},last='';
  var css=document.createElement('style');css.textContent='#'+ID+'{display:flex;flex-wrap:wrap;align-items:flex-end;gap:8px 10px;margin:0 0 8px}'+
    '#'+ID+' label{display:flex;flex-direction:column;gap:2px;font-size:11px;font-weight:600;color:var(--text-2,#555)}'+
    '#'+ID+' select,#'+ID+' input{height:30px;min-width:112px;max-width:190px;padding:2px 6px;font-size:12.5px;color:var(--text,#222);background:var(--surface,#fff);border:1px solid var(--border-strong,#bbb);border-radius:6px}'+
    '#'+ID+' .on{border-color:var(--brand,#2563eb);box-shadow:0 0 0 1px var(--brand,#2563eb);font-weight:600}#'+ID+' button{height:30px}';
  document.head.appendChild(css);
  function getF(){try{var a=JSON.parse(new URL(location.href).searchParams.get('f')||'[]');return Array.isArray(a)?a:[]}catch(e){return[]}}
  function getQ(){return(new URL(location.href).searchParams.get('q')||'').trim()}
  function setF(a){var u=new URL(location.href);if(a.length)u.searchParams.set('f',JSON.stringify(a));else u.searchParams.delete('f');u.searchParams.delete('page');
    history.pushState(history.state,'',u.toString());try{window.dispatchEvent(new PopStateEvent('popstate',{state:history.state}))}catch(e){location.href=u.toString()}sync()}
  function mkey(v){var m=/^([A-Z]{3})\D*(\d{2,4})$/.exec(String(v).toUpperCase());return m&&MON[m[1]]?(+m[2]%100)*100+MON[m[1]]:0}
  function vals(col){
    var u='/api/v1/masters/'+CODE+'/values?column='+col,o=getF().filter(function(x){return x.col!==col}),q=getQ();
    if(o.length)u+='&filters='+encodeURIComponent(JSON.stringify(o));if(q)u+='&search='+encodeURIComponent(q);
    if(!cache[u])cache[u]=fetch(u,{credentials:'same-origin',headers:{Accept:'application/json'}}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}).then(function(j){return j.data||[]}).catch(function(e){delete cache[u];throw e});
    return cache[u]}
  function picked(f,col){var a=f.filter(function(x){return x.col===col});if(!a.length)return'';
    var x=a[0],v=x.op==='in'&&x.value.length===1?String(x.value[0]):x.op==='eq'?String(x.value):null;return a.length===1&&v!==null?v:'__more'}
  function build(){
    var row=document.createElement('div');row.id=ID;row.setAttribute('role','group');row.setAttribute('aria-label','Filters');
    function add(t,el){var l=document.createElement('label'),s=document.createElement('span');s.textContent=t;l.appendChild(s);l.appendChild(el);row.appendChild(l)}
    DT.forEach(function(d){var i=document.createElement('input');i.type='date';i.setAttribute('data-op',d[0]);
      i.addEventListener('change',function(){var a=getF().filter(function(x){return!(x.col==='EXIT_DT'&&x.op===d[0])});if(i.value)a.push({col:'EXIT_DT',op:d[0],value:i.value});setF(a)});add(d[1],i)});
    SEL.forEach(function(s){var e=document.createElement('select');e.setAttribute('data-col',s[0]);e.innerHTML='<option value="">All</option>';
      e.addEventListener('change',function(){if(e.value==='__more')return;var a=getF().filter(function(x){return x.col!==s[0]});if(e.value)a.push({col:s[0],op:'in',value:[e.value]});setF(a)});add(s[1],e)});
    var v=document.createElement('input');v.type='search';v.placeholder='e.g. HR55';v.setAttribute('data-veh','1');
    v.addEventListener('change',function(){var a=getF().filter(function(x){return x.col!=='VEHICLE_NO'});if(v.value.trim())a.push({col:'VEHICLE_NO',op:'contains',value:v.value.trim()});setF(a)});add('VEHICLE NO.',v);
    var c=document.createElement('button');c.type='button';c.className='btn btn-sm';c.textContent='Clear filters';
    c.addEventListener('click',function(){setF(getF().filter(function(x){return MINE.indexOf(x.col)<0}))});row.appendChild(c);
    return row}
  function fill(e,f){
    var col=e.getAttribute('data-col'),cur=picked(f,col),key=location.search;e.setAttribute('data-key',key);
    vals(col).then(function(L){
      if(e.getAttribute('data-key')!==key)return;   // the filters moved on while this list was loading
      L=L.slice();if(cur&&cur!=='__more'&&!L.some(function(x){return String(x.value)===cur}))L.push({value:cur,count:0});
      L.sort(function(a,b){return col==='MONTH_NAME'?mkey(b.value)-mkey(a.value):String(a.value).localeCompare(String(b.value),undefined,{numeric:true})});
      e.textContent='';function opt(v,t){var o=document.createElement('option');o.value=v;o.textContent=t;e.appendChild(o)}
      opt('','All');if(cur==='__more')opt('__more','Several (column filter)');
      L.forEach(function(x){opt(String(x.value),x.value+' ('+Number(x.count||0).toLocaleString('en-IN')+')')});e.value=cur;
    }).catch(function(){});
    e.classList.toggle('on',!!cur)}
  function sync(){
    var row=document.getElementById(ID);if(!row)return;last=location.search;var f=getF();
    row.querySelectorAll('input[data-op]').forEach(function(i){var x=f.filter(function(y){return y.col==='EXIT_DT'&&y.op===i.getAttribute('data-op')})[0];
      if(document.activeElement!==i||!x)i.value=x?String(x.value).slice(0,10):'';i.classList.toggle('on',!!x)});
    var v=row.querySelector('[data-veh]'),vf=f.filter(function(y){return y.col==='VEHICLE_NO'});
    if(document.activeElement!==v||!vf.length)v.value=vf.length===1&&typeof vf[0].value==='string'?vf[0].value:'';v.classList.toggle('on',!!vf.length);
    row.querySelectorAll('select').forEach(function(e){fill(e,f)});
    row.querySelector('button').disabled=!f.some(function(x){return MINE.indexOf(x.col)>=0})}
  function place(){
    var row=document.getElementById(ID);
    if(!RE.test(location.pathname)){if(row)row.remove();return}
    var tb=document.querySelector('main#main div.toolbar')||document.querySelector('main div.toolbar');if(!tb)return;
    if(!row||row.nextElementSibling!==tb){if(!row)row=build();tb.insertAdjacentElement('beforebegin',row);sync()}
    else if(last!==location.search)sync()}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;place()},200)}).observe(document.documentElement,{childList:true,subtree:true});
  window.addEventListener('popstate',function(){setTimeout(place,0)});
})();
