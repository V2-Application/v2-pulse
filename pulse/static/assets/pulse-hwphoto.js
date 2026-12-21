/* pulse-hwphoto.js - 18-Dec-2026 Udit Malik (B&M > HO WAREHOUSE: "in PHOTO I have the path \\file\...\<article>.jpg in a
   shared folder, I want to display the photo"). The PHOTO column of the HO WAREHOUSE reports (PULSE.V_HO_WH_INVENTORY)
   holds /api/v1/ho-warehouse/photo/<fab|acc|body>/<article>; the server sends that file from the share
   (pulse/modules/hw_photo.py). This add-on shows such a cell as a thumbnail (the server's 96 px preview, ?w=96), click = the big photo (Esc / click closes),
   no file = "No photo". Only cells whose text is that link are touched, on dynamic report pages. No data change.
   Loaded from static/index.html: <script defer src="/assets/pulse-hwphoto.js?v=..."></script>. Undo: remove that tag. */
(function () {
  var PFX = "/api/v1/ho-warehouse/photo/";
  var css = document.createElement("style");
  css.textContent =
    "td.hwp{font-size:0!important;color:transparent!important;padding:2px 6px!important;text-align:center!important;white-space:nowrap}" +
    "td.hwp img.hwp-th{display:inline-block!important;height:44px;width:44px;object-fit:cover;border-radius:4px;border:1px solid #d0d7e2;cursor:zoom-in;vertical-align:middle;background:#f3f5f9}" +
    "td.hwp.hwp-none img.hwp-th{display:none}" +
    "td.hwp.hwp-none::after{content:'No photo';font-size:11px;color:#8a94a6}" +
    "#hwp-pop{position:fixed;inset:0;z-index:9999;background:rgba(15,23,42,.78);display:flex;align-items:center;justify-content:center;cursor:zoom-out}" +
    "#hwp-pop figure{margin:0;text-align:center}" +
    "#hwp-pop img{max-width:92vw;max-height:84vh;border-radius:6px;box-shadow:0 10px 40px rgba(0,0,0,.5);background:#fff}" +
    "#hwp-pop figcaption{color:#fff;font:600 13px system-ui,sans-serif;margin-top:8px}";
  document.head.appendChild(css);

  function popup(src, label) {
    var old = document.getElementById("hwp-pop"); if (old) old.remove();
    var ov = document.createElement("div"); ov.id = "hwp-pop";
    var fig = document.createElement("figure"), im = document.createElement("img"), cap = document.createElement("figcaption");
    im.src = src; im.alt = label; cap.textContent = label;
    fig.appendChild(im); fig.appendChild(cap); ov.appendChild(fig);
    function close() { ov.remove(); document.removeEventListener("keydown", key); }
    function key(e) { if (e.key === "Escape") close(); }
    ov.addEventListener("click", close); document.addEventListener("keydown", key);
    document.body.appendChild(ov);
  }

  function paint(td, url) {
    var img = td.querySelector("img.hwp-th");
    if (img && img.getAttribute("data-u") === url) return;
    td.classList.add("hwp"); td.classList.remove("hwp-none");
    if (!img) {
      img = document.createElement("img"); img.className = "hwp-th"; img.loading = "lazy"; img.alt = "photo";
      img.addEventListener("error", function () { td.classList.add("hwp-none"); });
      img.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        popup(img.getAttribute("data-u"), "ARTICLE " + img.getAttribute("data-u").split("/").pop());
      });
      td.appendChild(img);
    }
    img.setAttribute("data-u", url); img.src = url + "?w=96"; img.title = "Click to enlarge";   // small preview; the click shows the original
  }

  function scan() {
    if (location.pathname.indexOf("/reports/dynamic/") !== 0) return;
    var cells = document.querySelectorAll("main td");
    for (var i = 0; i < cells.length; i++) {
      var td = cells[i], t = "";
      for (var n = td.firstChild; n; n = n.nextSibling) if (n.nodeType === 3 || (n.nodeType === 1 && n.tagName !== "IMG")) t += n.textContent;
      t = t.trim();
      if (t.indexOf(PFX) === 0 && /^[a-z]+\/\d{10,18}$/.test(t.slice(PFX.length))) paint(td, t);
      else if (td.classList.contains("hwp")) { td.classList.remove("hwp", "hwp-none"); var im = td.querySelector("img.hwp-th"); if (im) im.remove(); }
    }
  }

  var queued = false;
  function schedule() { if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; scan(); }); } }
  new MutationObserver(schedule).observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  schedule();
})();
