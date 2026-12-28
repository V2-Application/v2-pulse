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
