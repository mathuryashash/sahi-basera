/* Sahi Basera web app. Plain JS, no build step.
   Data: tries live /api first, falls back to sample_api/*.json.
   Config: window.SAHI_CONFIG = {mode: "auto" | "live" | "sample"} (before this script),
   or ?mode=sample in the URL. */
(function () {
  "use strict";
  var CFG = Object.assign({ mode: "auto", apiBase: "/api", sampleBase: "sample_api" }, window.SAHI_CONFIG || {});
  var qm = new URLSearchParams(location.search).get("mode");
  if (qm) CFG.mode = qm;

  var T = {
    en: {
      tagline: "Which shelters likely have room, from the shelter board's own headcounts",
      gapTitle: "Listed beds vs most ever seen",
      findTitle: "Find shelters near me",
      useLocation: "Use my location",
      locDefault: "No location yet. Using central Delhi. Tap the map to set a spot.",
      locGot: "Using your location.",
      locMap: "Using the spot you tapped.",
      locFail: "Could not get location. Using central Delhi. Tap the map to set a spot.",
      people: "People",
      replay: "Replay a past night",
      tonight: "Latest night",
      nearTitle: "3 nearest shelters",
      mapTitle: "Map",
      mapHint: "Tap the map to move your spot.",
      askTitle: "Ask",
      askPlaceholder: "Example: Where can 2 people go tonight near Kashmere Gate?",
      askBtn: "Ask",
      listen: "Listen",
      call: "Call",
      noPhone: "No phone listed",
      listed: "Listed capacity",
      seen: "Most seen in one night",
      lastNight: "Last night count",
      likely: "Likely room",
      lastRep: "last reported",
      callFirst: "call first",
      never: "never reports",
      stale: "Old report",
      conf: { high: "High confidence", medium: "Medium confidence", low: "Low confidence" },
      km: "km away",
      approx: "Location approximate",
      alertNone: "No active cold wave alert from IMD right now.",
      alertPrefix: "Cold alert",
      gapNote: "Shelters listed: {n}. Without a recent report: {s}. Updated: {u}.",
      gapLead: "Listed {l}, most seen {p}",
      loading: "Loading...",
      noResults: "No shelters found.",
      asking: "Thinking...",
      askFail: "Could not get an answer. Try again.",
      modeFallback: "Answer from the plain rules (no AI model).",
      modeBedrock: "Answer written by AI from the data below.",
      sampleMode: "Showing saved sample data, not live.",
      replayNote: "Replay: showing how things looked on {d}.",
      disclaimer: "These are likely places, not promises. Counts come from the shelter board and can be old. Always call the shelter first. In an emergency call 112.",
      noteVoice: "Voice for this language is not available on this device.",
      unit: "beds",
      dash: "none",
      headline: "Delhi lists {l} beds. The most ever seen in one night: {p}.",
      headlineSub: "Sum of each shelter's own busiest night in the shelter board's report. Source: Delhi Urban Shelter Improvement Board.",
      showMore: "Show {n} more",
      showLess: "Show fewer",
      fewer: "One fewer person",
      more: "One more person",
      demoLabel: "Cold wave demo: replay a real cold night",
      demoHelp: "DEMO only. Replays the night of {d} (IMD recorded cold wave in Delhi on 11 to 15 Jan 2026) with that night's real shelter counts. It is not a live alert.",
      demoBanner: "DEMO REPLAY: night of {d}. Not live. Real cold wave night, real shelter counts from that night.",
      demoNeedsApi: "Demo needs the live API.",
      shelterNo: "Shelter",
      types: {}
    },
    hi: {
      tagline: "शेल्टर बोर्ड की अपनी गिनती से पता चलता है कि कहाँ जगह हो सकती है",
      gapTitle: "लिखे गए बिस्तर बनाम सबसे ज़्यादा देखे गए",
      findTitle: "मेरे पास के शेल्टर",
      useLocation: "मेरी लोकेशन इस्तेमाल करें",
      locDefault: "लोकेशन नहीं मिली। मध्य दिल्ली मानी गई है। जगह चुनने के लिए नक्शे पर टैप करें।",
      locGot: "आपकी लोकेशन इस्तेमाल हो रही है।",
      locMap: "आपके चुने हुए स्थान का इस्तेमाल हो रहा है।",
      locFail: "लोकेशन नहीं मिली। मध्य दिल्ली मानी गई है। नक्शे पर टैप करें।",
      people: "लोग",
      replay: "पिछली रात देखें",
      tonight: "आख़िरी रात",
      nearTitle: "सबसे पास के 3 शेल्टर",
      mapTitle: "नक्शा",
      mapHint: "अपनी जगह बदलने के लिए नक्शे पर टैप करें।",
      askTitle: "पूछें",
      askPlaceholder: "जैसे: कश्मीरी गेट के पास 2 लोग आज रात कहाँ जा सकते हैं?",
      askBtn: "पूछें",
      listen: "सुनें",
      call: "फ़ोन करें",
      noPhone: "फ़ोन नंबर नहीं है",
      listed: "लिखी हुई क्षमता",
      seen: "एक रात में सबसे ज़्यादा देखे गए",
      lastNight: "आख़िरी रात की गिनती",
      likely: "शायद जगह",
      lastRep: "आख़िरी रिपोर्ट",
      callFirst: "पहले फ़ोन करें",
      never: "रिपोर्ट कभी नहीं आती",
      stale: "पुरानी रिपोर्ट",
      conf: { high: "भरोसा ज़्यादा", medium: "भरोसा मध्यम", low: "भरोसा कम" },
      km: "किमी दूर",
      approx: "लोकेशन अनुमानित",
      alertNone: "IMD की ओर से अभी कोई शीत लहर चेतावनी नहीं है।",
      alertPrefix: "ठंड की चेतावनी",
      gapNote: "कुल शेल्टर: {n}। हाल की रिपोर्ट के बिना: {s}। अपडेट: {u}।",
      gapLead: "लिखे {l}, सबसे ज़्यादा देखे {p}",
      loading: "लोड हो रहा है...",
      noResults: "कोई शेल्टर नहीं मिला।",
      asking: "सोच रहे हैं...",
      askFail: "जवाब नहीं मिला। फिर कोशिश करें।",
      modeFallback: "जवाब सीधे नियमों से बना है (AI मॉडल नहीं)।",
      modeBedrock: "जवाब AI ने नीचे दिए आँकड़ों से लिखा है।",
      sampleMode: "सेव किया हुआ नमूना डेटा दिख रहा है, लाइव नहीं।",
      replayNote: "रीप्ले: {d} की रात का हाल दिख रहा है।",
      disclaimer: "ये संभावित जगहें हैं, पक्का वादा नहीं। गिनती शेल्टर बोर्ड से आती है और पुरानी हो सकती है। जाने से पहले ज़रूर फ़ोन करें। आपात स्थिति में 112 पर फ़ोन करें।",
      noteVoice: "इस डिवाइस पर इस भाषा की आवाज़ उपलब्ध नहीं है।",
      unit: "बिस्तर",
      dash: "कोई नहीं",
      headline: "दिल्ली में {l} बिस्तर लिखे हैं। एक रात में सबसे ज़्यादा देखे गए: {p}।",
      headlineSub: "हर शेल्टर की अपनी सबसे भरी रात का जोड़, शेल्टर बोर्ड की रिपोर्ट से। स्रोत: दिल्ली शहरी आश्रय सुधार बोर्ड।",
      showMore: "{n} और दिखाएँ",
      showLess: "कम दिखाएँ",
      fewer: "एक व्यक्ति कम",
      more: "एक व्यक्ति और",
      demoLabel: "शीत लहर डेमो: असली ठंडी रात दोबारा देखें",
      demoHelp: "सिर्फ़ डेमो। {d} की रात दिखाता है (IMD ने 11 से 15 जनवरी 2026 को दिल्ली में शीत लहर दर्ज की) और उस रात की असली शेल्टर गिनती। यह लाइव चेतावनी नहीं है।",
      demoBanner: "डेमो रीप्ले: {d} की रात। लाइव नहीं। असली शीत लहर की रात, उस रात की असली शेल्टर गिनती।",
      demoNeedsApi: "डेमो के लिए लाइव API चाहिए।",
      shelterNo: "शेल्टर",
      types: { "Tent": "टेंट", "Porta Cabin": "पोर्टा केबिन", "Rcc Building": "पक्की इमारत", "Summer Shelters": "गर्मी के शेल्टर", "Special Drive": "विशेष अभियान", "Temporary Building": "अस्थायी इमारत" }
    }
  };

  var DEMO_DATE = "2026-01-13"; // a real IMD cold wave night, covered by the saved January 2026 shelter report
  var DELHI = { lat: 28.6139, lon: 77.209 };
  var S = {
    lang: localStorage.getItem("sb_lang") || (/^hi/i.test(navigator.language || "") ? "hi" : "en"),
    pos: { lat: DELHI.lat, lon: DELHI.lon },
    shelters: [], summary: null, alerts: null,
    live: false, date: "", demo: false, showAll: false, lastAnswer: null, map: null, layer: null, me: null, locKey: "locDefault"
  };

  var $ = function (id) { return document.getElementById(id); };
  var t = function (k) { return T[S.lang][k]; };
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function fmt(s, o) { return s.replace(/\{(\w+)\}/g, function (_, k) { return o[k]; }); }
  function num(n) { return n == null ? "-" : Number(n).toLocaleString(S.lang === "hi" ? "hi-IN" : "en-IN"); }

  /* ---------- data layer ---------- */
  function getJSON(url, opts) {
    return fetch(url, opts).then(function (r) {
      if (!r.ok) throw new Error(url + " " + r.status);
      return r.json();
    });
  }
  function detectMode() {
    if (CFG.mode === "sample") return Promise.resolve(false);
    if (CFG.mode === "live") return Promise.resolve(true);
    return getJSON(CFG.apiBase + "/summary").then(function () { return true; }, function () { return false; });
  }
  function demoQ(first) { return S.demo ? (first ? "?" : "&") + "demo=cold" : ""; }
  function load(name, live, query) {
    if (live) return getJSON(CFG.apiBase + "/" + name + (query || demoQ(true)));
    return getJSON(CFG.sampleBase + "/" + name + ".json");
  }

  /* ---------- replay (sample mode computes it client side) ---------- */
  function asOf(sh, date) {
    if (!date) return sh;
    var h = (sh.history || []).filter(function (r) { return r.date <= date; });
    var nights = h.filter(function (r) { return r.night != null; });
    var o = Object.assign({}, sh);
    if (!nights.length) {
      o.peak_seen = 0; o.last_night = null; o.last_reported = null; o.likely_room = 0; o.stale = true; o.confidence = "low";
      return o;
    }
    var last = nights[nights.length - 1];
    o.peak_seen = Math.max.apply(null, nights.map(function (r) { return r.night; }));
    o.last_night = last.night;
    o.last_reported = last.date;
    o.likely_room = Math.max(0, o.peak_seen - o.last_night);
    var days = (Date.parse(date) - Date.parse(last.date)) / 864e5;
    o.stale = days > 2;
    if (o.stale) o.confidence = "low";
    return o;
  }
  function hav(a, b, c, d) {
    var r = Math.PI / 180, x = (c - a) * r, y = (d - b) * r;
    var h = Math.sin(x / 2) * Math.sin(x / 2) + Math.cos(a * r) * Math.cos(c * r) * Math.sin(y / 2) * Math.sin(y / 2);
    return 12742 * Math.asin(Math.sqrt(h));
  }
  function localNearest() {
    return S.shelters.filter(function (s) { return s.lat != null && s.lon != null; })
      .map(function (s) {
        var o = asOf(s, S.date);
        o.distance_km = hav(S.pos.lat, S.pos.lon, s.lat, s.lon);
        return o;
      })
      .filter(function (s) { return !s.stale && s.likely_room > 0; })
      .sort(function (a, b) { return a.distance_km - b.distance_km; })
      .slice(0, 5);
  }

  /* ---------- render ---------- */
  function applyStatic() {
    document.documentElement.lang = S.lang;
    document.querySelectorAll("[data-i18n]").forEach(function (n) { n.textContent = t(n.getAttribute("data-i18n")); });
    document.querySelectorAll("[data-i18n-aria]").forEach(function (n) { n.setAttribute("aria-label", t(n.getAttribute("data-i18n-aria"))); });
    $("demo-help").textContent = fmt(t("demoHelp"), { d: DEMO_DATE });
    var banner = $("demo-banner");
    banner.hidden = !S.demo;
    banner.textContent = S.demo ? fmt(t("demoBanner"), { d: DEMO_DATE }) : "";
    $("date").disabled = S.demo;
    document.querySelectorAll("[data-i18n-ph]").forEach(function (n) { n.placeholder = t(n.getAttribute("data-i18n-ph")); });
    $("lang-hi").setAttribute("aria-pressed", S.lang === "hi");
    $("lang-en").setAttribute("aria-pressed", S.lang === "en");
    $("loc-status").textContent = t(S.locKey);
    var dm = $("datamode");
    var msgs = [];
    if (!S.live) msgs.push(t("sampleMode"));
    if (S.date) msgs.push(fmt(t("replayNote"), { d: S.date }));
    dm.hidden = !msgs.length;
    dm.textContent = msgs.join(" ");
  }

  function renderAlert() {
    var a = $("alert");
    a.hidden = false;
    a.textContent = "";
    var al = S.alerts;
    if (al && al.active && al.items && al.items.length) {
      a.className = al.demo ? "alert demo" : "alert";
      al.items.slice(0, 2).forEach(function (i) {
        var p = el("div", null, t("alertPrefix") + ": " + (i.district || "") + " " + (i.type || "") + ". " + (i.text || ""));
        a.appendChild(p);
      });
    } else {
      a.className = "alert none";
      a.textContent = t("alertNone");
    }
  }

  function barRow(label, value, max, cls) {
    var r = el("div", "barrow");
    var l = el("div", "lbl");
    l.appendChild(el("span", null, label));
    l.appendChild(el("b", null, num(value)));
    r.appendChild(l);
    var b = el("div", "bar " + cls);
    var i = el("i");
    i.style.width = Math.max(1, Math.round(100 * value / max)) + "%";
    b.appendChild(i);
    r.appendChild(b);
    return r;
  }
  function renderGap() {
    var g = $("gap"), sm = S.summary;
    g.textContent = "";
    if (!sm) { g.textContent = t("loading"); return; }
    var list = sm.capacity_listed, peak = sm.peak_seen_total;
    $("headline").textContent = fmt(t("headline"), { l: num(list), p: num(peak) });
    $("headline-sub").textContent = t("headlineSub");
    g.appendChild(el("div", "big", fmt(t("gapLead"), { l: num(list), p: num(peak) })));
    var bars = el("div", "bars");
    var max = Math.max(list, peak, 1);
    bars.appendChild(barRow(t("listed"), list, max, "listed"));
    bars.appendChild(barRow(t("seen"), peak, max, "seen"));
    g.appendChild(bars);
    $("gap-note").textContent = fmt(t("gapNote"), { n: num(sm.shelters_listed), s: num(sm.stale_count), u: S.demo ? "DEMO " + DEMO_DATE : (sm.source_updated_text || sm.updated_at || "-") });
  }

  function card(s) {
    var c = el("article", "shelter");
    var kick = [t("shelterNo") + " " + s.ns_code];
    if (s.type) kick.push(t("types")[s.type] || s.type);
    if (s.agency) kick.push(s.agency);
    c.appendChild(el("div", "kicker", kick.join(" \u00b7 ")));
    c.appendChild(el("h3", null, s.name));
    var meta = [];
    if (s.distance_km != null) meta.push(s.distance_km.toFixed(1) + " " + t("km"));
    if (s.address) meta.push(s.address);
    c.appendChild(el("div", "meta", meta.join(" | ")));
    if (s.geo_approx) c.appendChild(el("div", "meta", t("approx")));

    var room = el("div", "room");
    var rr = s.last_reported ? s.last_reported : t("never");
    room.appendChild(document.createTextNode(t("likely") + ": "));
    room.appendChild(el("b", null, s.stale && !s.last_reported ? t("dash") : num(s.likely_room)));
    room.appendChild(document.createTextNode(" (" + t("lastRep") + " " + rr + ", " + t("callFirst") + ")"));
    c.appendChild(room);

    var b = el("span", "badge " + s.confidence, (t("conf")[s.confidence] || s.confidence));
    c.appendChild(b);
    if (s.stale) c.appendChild(el("span", "stale", "  " + t("stale")));

    var mx = Math.max(s.capacity_listed || 0, s.peak_seen || 0, 1);
    var bars = el("div", "bars");
    bars.style.marginTop = "10px";
    bars.appendChild(barRow(t("listed"), s.capacity_listed || 0, mx, "listed"));
    bars.appendChild(barRow(t("seen"), s.peak_seen || 0, mx, "seen"));
    c.appendChild(bars);
    c.appendChild(el("div", "meta", t("lastNight") + ": " + num(s.last_night)));

    if (s.phone) {
      var a = el("a", "btn primary", t("call") + " " + s.phone);
      a.href = "tel:" + String(s.phone).replace(/[^\d+]/g, "");
      c.appendChild(a);
    } else {
      c.appendChild(el("div", "meta", t("noPhone")));
    }
    return c;
  }
  function renderCards(list) {
    var box = $("cards");
    box.textContent = "";
    if (!list.length) { box.appendChild(el("p", "note", t("noResults"))); return; }
    var shown = S.showAll ? list : list.slice(0, 3);
    shown.forEach(function (s) { box.appendChild(card(s)); });
    var more = $("more");
    more.hidden = list.length <= 3;
    more.textContent = S.showAll ? t("showLess") : fmt(t("showMore"), { n: list.length - 3 });
  }

  /* ---------- map ---------- */
  function initMap() {
    if (!window.L) return;
    S.map = L.map("map").setView([S.pos.lat, S.pos.lon], 11);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18, attribution: "&copy; OpenStreetMap contributors"
    }).addTo(S.map);
    S.layer = L.layerGroup().addTo(S.map);
    S.map.on("click", function (e) {
      S.pos = { lat: e.latlng.lat, lon: e.latlng.lng };
      S.locKey = "locMap";
      applyStatic();
      refreshNearest();
    });
  }
  function drawMap(near) {
    if (!S.map) return;
    S.layer.clearLayers();
    var nearCodes = {};
    near.forEach(function (s) { nearCodes[s.ns_code] = 1; });
    S.shelters.forEach(function (s0) {
      if (s0.lat == null) return;
      var s = asOf(s0, S.date);
      var isNear = nearCodes[s.ns_code];
      var color = isNear ? "#ffb020" : (s.stale ? "#64748b" : "#60a5fa");
      var m = L.circleMarker([s.lat, s.lon], { radius: isNear ? 11 : 6, color: "#0b0f17", weight: 2, fillColor: color, fillOpacity: 0.95 });
      var pop = el("div");
      pop.appendChild(el("b", null, s.ns_code + " " + s.name));
      pop.appendChild(el("div", null, t("likely") + ": " + num(s.likely_room) + " (" + t("lastRep") + " " + (s.last_reported || t("never")) + ")"));
      pop.appendChild(el("div", null, t("callFirst")));
      m.bindPopup(pop);
      m.addTo(S.layer);
    });
    S.me = L.circleMarker([S.pos.lat, S.pos.lon], { radius: 9, color: "#fff", weight: 3, fillColor: "#ef4444", fillOpacity: 1 }).addTo(S.layer);
    if (near.length) {
      var pts = near.filter(function (s) { return s.lat != null; }).map(function (s) { return [s.lat, s.lon]; });
      pts.push([S.pos.lat, S.pos.lon]);
      S.map.fitBounds(pts, { padding: [30, 30], maxZoom: 14 });
    }
  }

  /* ---------- actions ---------- */
  function refreshNearest() {
    var people = Math.max(1, parseInt($("people").value, 10) || 1);
    var p;
    if (S.live) {
      var q = "?lat=" + S.pos.lat + "&lon=" + S.pos.lon + "&people=" + people + (S.date && !S.demo ? "&date=" + S.date : "") + demoQ(false);
      p = getJSON(CFG.apiBase + "/nearest" + q).then(function (r) { return r.shelters || []; });
    } else {
      p = Promise.resolve(localNearest());
    }
    return p.then(function (list) { S.lastList = list; renderCards(list); drawMap(list); }, function () { renderCards([]); drawMap([]); });
  }

  function fillDates() {
    var set = {};
    S.shelters.forEach(function (s) { (s.history || []).forEach(function (r) { if (r.night != null) set[r.date] = 1; }); });
    var dates = Object.keys(set).sort().reverse();
    var sel = $("date");
    sel.textContent = "";
    var o = el("option", null, t("tonight"));
    o.value = "";
    sel.appendChild(o);
    dates.forEach(function (d) { var x = el("option", null, d); x.value = d; sel.appendChild(x); });
    sel.value = S.date;
  }

  function locate() {
    if (!navigator.geolocation) { S.locKey = "locFail"; applyStatic(); return; }
    navigator.geolocation.getCurrentPosition(function (g) {
      S.pos = { lat: g.coords.latitude, lon: g.coords.longitude };
      S.locKey = "locGot"; applyStatic(); refreshNearest();
    }, function () { S.locKey = "locFail"; applyStatic(); }, { timeout: 10000, maximumAge: 60000 });
  }

  /* ---------- ask + voice ---------- */
  function pickVoice(lang) {
    if (!window.speechSynthesis) return null;
    var tag = lang === "hi" ? "hi" : "en";
    var vs = speechSynthesis.getVoices();
    var exact = vs.filter(function (v) { return v.lang.toLowerCase().replace("_", "-") === (tag === "hi" ? "hi-in" : "en-in"); })[0];
    return exact || vs.filter(function (v) { return v.lang.toLowerCase().indexOf(tag) === 0; })[0] || null;
  }
  function speak() {
    var a = S.lastAnswer;
    if (!a) return;
    var pl = $("player");
    if (a.audio_url) { pl.src = a.audio_url; pl.play().catch(function () {}); return; }
    if (!window.speechSynthesis) return;
    speechSynthesis.cancel();
    var u = new SpeechSynthesisUtterance(a.answer);
    var v = pickVoice(a.lang || S.lang);
    u.lang = (a.lang || S.lang) === "hi" ? "hi-IN" : "en-IN";
    if (v) { u.voice = v; u.lang = v.lang; }
    else if ((a.lang || S.lang) === "hi") $("answer").appendChild(el("div", "note", t("noteVoice")));
    speechSynthesis.speak(u);
  }
  function ask(ev) {
    ev.preventDefault();
    var q = $("question").value.trim();
    if (!q) return;
    var out = $("answer");
    out.textContent = t("asking");
    $("speak").hidden = true;
    var body = { question: q, lang: S.lang, lat: S.pos.lat, lon: S.pos.lon };
    if (S.demo) body.demo = "cold";
    var p = S.live
      ? getJSON(CFG.apiBase + "/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      : load("ask", false).catch(function () { return null; }).then(function (r) { if (!r) throw new Error("no sample"); return r; });
    p.then(function (r) {
      S.lastAnswer = r;
      out.textContent = "";
      out.appendChild(el("div", null, r.answer));
      out.appendChild(el("div", "mode", r.mode === "bedrock" ? t("modeBedrock") : t("modeFallback")));
      if (r.shelters && r.shelters.length) {
        var ul = el("ul", "mini");
        r.shelters.slice(0, 3).forEach(function (s) {
          ul.appendChild(el("li", null, s.name + ": " + t("likely") + " " + num(s.likely_room) + " (" + t("lastRep") + " " + (s.last_reported || t("never")) + ", " + t("callFirst") + ")" + (s.phone ? " " + s.phone : "")));
        });
        out.appendChild(ul);
      }
      $("speak").hidden = false;
    }, function () { out.textContent = t("askFail"); });
  }

  /* ---------- boot ---------- */
  function setLang(l) {
    S.lang = l; localStorage.setItem("sb_lang", l);
    applyStatic(); renderAlert(); renderGap(); fillDates(); refreshNearest();
  }
  function boot() {
    applyStatic();
    initMap();
    $("lang-hi").onclick = function () { setLang("hi"); };
    $("lang-en").onclick = function () { setLang("en"); };
    $("locate").onclick = locate;
    $("people").onchange = refreshNearest;
    $("date").onchange = function () { S.date = $("date").value; applyStatic(); refreshNearest(); };
    $("ask-form").onsubmit = ask;
    $("speak").onclick = speak;
    if (window.speechSynthesis) speechSynthesis.getVoices();

    $("people-minus").onclick = function () { stepPeople(-1); };
    $("people-plus").onclick = function () { stepPeople(1); };
    $("more").onclick = function () { S.showAll = !S.showAll; renderCards(S.lastList || []); };
    $("demo").onchange = function () {
      if (!S.live) { $("demo").checked = false; $("loc-status").textContent = t("demoNeedsApi"); return; }
      S.demo = $("demo").checked;
      S.date = "";
      S.showAll = false;
      if (S.demo) { S.pos = { lat: 28.6667, lon: 77.2290 }; S.locKey = "locMap"; }  // Kashmere Gate, the busiest cluster
      reload();
    };
    detectMode().then(function (live) { S.live = live; return reload(); });
  }
  function stepPeople(d) {
    var i = $("people");
    i.value = Math.min(200, Math.max(1, (parseInt(i.value, 10) || 1) + d));
    S.showAll = false;
    refreshNearest();
  }
  function reload() {
    var live = S.live;
    return Promise.all([
      load("summary", live).catch(function () { return null; }),
      load("shelters", live).catch(function () { return []; }),
      load("alerts", live).catch(function () { return null; })
    ]).then(function (r) {
      S.summary = r[0]; S.shelters = r[1] || []; S.alerts = r[2];
      applyStatic(); renderAlert(); renderGap(); fillDates();
      return refreshNearest();
    });
  }
  boot();
})();
