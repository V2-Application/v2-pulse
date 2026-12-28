/* 28-Dec-2026 (user: RDC PRD Dashboard, table "RDC x aging bucket": "download option is not showing ... and the filter ... all columns
   should be wrapped ... the window section renamed to TOTAL"). The bundle's pivot table has no download icon and no column filters.
   For the tables listed in R this adds: Download Excel (the rows on screen), a filter on every column heading, a compact layout that
   fits all columns, and TOTAL instead of "Window". A Sub-Total row adds up the rows left by the column filters / "Find a row".
   Only for pivots with ONE row level whose measures add up across rows (an HU sits in one RDC). Add rules to R to reuse.
   28-Dec-2026 (user: "exact format, colour" of HUB PRD Dashboard > "Hub x aging bucket (HU)"): flat:{...} shows the pivot in that table's
   look - one heading row (0-1 days HU, 2-3 days HU ... TTL HU, then Qty, then value), one Total row, heading sorts, the buckets over
   3 days light red (px-red of pulse-misxl.js). Later (user: "only three conditions 0-1, 2-3, 4+ days, all columns wrapped"): join = pivot
   buckets added up into one column (an HU has one age, so its buckets do not overlap). Later (user: "remove the qty section", side by side with DCLA status): the
   report's pivot has HUs and Value only; the title without Qty is accepted too. Every heading on two lines. The app's own pivot stays underneath, hidden, and feeds it; Sub-Total only while filtered. */
