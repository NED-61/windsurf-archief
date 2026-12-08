/* Windsurf Wedstrijdarchief: zoeken, heats openklappen, grafiek-tooltip en onderlinge vergelijking. Geen externe verzoeken. */
(function () {
  "use strict";
  var root = document.body.getAttribute("data-root") || "";
  var norm = function (s) {
    return (s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  };
  var esc = function (s) {
    return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; });
  };
  /* formulieren die alleen voor de invoervelden zijn (zoeken, fototest) versturen nooit; in plaats van onsubmit="return false",
     want de Content-Security-Policy (.htaccess) staat geen scripts in attributen toe */
  document.addEventListener("submit", function (e) { if (e.target.matches && e.target.matches("form[data-niet-versturen]")) e.preventDefault(); });

  /* ---------- zoeken ---------- */
  var idx = null;
  function index() {
    if (idx || !window.ARCHIEF) return idx;
    idx = {
      r: window.ARCHIEF.r.map(function (x) {
        var sails = norm(x[3]);
        return { id: x[0], name: x[1], hay: " " + norm(x[1] + " " + x[2]) + " ", sails: " " + sails + " " + sails.replace(/[a-z ]/g, " ") + " ", n: x[4], yrs: x[5] };
      }),
      e: window.ARCHIEF.e.map(function (x) { return { id: x[0], name: x[1], year: x[2], hay: " " + norm(x[1] + " " + x[2] + " " + x[3]) + " " }; })
    };
    return idx;
  }
  function search(q) {
    var I = index(); if (!I) return { r: [], e: [] };
    var toks = norm(q).split(" ").filter(Boolean);
    if (!toks.length) return { r: [], e: [] };
    var scoreR = function (x) {
      var s = 0;
      for (var i = 0; i < toks.length; i++) {
        var t = toks[i];
        if (/^\d+$/.test(t)) { if (x.sails.indexOf(" " + t + " ") >= 0) s += 3; else if (x.sails.indexOf(t) >= 0) s += 1; else return 0; }
        else if (x.hay.indexOf(" " + t) >= 0) s += 2;
        else if (x.hay.indexOf(t) >= 0 || x.sails.indexOf(" " + t + " ") >= 0) s += 1;
        else return 0;
      }
      return s + Math.min(x.n, 20) / 100;
    };
    var r = I.r.map(function (x) { return [scoreR(x), x]; }).filter(function (p) { return p[0] > 0; })
      .sort(function (a, b) { return b[0] - a[0] || a[1].name.localeCompare(b[1].name, "nl"); }).map(function (p) { return p[1]; });
    var e = I.e.filter(function (x) { return toks.every(function (t) { return x.hay.indexOf(t) >= 0; }); })
      .sort(function (a, b) { return b.year - a.year; });
    return { r: r, e: e };
  }
  function riderHit(x) { return '<a class="hit" href="' + root + "rider/" + x.id + '.html"><span>' + esc(x.name) + "</span><small>" + x.n + (x.n === 1 ? " start, " : " starts, ") + esc(x.yrs) + "</small></a>"; }
  function eventHit(x) { return '<a class="hit" href="' + root + "wedstrijd/" + x.id + '.html"><span>' + esc(x.name) + "</span><small>" + x.year + "</small></a>"; }

  function attachPopup(form) {
    var input = form.querySelector("input"), pop = form.querySelector(".qs-pop");
    if (!input || !pop) return;
    var sel = -1;
    function render() {
      var q = input.value, res = search(q);
      if (!norm(q)) { pop.hidden = true; return; }
      var h = "";
      if (res.r.length) h += '<div class="grp">Riders</div>' + res.r.slice(0, 7).map(riderHit).join("");
      if (res.e.length) h += '<div class="grp">Wedstrijden</div>' + res.e.slice(0, 4).map(eventHit).join("");
      if (!h) h = '<p class="none">Niets gevonden voor “' + esc(q) + '”. Probeer een achternaam of alleen het nummer van het zeil.</p>';
      else if (res.r.length > 7 || res.e.length > 4) h += '<a class="hit" href="' + root + "zoeken.html?q=" + encodeURIComponent(q) + '"><span>Alle resultaten</span></a>';
      pop.innerHTML = h; pop.hidden = false; sel = -1;
    }
    input.addEventListener("input", render);
    input.addEventListener("focus", function () { if (input.value) render(); });
    input.addEventListener("keydown", function (ev) {
      var links = pop.querySelectorAll("a");
      if (ev.key === "Escape") { pop.hidden = true; return; }
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        if (!links.length) return; ev.preventDefault();
        sel = (sel + (ev.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
        links.forEach(function (a, i) { a.classList.toggle("sel", i === sel); });
      }
      if (ev.key === "Enter") {
        var target = sel >= 0 ? links[sel] : links[0];
        if (target && !pop.hidden) { ev.preventDefault(); location.href = target.href; }
      }
    });
    document.addEventListener("click", function (ev) { if (!form.contains(ev.target)) pop.hidden = true; });
  }
  document.querySelectorAll("form.qs, .hero form.big-search").forEach(attachPopup);

  var qBig = document.getElementById("q-big"), qOut = document.getElementById("q-out");
  if (qBig && qOut) {
    var renderFull = function () {
      var q = qBig.value, res = search(q);
      if (!norm(q)) { qOut.innerHTML = '<p class="muted">Typ een naam, een zeilnummer zoals NED 61, of een wedstrijd.</p>'; return; }
      var h = "";
      if (res.r.length) h += "<section><h2>Riders (" + res.r.length + ")</h2><div class='hits'>" + res.r.slice(0, 100).map(riderHit).join("") + "</div></section>";
      if (res.e.length) h += "<section><h2>Wedstrijden (" + res.e.length + ")</h2><div class='hits'>" + res.e.map(eventHit).join("") + "</div></section>";
      qOut.innerHTML = h || '<p>Niets gevonden voor “' + esc(q) + '”. Probeer een achternaam of alleen het nummer van het zeil.</p>';
    };
    try { var p = new URLSearchParams(location.search).get("q"); if (p) qBig.value = p; } catch (e) {}
    qBig.addEventListener("input", renderFull);
    renderFull();
    qBig.focus();
  }

  /* ---------- heats openklappen ---------- */
  document.querySelectorAll("[data-toggle-all]").forEach(function (b) {
    b.addEventListener("click", function () {
      var ds = document.querySelectorAll("details.elim"), open = Array.prototype.some.call(ds, function (d) { return !d.open; });
      ds.forEach(function (d) { d.open = open; });
      b.textContent = open ? "Alles dichtklappen" : "Alles openklappen";
    });
  });
  if (/^#eliminatie-\d+$/.test(location.hash)) { var d = document.querySelector(location.hash); if (d) d.open = true; }

  /* ---------- grafiek-tooltip ---------- */
  document.querySelectorAll("figure.chart").forEach(function (fig) {
    var tip = fig.querySelector(".tip");
    fig.querySelectorAll(".bar").forEach(function (g) {
      var show = function () {
        var b = g.querySelector(".m").getBoundingClientRect(), f = fig.getBoundingClientRect();
        tip.textContent = g.getAttribute("data-tip"); tip.hidden = false;
        tip.style.left = (b.left - f.left + b.width / 2) + "px"; tip.style.top = (b.top - f.top) + "px";
      };
      g.addEventListener("mouseenter", show); g.addEventListener("focus", show);
      g.addEventListener("mouseleave", function () { tip.hidden = true; }); g.addEventListener("blur", function () { tip.hidden = true; });
    });
  });

  /* ---------- onderling ---------- */
  var A = document.getElementById("duel-a"), B = document.getElementById("duel-b"), out = document.getElementById("duel-out");
  if (A && B && out && window.DUEL) {
    var D = window.DUEL, byName = {}, list = document.getElementById("duel-list");
    var ids = Object.keys(D.p).sort(function (a, b) { return D.p[a].localeCompare(D.p[b], "nl"); });
    ids.forEach(function (id) { byName[norm(D.p[id])] = id; });
    list.innerHTML = ids.map(function (id) { return '<option value="' + esc(D.p[id]) + '"></option>'; }).join("");
    var pick = function (inp) { return byName[norm(inp.value)] || null; };
    var cell = function (r) { return r == null ? "–" : r; };
    var run = function () {
      var a = pick(A), b = pick(B);
      if (!a || !b) { out.innerHTML = '<p class="muted">' + (A.value || B.value ? "Kies twee namen uit de lijst." : "Nog geen riders gekozen.") + "</p>"; return; }
      if (a === b) { out.innerHTML = '<p class="muted">Kies twee verschillende riders.</p>'; return; }
      var rows = [], wa = 0, wb = 0, nv = 0, nk = 0;
      Object.keys(D.u).forEach(function (rid) {
        var u = D.u[rid];
        if (!(a in u.e) || !(b in u.e)) return;
        var ra = u.e[a], rb = u.e[b], w = 0;
        if (ra != null && (rb == null || ra < rb)) w = 1; else if (rb != null && (ra == null || rb < ra)) w = 2;
        if (u.k) nk++; else if (w === 1) wa++; else if (w === 2) wb++;   /* k = te weinig deelnemers: telt niet mee in de stand */
        if (u.v) nv++;
        rows.push({ rid: rid, u: u, ra: ra, rb: rb, w: w });
      });
      rows.sort(function (x, y) { return x.u.d < y.u.d ? 1 : x.u.d > y.u.d ? -1 : 0; });
      if (!rows.length) { out.innerHTML = "<p>" + esc(D.p[a]) + " en " + esc(D.p[b]) + " stonden nog nooit in dezelfde uitslag.</p>"; return; }
      var h = '<p class="duel-sum"><a href="rider/' + a + '.html">' + esc(D.p[a]) + "</a> <b>" + wa + "</b> – <b>" + wb + '</b> <a href="rider/' + b + '.html">' + esc(D.p[b]) + "</a></p>";
      h += '<p class="muted">Aantal keer dat de een vóór de ander eindigde, in ' + rows.length + (rows.length === 1 ? " gezamenlijke uitslag" : " gezamenlijke uitslagen") +
        (nv ? ", waarvan " + nv + (nv === 1 ? " tussenstand" : " tussenstanden") + " (geen einduitslag; de volgorde kan nog veranderd zijn)" : "") + "." +
        (nk ? " " + nk + (nk === 1 ? " kleine uitslag telt" : " kleine uitslagen tellen") + " niet mee in de stand." : "") + "</p>";
      h += '<div class="tbl-wrap"><table class="list"><thead><tr><th scope="col" class="num">Jaar</th><th scope="col">Uitslag</th><th scope="col" class="num">' + esc(D.p[a]) + '</th><th scope="col" class="num">' + esc(D.p[b]) + "</th></tr></thead><tbody>";
      rows.forEach(function (x) {
        h += '<tr><td class="num">' + x.u.y + '</td><td><a href="uitslag/' + x.rid + '.html">' + esc(x.u.t) + "</a>" + (x.u.v ? ' <small class="muted">(tussenstand)</small>' : "") +
          (x.u.k ? ' <small class="muted">(klein, telt niet mee)</small>' : "") + "</td>" +
          '<td class="num' + (x.w === 1 ? " tot" : "") + '">' + cell(x.ra) + '</td><td class="num' + (x.w === 2 ? " tot" : "") + '">' + cell(x.rb) + "</td></tr>";
      });
      out.innerHTML = h + "</tbody></table></div>";
    };
    A.addEventListener("input", run); B.addEventListener("input", run);
    var hid = (location.hash || "").slice(1);
    if (hid && D.p[hid]) { A.value = D.p[hid]; B.focus(); }
    else if (ids.length > 1) {
      /* voorbeeld bij openen: de twee riders met de meeste starts */
      var cnt = {}; Object.keys(D.u).forEach(function (rid) { var ps = Object.keys(D.u[rid].e); ps.forEach(function (p) { cnt[p] = (cnt[p] || 0) + 1; }); });
      var top = Object.keys(cnt).sort(function (x, y) { return cnt[y] - cnt[x]; });
      if (top.length > 1) { A.value = D.p[top[0]]; B.value = D.p[top[1]]; }
    }
    run();
  }

  /* ---------- foto's van de fotodienst (windsurf-foto op de NAS) ----------
     Het fotoblok op een wedstrijdpagina en de strook op de homepage staan verborgen in de html en verschijnen pas als de dienst
     antwoordt. Antwoordt hij niet (NAS uit, funnel uit), dan blijft alles zoals het was. */
  var fotoBase = document.body.getAttribute("data-foto") || "";
  var fotoQ = new URLSearchParams(location.search).get("foto");
  /* ?foto= (een ander adres van de fotodienst testen) alleen voor deze computer of de eigen NAS (zelfde host, andere poort): anders kon
     iedereen een link naar het archief maken die foto's en links van zijn eigen server toont */
  function hostVan(u) { try { var x = new URL(u); return /^https?:$/.test(x.protocol) ? x.hostname : ""; } catch (e) { return ""; } }
  if (fotoQ && (/^(localhost|127\.0\.0\.1|\[::1\])$/.test(hostVan(fotoQ)) || (fotoBase && hostVan(fotoQ) === hostVan(fotoBase))))
    fotoBase = fotoQ.replace(/\/$/, "");   /* een ander adres wordt genegeerd; de teller telt bij ?foto= nog steeds niet (testen) */
  /* wat de fotodienst stuurt, behandelen als vreemde invoer: getallen als getal, links alleen naar de fotodienst zelf */
  function num(x) { x = Math.round(+x); return isFinite(x) && x > 0 ? x : 0; }
  function fotoFetch(pad) {
    var ctl = ("AbortController" in window) ? new AbortController() : null;
    if (ctl) setTimeout(function () { ctl.abort(); }, 8000);
    return fetch(fotoBase + pad, { mode: "cors", signal: ctl ? ctl.signal : undefined }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  function fotoAdres(u) {   /* altijd via fotoBase, ook als APP_URL op de NAS anders staat; iets anders dan een adres op de fotodienst wordt "#" */
    u = String(u || "").replace(/^https?:\/\/[^\/]+/, fotoBase);
    return u.indexOf(fotoBase + "/") === 0 ? u : "#";
  }
  /* klikken op een foto gaat naar de fotopagina van de fotodienst: daar staat hij groot, met wie erop staat en vorige/volgende (geen lightbox; keuze van Max, 22 oktober 2026) */
  function fotoGrid(fotos, cont) {
    cont.innerHTML = fotos.map(function (f) {
      return '<a class="ft" href="' + esc(fotoAdres(f.url)) + '" title="' + esc(f.caption || "") + '">' +
        '<img loading="lazy" src="' + esc(fotoAdres(f.t)) + '" width="' + num(f.tw) + '" height="' + num(f.th) + '" alt="' + esc(f.caption || "Foto") + '"></a>';
    }).join("");
  }
  var fotoSec = document.querySelector(".fotos[data-wedstrijd]");
  if (fotoSec && fotoBase) {
    fotoFetch("/api/wedstrijd/" + encodeURIComponent(fotoSec.getAttribute("data-wedstrijd"))).then(function (j) {
      var up = fotoSec.querySelector(".fotos-upload"); if (up && j.upload_url) up.href = fotoAdres(j.upload_url);
      if (j.n) { fotoGrid(j.fotos, fotoSec.querySelector(".fotos-grid")); fotoSec.querySelector(".fotos-n").textContent = j.n + (j.n === 1 ? " foto" : " foto's"); }
      else fotoSec.querySelector(".fotos-leeg").hidden = false;
      fotoSec.hidden = false;
    }).catch(function () { /* dienst niet bereikbaar: het blok blijft verborgen */ });
  }
  /* riderpagina: alleen foto's waarop de rider getagd is. Een strook met 5 willekeurige; "Alle foto's tonen" klapt ze allemaal uit.
     Geen foto's meer van wedstrijden waarin de rider alleen meevoer (Max, 17 november 2026: daar stonden de foto's van alle andere
     riders van die wedstrijd tussen; van 3 tot 17 november stonden ze er wel bij) */
  var fotoRider = document.querySelector(".fotos-rider[data-rider]");
  if (fotoRider && fotoBase) {
    fotoFetch("/api/rider/" + encodeURIComponent(fotoRider.getAttribute("data-rider"))).then(function (j) {
      var eigen = j.fotos || [], n = num(j.n) || eigen.length;
      if (!eigen.length) return;
      var naam = fotoRider.getAttribute("data-naam") || "deze rider";
      function schud(l) { l = l.slice(); for (var i = l.length - 1; i > 0; i--) { var k = Math.floor(Math.random() * (i + 1)), t = l[i]; l[i] = l[k]; l[k] = t; } return l; }
      var strook = fotoRider.querySelector(".fotos-strook"), alles = fotoRider.querySelector(".fotos-alles"), meer = fotoRider.querySelector(".fotos-meer");
      fotoGrid(schud(eigen).slice(0, 5), strook);
      fotoRider.querySelector(".fotos-n").textContent = n + (n === 1 ? " foto" : " foto's");
      fotoRider.querySelector(".fotos-uitleg").textContent = (n === 1 ? "De foto" : "Foto's") + " waarop " + naam + " getagd is.";
      if (eigen.length > 5) {
        meer.hidden = false;
        meer.addEventListener("click", function () {
          if (!alles.getAttribute("data-klaar")) {
            var d = document.createElement("div"); d.className = "fotos-grid"; alles.appendChild(d); fotoGrid(eigen, d);
            alles.setAttribute("data-klaar", "1");
          }
          var open = alles.hidden;
          alles.hidden = !open; strook.hidden = open; meer.textContent = open ? "Minder tonen" : "Alle foto's tonen";
        });
      }
      fotoRider.hidden = false;
    }).catch(function () { /* dienst niet bereikbaar: het blok blijft verborgen */ });
  }

  /* riderpagina: filter op discipline; een jaar zonder zichtbare starts verdwijnt ook */
  var dfilter = document.querySelector(".dfilter");
  if (dfilter) dfilter.addEventListener("click", function (e) {
    var b = e.target.closest("button[data-d]"); if (!b) return;
    var d = b.getAttribute("data-d");
    Array.prototype.forEach.call(dfilter.querySelectorAll("button"), function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
    Array.prototype.forEach.call(document.querySelectorAll(".rider-yr"), function (sec) {
      var vis = 0;
      Array.prototype.forEach.call(sec.querySelectorAll("tr[data-d]"), function (tr) { var ok = !d || tr.getAttribute("data-d") === d; tr.hidden = !ok; if (ok) vis++; });
      sec.hidden = !vis;
    });
  });
  var fotoAlle = document.querySelector(".fotos-alle");
  if (fotoAlle && fotoBase) {
    var fotoUit = document.querySelector(".fotos-uit"), fotoWed = document.querySelector(".fotos-wedstrijden");
    fotoFetch("/api/nieuw?n=60").then(function (j) {
      if (j.n) { fotoGrid(j.fotos, fotoAlle.querySelector(".fotos-grid")); fotoAlle.hidden = false; }
      return fotoFetch("/api/telling");
    }).then(function (telling) {
      var namen = {};
      (window.ARCHIEF ? window.ARCHIEF.e : []).forEach(function (x) { namen[x[0]] = { name: x[1], year: x[2] }; });
      var rows = Object.keys(telling).map(function (slug) { return { slug: slug, n: num(telling[slug]), name: (namen[slug] || {}).name || slug, year: num((namen[slug] || {}).year) }; })
        .sort(function (a, b) { return b.year - a.year || a.name.localeCompare(b.name, "nl"); });
      if (!rows.length) { if (fotoUit) { fotoUit.textContent = "Er zijn nog geen foto's geplaatst. Heb jij er? Voeg ze toe."; fotoUit.hidden = false; } return; }
      fotoWed.querySelector(".evs").innerHTML = rows.map(function (r) {
        return '<li class="ev"><div class="ev-h"><a class="ev-name" href="wedstrijd/' + esc(r.slug) + '.html#fotos">' + esc(r.name) + '</a><span class="ev-meta">' + r.year + " · " + r.n + (r.n === 1 ? " foto" : " foto's") + "</span></div></li>";
      }).join("");
      fotoWed.hidden = false;
    }).catch(function () { if (fotoUit) fotoUit.hidden = false; });
  }
  /* ---------- startpagina: elke dag een ander verhaal bovenaan, met de kop van de drie volgende eronder (zonder script blijft de eerste staan) ---------- */
  var dagnr = Math.floor(Date.now() / 864e5), uitgelicht = document.querySelector(".uitgelicht");
  if (uitgelicht) {
    var vs = Array.prototype.slice.call(uitgelicht.children);
    vs.forEach(function (_, i) { var v = vs[(dagnr + i) % vs.length]; v.className = i ? "kort" : ""; v.hidden = i > 3; uitgelicht.appendChild(v); });
  }
  var fotoNieuw = document.querySelector(".fotos-nieuw");
  if (fotoNieuw && fotoBase) {
    /* vijf foto's, om de beurt uit de wedstrijden met nieuwe foto's, elke dag andere; de lege vakken staan er meteen, dan verspringt de pagina niet */
    var strook = fotoNieuw.querySelector(".fotos-grid"), vak = '<figure><span class="ft"></span><figcaption>&nbsp;</figcaption></figure>';
    strook.innerHTML = vak + vak + vak + vak + vak; fotoNieuw.hidden = false;
    fotoFetch("/api/nieuw?n=60").then(function (j) {
      var per = {}, slugs = [], kies = [], namen = {}, i;
      (j.fotos || []).forEach(function (f) { if (!per[f.wedstrijd]) { per[f.wedstrijd] = []; slugs.push(f.wedstrijd); } per[f.wedstrijd].push(f); });
      slugs.forEach(function (s) { var d = dagnr % per[s].length; per[s] = per[s].slice(d).concat(per[s].slice(0, d)); });
      for (i = 0; kies.length < 5 && i < 5; i++) slugs.forEach(function (s) { if (per[s][i] && kies.length < 5) kies.push(per[s][i]); });
      if (!kies.length) { fotoNieuw.hidden = true; return; }
      (window.ARCHIEF ? window.ARCHIEF.e : []).forEach(function (x) { namen[x[0]] = x[1]; });
      fotoGrid(kies, strook);
      Array.prototype.slice.call(strook.children).forEach(function (a, k) {
        var fig = document.createElement("figure"), cap = document.createElement("figcaption"), s = kies[k].wedstrijd;
        strook.replaceChild(fig, a); fig.appendChild(a); fig.appendChild(cap);
        if (namen[s]) { var l = document.createElement("a"); l.href = "wedstrijd/" + encodeURIComponent(s) + ".html"; l.textContent = namen[s]; cap.appendChild(l); }
      });
    }).catch(function () { fotoNieuw.hidden = true; });
  }

  /* ---------- bezoekersteller (windsurf-foto, app/teller.py; plan in docs/bezoekersplan.md) ----------
     Eén klein bericht per paginaweergave: pad, verwijzer en schermbreedte. Geen cookies, niets bewaard op het apparaat, geen IP-adres
     opgeslagen. Alleen op https (niet bij een build die je lokaal opent) en niet bij ?foto= (testen); tellen mag de pagina nooit hinderen. */
  if (fotoBase && !fotoQ && location.protocol === "https:") {
    try {
      var telMsg = JSON.stringify({ p: location.pathname, r: document.referrer || "", w: (window.screen && screen.width) || 0 });
      if (!(navigator.sendBeacon && navigator.sendBeacon(fotoBase + "/api/tel", telMsg)))
        fetch(fotoBase + "/api/tel", { method: "POST", body: telMsg, keepalive: true, mode: "no-cors" });
    } catch (e) { /* niets */ }
  }
})();
