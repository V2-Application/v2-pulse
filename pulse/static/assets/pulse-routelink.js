/* 28-Dec-2026 (user: "actual road route will be hyperlink, on click open the webpage"): the hub masters STORE FULL DETAILS (ACTUAL ROAD
   ROUTE) and HUB TO STORE VEHICLE JOURNEY (MAP LINK) - a cell holding a web address shows "Open route" and opens it in a new tab, as in
   the Excel. React writes the plain text back when the page / sort / filter changes, so the table is watched and linked again. */
(function(){
  var PAGE=/^\/masters\/view\/hub-mst-(store-details|vehicle-journey)\/?$/,queued=false;
  function stop(e){e.stopPropagation()}   // no cell selection / full-row pop-up from a click on the link
  function run(){
    queued=false;
    if(!PAGE.test(location.pathname))return;
    document.querySelectorAll('table.data tbody td').forEach(function(td){
      var n=td.firstChild;
      if(!n||n!==td.lastChild||n.nodeType!==3)return;
      var u=n.nodeValue.trim();
      if(!/^https?:\/\/\S+$/i.test(u))return;
      var a=document.createElement('a');
      a.href=u;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Open route';a.title='Open the route in Google Maps';
      a.style.cssText='color:#1d4ed8;text-decoration:underline;cursor:pointer';
      ['mousedown','click','dblclick'].forEach(function(t){a.addEventListener(t,stop)});
      td.textContent='';td.appendChild(a);
    });
  }
  function queue(){if(!queued){queued=true;requestAnimationFrame(run)}}
  function start(){new MutationObserver(queue).observe(document.body,{childList:true,subtree:true,characterData:true});queue()}
  if(document.body)start();else document.addEventListener('DOMContentLoaded',start);
})();