(function(){
  var R=[{rep:'31231ff6-59d7-42e9-91e8-1a3dc7a01da3',title:/^RDC x aging bucket \(HUs(, Qty)? and Value\)$/,total:'TOTAL',tip:'total of all days',
    flat:{ms:[['HU count','HU'],['Qty','Qty'],['Value','value']],join:{re:/^(4-7|8\+)/,name:'4+ days'},red:/^4\+/}}];
  var ST={},SO={},pop=null; // SO: rule index -> {key,dir} (flat view's sort)
  // ST: rule index -> {column key -> {ex:{value:1}} | {min,max}}
  var css=document.createElement('style');css.textContent=
    'section.px-pv table:not(.px-fl){width:100%}section.px-pv table.px-fl{width:100%}section.px-pv table.px-fl th,section.px-pv table.px-fl td{padding-left:4px !important;padding-right:4px !important}section.px-pv.px-pv-flat table:not(.px-fl){display:none}'+
    'table.px-fl th button.px-fl-s{border:0;background:none;padding:0;margin:0;font:inherit;color:inherit;text-align:inherit;cursor:pointer;white-space:inherit}table.px-fl .px-pv-f{display:flex;margin:3px 0 0 0}table.px-fl th.num .px-pv-f{margin-left:auto}'+
    'section.px-pv table:not(.px-fl) th,section.px-pv table:not(.px-fl) td{padding:5px 5px !important;font-size:11.5px !important;letter-spacing:0 !important}'+
    'section.px-pv table:not(.px-fl) th{white-space:normal !important;min-width:0 !important;line-height:1.25;vertical-align:bottom}'+
    'section.px-pv table td.num{font-variant-numeric:tabular-nums}'+
    'section.px-pv tr.px-pv-off{display:none}'+
    '.px-pv-f{display:flex;margin:3px 0 0 auto;padding:1px;border:0;background:none;color:inherit;opacity:.55;cursor:pointer;border-radius:3px}'+
    'th[rowspan]>.px-pv-f{margin-left:0}'+
    '.px-pv-f:hover,.px-pv-f:focus-visible{opacity:1}.px-pv-f.on{opacity:1;color:var(--brand)}.px-pv-f.on svg{fill:currentColor}'+
    '.px-pv-pop{position:fixed;z-index:200;width:210px;padding:10px;font-size:12.5px;background:var(--surface);color:var(--text);border:1px solid var(--border-strong);border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,.18)}'+
    '.px-pv-pop b{display:block;margin-bottom:6px}.px-pv-pop label{display:flex;gap:7px;align-items:center;padding:3px 0}.px-pv-pop .input{height:28px;min-height:28px;width:100%;font-size:12.5px;padding:0 8px}'+
    '.px-pv-pop .row{display:flex;justify-content:space-between;margin-top:9px}';
  (document.head||document.documentElement).appendChild(css);
  var FI='<svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" aria-hidden="true"><path d="M3 5h18l-7 8.5V20l-4-2v-4.5z"/></svg>';
  var DI='<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 21h14"/></svg>';
  function own(el){var s='';[].forEach.call(el.childNodes,function(n){if(!(n.classList&&n.classList.contains('px-pv-f')))s+=n.textContent});return s.trim()}
  function parse(t){var m=/^(\D*?)(-?[\d,]*\d(?:\.\d+)?)(.*)$/.exec(String(t).trim());if(!m)return null;var n=Number(m[2].replace(/,/g,''));return isNaN(n)?null:{n:n,pre:m[1],suf:m[3],dec:(m[2].split('.')[1]||'').length}}
  function val(td){var p=parse(td.textContent);return p?p.n:null}
  function setText(el,t){if(el.textContent!==t){var n=el.firstChild;if(n&&n.nodeType===3&&el.childNodes.length===1)n.nodeValue=t;else el.textContent=t}}

  /* columns of the table, left to right: {key,label,th,num} */
  function model(sec){
    var t=sec.querySelector('table:not(.px-fl)');if(!t||!t.tHead||t.tHead.rows.length<2)return null; // never our own flat table: after a dashboard filter the app puts its new table behind it
    var hr=t.tHead.rows,g=hr[hr.length-2],m=hr[hr.length-1],first=t.tHead.querySelector('th[rowspan]');if(!first)return null;
    var cols=[{key:'row',label:own(first),th:first}],bands=[];
    [].forEach.call(g.cells,function(th){if(th===first)return;for(var i=0;i<th.colSpan;i++)bands.push(own(th))});
    [].forEach.call(m.cells,function(th,i){var b=bands[i]||'';cols.push({key:b+'|'+own(th),label:(b+' '+own(th)).trim(),th:th,num:true})});
    var rows=[].filter.call(t.tBodies[0]?t.tBodies[0].rows:[],function(r){return r.cells.length===cols.length&&!r.classList.contains('px-pv-sub')});
    return{t:t,cols:cols,total:rows[0]||null,rows:rows.slice(1),last:g.cells[g.cells.length-1]}}
  function active(f){return!!f&&(f.ex?Object.keys(f.ex).length>0:f.min!=null||f.max!=null)}
  function pass(M,F,r){return M.cols.every(function(c,i){var f=F[c.key];if(!active(f))return true;
    if(f.ex)return!f.ex[r.cells[i].textContent.trim()];
    var v=val(r.cells[i]);return v!=null&&(f.min==null||v>=f.min)&&(f.max==null||v<=f.max)})}

  /* SUB-TOTAL row right under the Total row = the rows left by the column filters / "Find a row"; Total stays the app's own figure.
     The row is ours: model() skips it, and it is put back in place if the app redraws around it. */
  function subtotal(M){
    var vis=M.rows.filter(function(r){return!r.classList.contains('px-pv-off')}),f=M.t.querySelector('tr.px-pv-sub');
    if(!M.total){if(f)f.remove();return}
    var out=['Sub-Total'];
    for(var i=1;i<M.cols.length;i++){var s=0,any=null,dec=0;vis.forEach(function(r){var p=parse(r.cells[i].textContent);if(p){any=p;s+=p.n;dec=Math.max(dec,p.dec)}});
      out.push(any?any.pre+s.toLocaleString('en-IN',{minimumFractionDigits:dec,maximumFractionDigits:dec})+any.suf:'—')}
    var key=out.join('|');if(f&&f.__k===key&&M.total.nextSibling===f)return;
    if(!f){f=document.createElement('tr');f.className='px-pv-sub'}
    f.__k=key;f.textContent='';
    out.forEach(function(v,i){var d=document.createElement('td');d.textContent=v;d.className=i?'num':'';d.style.cssText='font-weight:700;white-space:nowrap;background:var(--brand-soft);border-bottom:1px solid var(--border-strong)'+(i?(i%3===1?';border-left:1px solid var(--border-strong)':''):';position:sticky;left:0;z-index:1');f.appendChild(d)});
    M.total.parentNode.insertBefore(f,M.total.nextSibling)}

  /* the flat view: order of the pivot's columns and their headings */
  function flat(M,rule){var J=rule.flat.join,n=1,out=[{is:[0],key:'row',label:M.cols[0].label}];
    rule.flat.ms.forEach(function(m){var tot=null,j=null;M.cols.forEach(function(c,i){var k=c.key.split('|');if(!i||k[1]!==m[0])return;n++;
      if(k[0]===rule.total)tot={is:[i],key:c.key,num:true,label:'TTL\n'+(m[1]==='value'?'Value':m[1])};
      else if(J&&J.re.test(k[0])){if(j)j.is.push(i);else out.push(j={is:[i],key:'join|'+m[0],num:true,label:J.name+'\n'+m[1],red:rule.flat.red.test(J.name)})}
      else out.push({is:[i],key:c.key,num:true,label:k[0].toLowerCase()+'\n'+m[1],red:rule.flat.red.test(k[0])})});if(tot)out.push(tot)});
    return n===M.cols.length?out:null}
  function one(s){return s.replace(/\n/g,' ')}
  function fval(r,c){var s=null;c.is.forEach(function(i){var v=val(r.cells[i]);if(v!==null)s=(s||0)+v});return s}
  function ftext(r,c){if(c.is.length===1)return r.cells[c.is[0]].textContent.trim();
    var s=0,any=null,dec=0;c.is.forEach(function(i){var p=parse(r.cells[i].textContent);if(p){any=p;s+=p.n;dec=Math.max(dec,p.dec)}});
    return any?any.pre+s.toLocaleString('en-IN',{minimumFractionDigits:dec,maximumFractionDigits:dec})+any.suf:'\u2014'}
  function passJoin(C,F,r){return C.every(function(c){var f=F[c.key];if(c.is.length<2||!active(f))return true;var v=fval(r,c);return v!==null&&(f.min==null||v>=f.min)&&(f.max==null||v<=f.max)})}
  function filtered(sec,F){var q=sec.querySelector('input');return!!(q&&!q.closest('table')&&q.value.trim())||Object.keys(F).some(function(k){return active(F[k])})}
  function drawFlat(sec,rule,ri,M,F){
    var C=flat(M,rule),old=sec.querySelector('table.px-fl');
    if(!C||!M.total){if(old)old.remove();sec.classList.remove('px-pv-flat');return}
    var so=SO[ri],on=filtered(sec,F),rows=M.rows.filter(function(r){return!r.classList.contains('px-pv-off')});
    if(so){var sc=C.filter(function(c){return c.key===so.key})[0];if(sc)rows.sort(function(a,b){
      var x=sc.num?fval(a,sc):ftext(a,sc),y=sc.num?fval(b,sc):ftext(b,sc);
      if(x===null)return y===null?0:1;if(y===null)return-1;return(x<y?-1:x>y?1:0)*so.dir})}
    var sub=M.t.querySelector('tr.px-pv-sub'),all=[M.total].concat(on&&sub?[sub]:[],rows);
    var key=JSON.stringify([so,C,C.map(function(c){return active(F[c.key])}),all.map(function(r){return[].map.call(r.cells,function(d){return d.textContent.trim()})})]);
    sec.classList.add('px-pv-flat');bar(sec,ri,on);
    if(old&&old.__k===key&&old.parentNode===M.t.parentNode)return;
    var t=document.createElement('table');t.className='data compact xl tree px-fl';t.__k=key;
    var hr=t.createTHead().insertRow();
    C.forEach(function(c){var th=document.createElement('th'),b=document.createElement('button'),f=document.createElement('button'),s=so&&so.key===c.key;
      th.scope='col';th.className=(c.num?'num':'')+(c.red?' px-red':'');
      th.style.cssText=c.num?'cursor:pointer;white-space:pre-line;top:0;min-width:58px':'cursor:pointer;white-space:nowrap;top:0;left:0;z-index:3;min-width:52px';
      th.setAttribute('aria-sort',s?(so.dir>0?'ascending':'descending'):'none');
      b.type='button';b.className='px-fl-s';b.textContent=c.label+(s?(so.dir>0?' \u25B2':' \u25BC'):'');b.title='Sort by '+one(c.label);
      th.addEventListener('click',function(){SO[ri]=s&&so.dir===(c.num?1:-1)?null:{key:c.key,dir:s?-so.dir:c.num?-1:1};scan()});
      f.type='button';f.className='px-pv-f'+(active(F[c.key])?' on':'');f.innerHTML=FI;f.__key=c.key;f.title='Filter '+one(c.label);f.setAttribute('aria-label',f.title);
      f.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();open(f,sec,rule,ri,one(c.label))});
      th.appendChild(b);th.appendChild(f);hr.appendChild(th)});
    var tb=t.createTBody();
    all.forEach(function(r){var tr=tb.insertRow(),head=r===M.total||r===sub;if(head)tr.style.cssText='font-weight:700;background:var(--surface-2)';
      C.forEach(function(c){var d=tr.insertCell(),go=r!==sub&&c.is.length===1;d.textContent=ftext(r,c);
        if(c.num){d.className='num'+(c.red?' px-red':'');d.style.cssText='white-space:nowrap'+(go?';cursor:pointer':'');if(go)d.addEventListener('click',function(){r.cells[c.is[0]].click()})}
        else d.style.cssText='position:sticky;left:0;white-space:nowrap;background:var(--'+(head?'surface-2':'surface')+')'+(head?'':';padding-left:8px')})});
    if(old)old.remove();M.t.parentNode.appendChild(t)}
  /* the pivot's toolbar: no open / close buttons (one level only), Reset filters as in the Hub table */
  function bar(sec,ri,on){var q=sec.querySelector('input');if(!q)return;var box=q.closest('.flex-wrap');if(!box)return;
    box.querySelectorAll('button').forEach(function(b){if(/^(Expand|Collapse) all$/.test(b.textContent.trim())&&b.style.display!=='none')b.style.display='none'});
    [].forEach.call(box.querySelectorAll('span'),function(s){if(!s.children.length&&/^Click a cell for its details; click/.test(s.textContent))setText(s,'heading sorts')});
    var r=box.querySelector('.px-fl-r');
    if(!r){r=document.createElement('button');r.type='button';r.className='btn btn-sm px-fl-r';r.textContent='Reset filters';
      r.addEventListener('click',function(){ST[ri]={};var i=sec.querySelector('input');if(i&&i.value){Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(i,'');i.dispatchEvent(new Event('input',{bubbles:true}))}close();scan()});
      var n=q;while(n.parentNode!==box)n=n.parentNode;box.insertBefore(r,n.nextSibling)}
    if(r.disabled===on)r.disabled=!on}

  function apply(sec,rule,ri){
    sec.classList.add('px-pv');
    var M=model(sec);if(!M){var ofl=sec.querySelector('table.px-fl');if(ofl)ofl.remove();return} // app is loading / no rows: do not keep old figures on screen
    var F=ST[ri]||(ST[ri]={});
    // "Window" -> TOTAL (heading, tooltips and the clicked-cell text)
    if(own(M.last)==='Window'){setText(M.last,rule.total);M.cols.forEach(function(c){if(c.key.indexOf('Window|')===0){c.key=rule.total+c.key.slice(6);c.label=rule.total+c.label.slice(6)}})}
    M.cols.forEach(function(c){if(/total of the months$/.test(c.th.title))c.th.title=c.th.title.replace(/total of the months$/,rule.tip)});
    var st=sec.querySelector('[aria-live] strong');if(st&&/ · Window · /.test(st.textContent))setText(st,st.textContent.replace(' · Window · ',' · '+rule.total+' · '));
    // filter icons
    M.cols.forEach(function(c){var b=c.th.querySelector('.px-pv-f');
      if(!b){b=document.createElement('button');b.type='button';b.className='px-pv-f';b.innerHTML=FI;c.th.appendChild(b);
        b.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();open(b,sec,rule,ri)})}
      b.__key=c.key;var on=active(F[c.key]);if(b.classList.contains('on')!==on)b.classList.toggle('on',on);
      var l='Filter '+c.label;if(b.title!==l){b.title=l;b.setAttribute('aria-label',l)}});
    var FC=rule.flat&&flat(M,rule);
    M.rows.forEach(function(r){var off=!pass(M,F,r)||!!FC&&!passJoin(FC,F,r);if(r.classList.contains('px-pv-off')!==off)r.classList.toggle('px-pv-off',off)});
    subtotal(M);
    if(rule.flat)drawFlat(sec,rule,ri,M,F);
    // download
    var h=sec.querySelector('header');if(h&&!h.querySelector('.px-pv-xl')){var d=document.createElement('button');d.type='button';d.className='btn btn-sm btn-ghost btn-icon px-pv-xl';
      d.setAttribute('aria-label','Download Excel');d.title='Download this table (the rows on screen) as Excel';d.innerHTML=DI;
      d.addEventListener('click',function(e){e.preventDefault();e.stopPropagation();download(sec,rule)});h.appendChild(d)}}

  function download(sec,rule){var M=model(sec);if(!M||!window.__pulseXlsx)return;
    var fl=rule.flat&&sec.querySelector('table.px-fl');
    if(fl)return window.__pulseXlsx((sec.getAttribute('aria-label')||'data').replace(/\s*\(.*$/,'').replace(/[^\w-]+/g,'_'),{columns:flat(M,rule).map(function(c){return{label:one(c.label)}}),
      rows:[].map.call(fl.tBodies[0].rows,function(r){return[].map.call(r.cells,function(td,i){var t=td.textContent.trim();if(!i)return t;var p=parse(t);return p?p.n:null})})});
    var rows=M.rows.filter(function(r){return!r.classList.contains('px-pv-off')});var sub=M.t.querySelector('tr.px-pv-sub');if(sub)rows.unshift(sub);if(M.total)rows.unshift(M.total);
    window.__pulseXlsx((sec.getAttribute('aria-label')||'data').replace(/\s*\(.*$/,'').replace(/[^\w-]+/g,'_'),{columns:M.cols.map(function(c){return{label:c.label}}),
      rows:rows.map(function(r){return[].map.call(r.cells,function(td,i){var t=td.textContent.trim();if(!i)return t;var p=parse(t);return p?(p.pre.trim()||p.suf.trim()?t:p.n):null})})})}

  function close(){if(pop){pop.remove();pop=null}}
  function open(btn,sec,rule,ri,name){
    var again=pop&&pop.__key===btn.__key;close();if(again)return;
    var M=model(sec),F=ST[ri],i=-1;if(!M)return;M.cols.forEach(function(c,j){if(c.key===btn.__key)i=j});
    var c=i<0?rule.flat&&(flat(M,rule)||[]).filter(function(x){return x.key===btn.__key})[0]:M.cols[i];if(!c)return;var f=F[c.key]||{},p=document.createElement('div');p.className='px-pv-pop';p.__key=c.key;p.setAttribute('role','dialog');p.setAttribute('aria-label','Filter '+c.label);
    var b=document.createElement('b');b.textContent=name||c.label;p.appendChild(b);var get;
    if(!c.num){var boxes=[],vals=M.rows.map(function(r){return r.cells[0].textContent.trim()});
      Object.keys(f.ex||{}).forEach(function(v){if(vals.indexOf(v)<0)vals.push(v)});
      vals.sort().forEach(function(v){var l=document.createElement('label'),x=document.createElement('input');x.type='checkbox';x.checked=!(f.ex&&f.ex[v]);l.appendChild(x);l.appendChild(document.createTextNode(v));p.appendChild(l);boxes.push([v,x])});
      get=function(){var ex={};boxes.forEach(function(a){if(!a[1].checked)ex[a[0]]=1});return{ex:ex}}}
    else{var mk=function(t,v){var l=document.createElement('label'),s=document.createElement('span'),x=document.createElement('input');s.textContent=t;s.style.width='34px';x.className='input';x.inputMode='decimal';x.value=v==null?'':v;l.appendChild(s);l.appendChild(x);p.appendChild(l);return x},a=mk('Min',f.min),z=mk('Max',f.max);
      var n=function(x){var v=x.value.replace(/[,\s]/g,'');return v===''||isNaN(Number(v))?null:Number(v)};get=function(){return{min:n(a),max:n(z)}}}
    var row=document.createElement('div');row.className='row';
    [['Clear','btn btn-sm btn-ghost',function(){delete F[c.key]}],['OK','btn btn-sm btn-primary',function(){F[c.key]=get()}]].forEach(function(q){var k=document.createElement('button');k.type='button';k.className=q[1];k.textContent=q[0];k.addEventListener('click',function(){q[2]();close();scan()});row.appendChild(k)});
    p.appendChild(row);p.addEventListener('keydown',function(e){if(e.key==='Escape'){close();btn.focus()}else if(e.key==='Enter'&&e.target.tagName==='INPUT'){F[c.key]=get();close();scan()}});
    document.body.appendChild(p);pop=p;
    var r=btn.getBoundingClientRect();p.style.left=Math.max(8,Math.min(r.left-20,innerWidth-p.offsetWidth-8))+'px';
    p.style.top=(r.bottom+6+p.offsetHeight>innerHeight?Math.max(8,r.top-6-p.offsetHeight):r.bottom+6)+'px';
    var i0=p.querySelector('input');if(i0)i0.focus({preventScroll:true})}
  document.addEventListener('mousedown',function(e){if(pop&&!pop.contains(e.target)&&!(e.target.closest&&e.target.closest('.px-pv-f')))close()},true);
  window.addEventListener('scroll',function(e){if(pop&&!(e.target.nodeType===1&&pop.contains(e.target)))close()},true);

  function scan(){R.forEach(function(rule,ri){if(location.pathname.indexOf(rule.rep)<0){if(ST[ri]){delete ST[ri];delete SO[ri];close()}return}
    document.querySelectorAll('section.card').forEach(function(sec){if(rule.title.test(sec.getAttribute('aria-label')||''))apply(sec,rule,ri)})})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;scan()},80)}).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
})();
/* 28-Dec-2026 (user: "subtotal option ?" on "RDC x aging bucket from original date (HUs)"): the bundle's matrix has no Total row for
   unique counts. Adds one for the tables in T = sum of the rows shown, so it follows the dashboard filters. Only where the rows do not
   overlap (an HU sits in one RDC). It is a <tfoot> of its own, outside what the app draws. */
(function(){
  var T=[{rep:'31231ff6-59d7-42e9-91e8-1a3dc7a01da3',title:'RDC x aging bucket from original date (HUs)'}];
  function num(s){s=s.replace(/,/g,'').trim();return s!==''&&!isNaN(Number(s))?Number(s):null}
  function draw(sec){var t=sec.querySelector('table');if(!t||!t.tHead||!t.tBodies[0])return;
    var n=t.tHead.rows[0].cells.length,rows=[].filter.call(t.tBodies[0].rows,function(r){return r.cells.length===n}),f=t.querySelector('tfoot.px-mt');
    var own=/\\/.test(t.tHead.rows[0].cells[0].textContent); // the matrix heading is "RDC \ Aging bucket"; the "show as table" view has its own layout
    var out=['Total'],ok=own&&rows.length>0;
    for(var i=1;ok&&i<n;i++){var s=0;for(var j=0;j<rows.length;j++){var x=rows[j].cells[i].textContent.trim();if(x==='')continue;var v=num(x);if(v===null){ok=false;break}s+=v}out.push(s.toLocaleString('en-IN'))}
    if(!ok){if(f)f.remove();return}
    var key=out.join('|');if(f&&f.__k===key&&f.parentNode.lastChild===f)return;
    if(!f){f=document.createElement('tfoot');f.className='px-mt'}
    f.__k=key;f.textContent='';var tr=document.createElement('tr');
    out.forEach(function(v,i){var d=document.createElement('td');d.textContent=v;d.style.cssText='font-weight:700;background:var(--surface-2);border-top:1px solid var(--border-strong)'+(i?'':';position:sticky;left:0');if(i)d.className='num';tr.appendChild(d)});
    f.appendChild(tr);t.appendChild(f)}
  function scan(){T.forEach(function(r){if(location.pathname.indexOf(r.rep)<0)return;
    document.querySelectorAll('section.card').forEach(function(s){if(s.getAttribute('aria-label')===r.title)draw(s)})})}
  var pend=0;new MutationObserver(function(){if(pend)return;pend=1;setTimeout(function(){pend=0;scan()},80)}).observe(document.documentElement,{childList:true,subtree:true,characterData:true});
})();
