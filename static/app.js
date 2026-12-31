/* app.js — 열 가지 한국: 첫 화면 동선 계산·렌더, 좋아요/공유/PNG, 전화 카드 듣기·복사, 히어로 영상 회전 */
(function () {
  "use strict";
  var body = document.body;
  var ROOT = body.getAttribute("data-root") || "";
  var LANG = body.getAttribute("data-lang") || "en";
  var PREFIX = body.getAttribute("data-lang-prefix") || "";

  var dataEl = document.getElementById("planner-data");
  var DATA = dataEl ? JSON.parse(dataEl.textContent) : null;
  var UI = (DATA && DATA.ui) || {};
  var PLACES = {}, THEMES = {}, VILLAGES = {}, ZONES = {}, REGIONS = {};
  if (DATA) {
    DATA.places.forEach(function (p) { PLACES[p.id] = p; });
    DATA.themes.forEach(function (t) { THEMES[t.id] = t; });
    DATA.villages.forEach(function (v) { VILLAGES[v.id] = v; });
    ZONES = (DATA.regions && DATA.regions.zones) || {};
    REGIONS = (DATA.regions && DATA.regions.regions) || {};
  }

  var T = (LANG === "ko") ? {
    day: "DAY", copied: "공유 링크를 복사했습니다.", copyFail: "복사가 되지 않았습니다 — 주소창의 링크를 복사해 주세요.",
    liked: "좋아요한 코스 (이 브라우저에 저장)", likeOn: "좋아요함", likeOff: "이 코스 좋아요",
    pngSaved: "일정 PNG를 저장했습니다.", pngFail: "PNG 저장을 지원하지 않는 환경입니다.",
    speakNo: "이 브라우저는 한국어 읽어 주기를 지원하지 않습니다.", copiedKo: "한국어 문장을 복사했습니다.",
    noCourse: "배정할 수 있는 장소가 없습니다.",
    totalFmt: function (s) { return "합계 " + s + "%"; }, normNote: function (s) { return "합계 " + s + "% → 100%로 환산"; }
  } : {
    day: "DAY", copied: "Share link copied.", copyFail: "Copy failed — copy the address bar link.",
    liked: "Routes you liked (saved in this browser)", likeOn: "Liked", likeOff: "Like this route",
    pngSaved: "Route PNG saved.", pngFail: "PNG save is not supported here.",
    speakNo: "This browser cannot speak Korean.", copiedKo: "Korean sentence copied.",
    noCourse: "No places left to assign.",
    totalFmt: function (s) { return "total " + s + "%"; }, normNote: function (s) { return "total " + s + "% → rescaled to 100%"; }
  };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function $(id) { return document.getElementById(id); }
  function msg(text) { var el = $("action-msg"); if (el) { el.textContent = text; } }
  function norm(o, k, d) { return (o && o[k] !== undefined && o[k] !== null) ? o[k] : (d || ""); }
  function hp(k) { return (UI.hp && UI.hp[k]) || ""; }
  function noteText(k) { return (UI.notes && UI.notes[k]) || ""; }
  function modeText(m) { return (UI.mode && UI.mode[m]) || m || ""; }
  function roleText(r) { return (UI.role && UI.role[r]) || r || ""; }
  function themeName(tid) { var t = THEMES[tid]; return t ? (LANG === "ko" ? t.name_ko : t.name_en) : ""; }
  function shortModel(m) {
    var map = {
      "anthropic/claude-haiku-5.5": "Claude Haiku 5.5", "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
      "openai/gpt-6-luna": "GPT-6 Luna", "serpapi/google-ai-overview": "Google AI Overviews",
      "serpapi/naver-ai-mode": "Naver AI Tab", "serpapi/naver-ai-overview": "Naver AI Briefing"
    };
    return map[m] || String(m || "").split("/").pop();
  }
  function pname(o) { return (LANG === "en" && o && o.name_en) ? o.name_en : (o && o.name ? o.name : ""); }
  function zoneName(zid) { var z = ZONES[zid]; return z ? (LANG === "ko" ? z.name_ko : z.name_en) : ""; }
  function regionOf(rid) { var r = REGIONS[rid] || {}; return { name: r["name_" + LANG] || "", transit: r["transit_" + LANG] || "", transfer: (r.transfer || {})[LANG] || "" }; }
  var CAT_KO = { restaurant: "음식점", bakery: "빵집", cafe: "카페", bar: "바·펍", museum: "박물관", gallery: "미술관", heritage: "유적·궁궐", attraction: "명소", park: "공원", mall: "쇼핑몰", themepark: "테마파크", zoo: "동물원", aquarium: "아쿠아리움", stay: "숙소" };
  var CAT_EN = { restaurant: "Restaurant", bakery: "Bakery", cafe: "Café", bar: "Bar · pub", museum: "Museum", gallery: "Gallery", heritage: "Heritage site", attraction: "Attraction", park: "Park", mall: "Mall", themepark: "Theme park", zoo: "Zoo", aquarium: "Aquarium", stay: "Hotel" };
  function catLabel(c) { return (LANG === "ko" ? CAT_KO : CAT_EN)[c] || c || ""; }

  // ── 코스 렌더 (서버 템플릿 _course_days.html 과 같은 구조·클래스) ─────────
  function hoursLine(p) {
    if (p.hours) {
      var h = p.hours;
      var s = '<span class="tl__badge tl__badge--ok">' + esc(hp("verified")) + "</span> " + esc(h.open) + "–" + esc(h.close);
      if (h.closed && h.closed.length) s += " · " + esc(hp("closed")) + " " + esc(h.closed.join(", "));
      if (h.break) s += " · " + esc(hp("break")) + " " + esc(h.break[0]) + "–" + esc(h.break[1]);
      s += " — " + esc(LANG === "ko" ? h.note_ko : h.note_en) + ' <span class="tl__hsrc">(' + esc(h.src) + ", " + esc(h.checked) + ")</span>";
      return s;
    }
    var nt = LANG === "ko" ? p.hours_note_ko : p.hours_note_en;
    return '<span class="tl__badge">' + esc(hp("check")) + "</span>" + (nt ? " " + esc(nt) : "");
  }

  function imgHtml(img) {
    if (!img || !img.src) return "";
    var src = ROOT + img.src;
    var cr = img.source_url ? '<a href="' + esc(img.source_url) + '" target="_blank" rel="noopener nofollow">' + esc(img.short || "") + "</a>" : esc(img.short || "");
    return '<figure class="tl__thumb"><img src="' + esc(src) + '" alt="' + esc(img.alt || "") + '" width="480" height="360" loading="lazy" decoding="async">' +
      '<figcaption class="tl__credit">' + cr + "</figcaption></figure>";
  }

  function renderItem(it) {
    var s = '<li class="tl__row tl__row--' + esc(it.key) + (it.place_id ? "" : " tl__row--note") + '" data-item="' + esc(it.key) + '">';
    s += '<p class="tl__time"><span class="tl__start">' + esc(it.start) + '</span><span class="tl__end">' + esc(it.end) + "</span></p>";
    s += '<div class="tl__body">';
    if (!it.place_id) {
      var txt = "";
      if (it.key === "transfer") txt = it._transfer_text || (ZONES[it._zone] ? regionOf(it._region).transfer : "");
      else txt = noteText(it.text_key);
      if (it.key === "return") {
        s += '<p class="tl__note">' + esc(txt) + (it.km != null ? " · " + it.km + " " + esc(hp("km")) + " · " + it.minutes + " " + esc(hp("min")) + " " + esc(modeText(it.mode)) : "") + "</p>";
      } else {
        s += '<p class="tl__note' + (it.key === "transfer" ? " tl__note--move" : "") + '">' + esc(txt) + "</p>";
      }
      s += "</div></li>";
      return s;
    }
    if (it.km != null) {
      s += '<p class="tl__move"><span aria-hidden="true">→</span> ' + it.km + " " + esc(hp("km")) + " · " + it.minutes + " " + esc(hp("min")) + " · " + esc(modeText(it.mode)) + "</p>";
    }
    var v = VILLAGES[it.place_id];
    if (v) {
      s += '<div class="tl__card' + (v.img ? " tl__card--img" : "") + '"><div class="tl__main">';
      s += '<p class="tl__tag"><span class="tag">' + esc(UI.village_tag || "") + '</span> <span class="tl__tag-src">' + esc(UI.village_public || "") + " · " + esc(v.sido) + " " + esc(v.sigungu) + (v.distance_km ? " · " + esc(v.anchor_name) + " " + v.distance_km + " km" : "") + "</span></p>";
      s += '<h4 class="tl__name">' + esc(pname(v)) + (LANG === "ko" && v.name_en ? '<span class="tl__en">' + esc(v.name_en) + "</span>" : "") + "</h4>";
      if (v.program) s += '<p class="tl__prog">' + esc(v.program.length > 90 ? v.program.slice(0, 90) + "…" : v.program) + "</p>";
      s += '<p class="tl__acts"><a class="btn btn--accent btn--sm" href="tel:' + esc(v.phone_tel) + '">' + esc(UI.call_now || "") + " · " + esc(v.phone) + "</a>" +
        '<a class="chip-link" href="' + ROOT + "ko/call/" + esc(v.id) + '/">' + esc(UI.open_call_card || "") + "</a>" +
        '<a class="chip-link" href="https://map.naver.com/p/search/' + encodeURIComponent(v.name) + '" target="_blank" rel="noopener">Naver Map</a>' +
        '<a class="chip-link" href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(v.name) + '" target="_blank" rel="noopener">Google Maps</a></p>';
      s += "</div>" + imgHtml(v.img) + "</div>";
      s += "</div></li>";
      return s;
    }
    var p = PLACES[it.place_id];
    if (!p) { s += "</div></li>"; return s; }
    if (p.source === "osm") {
      s += '<div class="tl__card' + (p.img ? " tl__card--img" : "") + '"><div class="tl__main">';
      s += '<p class="tl__tag"><span class="tag tag--local">' + esc(UI.local_official || "Local verified") + "</span>" + (it.full ? ' <span class="tag tag--full">' + esc(hp("full")) + "</span>" : "") + "</p>";
      s += '<h4 class="tl__name"><a href="' + ROOT + PREFIX + "place/" + esc(p.slug) + '/">' + esc(pname(p)) + "</a>" + (LANG === "ko" && p.name_en ? '<span class="tl__en">' + esc(p.name_en) + "</span>" : "") + "</h4>";
      s += '<p class="tl__ev">' + esc(catLabel(p.category)) + (p.district ? " · " + esc(p.district) : "") + (p.address ? " · " + esc(p.address) : "") + ' · <a href="' + esc(p.osm_url || "#") + '" target="_blank" rel="noopener">' + esc(UI.local_src || "OpenStreetMap") + "</a></p>";
      if (p.opening_hours) {
        s += '<p class="tl__hours"><span class="tl__badge tl__badge--ok">' + esc(UI.local_osm_hours || "OSM opening hours") + "</span> " + esc(p.opening_hours) + (p.phone ? " · " + esc(UI.local_phone || "Phone") + " " + esc(p.phone) : "") + "</p>";
      } else {
        s += '<p class="tl__hours"><span class="tl__badge">' + esc(hp("check")) + "</span>" + (p.phone ? " " + esc(UI.local_phone || "Phone") + " " + esc(p.phone) : "") + (p.website ? ' · <a href="' + esc(p.website) + '" target="_blank" rel="noopener nofollow">' + esc(UI.local_website || "Website") + " ↗</a>" : "") + "</p>";
      }
      s += '<p class="tl__acts">' +
        '<a class="chip-link" href="https://map.naver.com/p/search/' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">Naver Map</a>' +
        '<a class="chip-link" href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">Google Maps</a>' +
        '<a class="chip-link" href="' + ROOT + "ko/call/" + esc(p.slug) + '/">' + esc(UI.call_card_link || "") + "</a></p>";
      s += "</div>" + imgHtml(p.img) + "</div></div></li>";
      return s;
    }
    s += '<div class="tl__card' + (p.img ? " tl__card--img" : "") + '"><div class="tl__main">';
    var tid = it.theme_id;
    var hit = (p.theme_hits && p.theme_hits[String(tid)]) || { answers: 0, of: 0, pct: 0 };
    var th = THEMES[tid] || {};
    s += '<p class="tl__tag"><span class="tag tag--' + esc(th.key) + '">' + esc(themeName(tid)) + "</span>" + (it.full ? ' <span class="tag tag--full">' + esc(hp("full")) + "</span>" : "") + (p.unanimous ? ' <span class="tag tag--u">' + esc(UI.unanimous_badge || "") + "</span>" : "") + "</p>";
    s += '<h4 class="tl__name"><a href="' + ROOT + PREFIX + "place/" + esc(p.slug) + '/">' + esc(pname(p)) + "</a>" + (LANG === "ko" && p.name_en ? '<span class="tl__en">' + esc(p.name_en) + "</span>" : "") + "</h4>";
    var ev = LANG === "ko"
      ? (UI.evidence_k || "") + " " + hit.answers + "/" + hit.of + (UI.evidence_k2 || "") + " · " + hit.pct + "%"
      : "Named in " + hit.answers + " of " + hit.of + " AI answers (" + hit.pct + "%)";
    s += '<p class="tl__ev">' + esc(ev) + ' · <a href="' + esc(p.genrank_url) + '" target="_blank" rel="noopener">GenRank.com ↗</a></p>';
    s += '<p class="tl__hours">' + hoursLine(p) + "</p>";
    if (p.quote) s += '<p class="tl__quote">“' + esc(p.quote.length > 130 ? p.quote.slice(0, 130) + "…" : p.quote) + '” <span>— ' + esc(shortModel(p.quote_model)) + "</span></p>";
    s += '<p class="tl__acts">' +
      '<a class="chip-link" href="https://map.naver.com/p/search/' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">Naver Map</a>' +
      '<a class="chip-link" href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">Google Maps</a>' +
      '<a class="chip-link" href="' + ROOT + "ko/call/" + esc(p.slug) + '/">' + esc(UI.call_card_link || "") + "</a></p>";
    s += "</div>" + imgHtml(p.img) + "</div>";
    s += "</div></li>";
    return s;
  }

  function weekOf(p, tid) {
    // 테마별 답변 언급이 있는 질문의 pct (없으면 0)
    return (p.theme_hits && p.theme_hits[String(tid)] && p.theme_hits[String(tid)].pct) || 0;
  }

  function renderCourse(course) {
    var out = $("course-out");
    if (!out) return;
    if (!course.itinerary.length) { out.innerHTML = '<p class="note">' + esc(T.noCourse) + "</p>"; return; }
    var html = "";
    course.itinerary.forEach(function (day) {
      var reg = regionOf(day.region);
      html += '<section class="day" data-day="' + day.day + '" data-region="' + esc(day.region) + '" data-zone="' + esc(day.zone) + '">';
      html += '<header class="day__head"><p class="day__n"><span>' + T.day + " " + day.day + '</span><span class="day__role">' + esc(roleText(day.role)) + "</span></p>" +
        '<h3 class="day__place">' + esc(reg.name) + '</h3><p class="day__zone">' + esc(hp("zone")) + " · " + esc(zoneName(day.zone)) + "</p></header>";
      if (day.transfer) html += '<p class="day__transfer"><span class="tl__badge tl__badge--move">' + esc(hp("transfer")) + "</span> " + esc(reg.transfer) + "</p>";
      html += '<ol class="tl">';
      day.items.forEach(function (it) {
        var x = {}; for (var k in it) x[k] = it[k];
        x._zone = day.zone; x._region = day.region;
        if (it.key === "transfer") {
          var tr = day.transfer || {};
          if (tr.from && tr.from !== "seoul" && REGIONS[tr.from]) {
            x._transfer_text = (LANG === "ko")
              ? regionOf(tr.from).name + " → " + reg.name + ": 약 " + tr.minutes + "분 (" + modeText(tr.mode) + ")"
              : regionOf(tr.from).name + " → " + reg.name + ": about " + tr.minutes + " min (" + modeText(tr.mode) + ")";
          } else {
            x._transfer_text = reg.transfer;
          }
        }
        // 장소의 대표 테마 = 점수가 가장 큰 테마(서버와 같은 규칙: theme_ids 중 w 최대)
        if (it.place_id && PLACES[it.place_id]) {
          var p = PLACES[it.place_id];
          if (it.key !== "stay" && p.theme_ids && p.theme_ids.length) {
            var best = p.theme_ids[0], bw = -1;
            p.theme_ids.forEach(function (tid) { var w = Number((p.w || {})[String(tid)] || 0); if (w > bw) { bw = w; best = tid; } });
            x.theme_id = best;
          } else if (it.key === "stay") { x.theme_id = 9; }
        }
        html += renderItem(x);
      });
      html += "</ol>";
      if (reg.transit) html += '<p class="day__transit">' + esc(hp("transit_h")) + " · " + esc(reg.transit) + "</p>";
      html += "</section>";
    });
    out.innerHTML = html;
  }

  function renderHeroSummary(course) {
    var el = $("hero-summary");
    if (!el) return;
    var html = "";
    course.itinerary.slice(0, 4).forEach(function (day) {
      var names = day.items.filter(function (i) { return i.place_id && i.key !== "stay"; }).map(function (i) {
        var p = PLACES[i.place_id] || VILLAGES[i.place_id] || { name: "" };
        return '<span class="hs__stop">' + esc(pname(p)) + "</span>";
      });
      html += '<p class="hs__day"><span class="hs__n">' + T.day + " " + day.day + '</span><span class="hs__zone">' + esc(zoneName(day.zone)) + '</span><span class="hs__stops">' + names.join('<span class="hs__arrow" aria-hidden="true"> → </span>') + "</span></p>";
    });
    if (course.days > 4) html += '<p class="hs__day"><span class="hs__n">+' + (course.days - 4) + "</span></p>";
    html += '<p class="hs__meta">' + esc(UI.default_course_note || "") + "</p>";
    el.innerHTML = html;
  }

  // ── 동선 지도 (Leaflet + OpenStreetMap) ──────────────────────
  var MAP = { map: null, layer: null, days: [], filter: 0 };
  var DAY_COLORS = ["#B4472A", "#2C4A63", "#2F5D4A", "#6B5320", "#5B3A66", "#1F5B7A", "#8C2F4A"];
  function mapPoints(course) {
    var out = [];
    course.itinerary.forEach(function (day) {
      var seq = 0;
      day.items.forEach(function (it) {
        if (!it.place_id || it.key === "stay") return;
        var p = PLACES[it.place_id] || VILLAGES[it.place_id];
        if (!p || p.lat == null || p.lon == null) return;
        seq += 1;
        out.push({ day: day.day, key: it.key, seq: seq, lat: Number(p.lat), lon: Number(p.lon), name: pname(p), start: it.start, end: it.end, theme_id: it.theme_id || null, stay: false });
      });
      // 숙소도 그날 밤 핀으로 (작게)
      day.items.forEach(function (it) {
        if (!it.place_id || it.key !== "stay") return;
        var p = PLACES[it.place_id] || VILLAGES[it.place_id];
        if (!p || p.lat == null || p.lon == null) return;
        out.push({ day: day.day, key: "stay", seq: 0, lat: Number(p.lat), lon: Number(p.lon), name: pname(p), start: it.start, end: it.end, stay: true });
      });
    });
    return out;
  }
  function renderMap(course) {
    var el = $("tf-map");
    if (!el || typeof L === "undefined") return;
    if (!MAP.map) {
      MAP.map = L.map(el, { scrollWheelZoom: false, attributionControl: true, minZoom: 5, maxZoom: 18 });
      L.tileLayer(DATA.map_tile || "https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: DATA.map_attrib || "&copy; OpenStreetMap contributors"
      }).addTo(MAP.map);
      MAP.map.on("click", function () { MAP.map.scrollWheelZoom.enable(); });
      MAP.map.on("mouseout", function () { MAP.map.scrollWheelZoom.disable(); });
    }
    if (MAP.layer) { MAP.map.removeLayer(MAP.layer); }
    MAP.layer = L.layerGroup().addTo(MAP.map);
    var pts = mapPoints(course);
    var bounds = [];
    var byDay = {};
    pts.forEach(function (pt) { (byDay[pt.day] = byDay[pt.day] || []).push(pt); });
    Object.keys(byDay).forEach(function (dstr) {
      var d = Number(dstr);
      if (MAP.filter && MAP.filter !== d) return;
      var col = DAY_COLORS[(d - 1) % DAY_COLORS.length];
      var stops = byDay[dstr].filter(function (x) { return !x.stay; });
      if (stops.length > 1) {
        L.polyline(stops.map(function (x) { return [x.lat, x.lon]; }), { color: col, weight: 4, opacity: 0.75, lineJoin: "round" }).addTo(MAP.layer);
      }
      byDay[dstr].forEach(function (pt) {
        if (pt.stay) {
          L.circleMarker([pt.lat, pt.lon], { radius: 5, color: col, weight: 2, fillColor: "#ffffff", fillOpacity: 0.9 })
            .bindTooltip((LANG === "ko" ? "숙소 · " : "Stay · ") + esc(pt.name)).addTo(MAP.layer);
          bounds.push([pt.lat, pt.lon]);
          return;
        }
        var icon = L.divIcon({
          className: "tf-pin", iconSize: [28, 28], iconAnchor: [14, 14],
          html: '<span class="tf-pin__dot" style="background:' + col + '">' + pt.seq + "</span>"
        });
        var m = L.marker([pt.lat, pt.lon], { icon: icon, title: pt.name, riseOnHover: true }).addTo(MAP.layer);
        m.bindPopup('<b>' + T.day + " " + pt.day + " · " + esc(pt.name) + "</b><br>" + esc(pt.start) + "–" + esc(pt.end));
        m.on("click", function () {
          var row = document.querySelector('#course-out section[data-day="' + pt.day + '"] .tl__row--' + pt.key);
          if (row) {
            row.scrollIntoView({ behavior: "smooth", block: "center" });
            row.classList.add("tl__row--hl");
            setTimeout(function () { row.classList.remove("tl__row--hl"); }, 1600);
          }
        });
        bounds.push([pt.lat, pt.lon]);
      });
    });
    if (bounds.length) { MAP.map.fitBounds(bounds, { padding: [28, 28], maxZoom: 12, animate: false }); }
    // DAY 필터 단추
    var chips = $("map-days");
    if (chips) {
      var days = course.itinerary.map(function (d) { return d.day; });
      var html = '<button type="button" class="mapday' + (MAP.filter === 0 ? " is-on" : "") + '" data-day="0">' + esc(UI.map_all || "All") + "</button>";
      days.forEach(function (d, i) {
        html += '<button type="button" class="mapday' + (MAP.filter === d ? " is-on" : "") + '" data-day="' + d + '" style="--c:' + DAY_COLORS[i % DAY_COLORS.length] + '">' + T.day + " " + d + "</button>";
      });
      chips.innerHTML = html;
      chips.querySelectorAll("button").forEach(function (b) {
        b.addEventListener("click", function () { MAP.filter = Number(b.getAttribute("data-day")); renderMap(lastCourse); });
      });
    }
  }

  // ── 상태·해시 ────────────────────────────────────────────────
  var state = { days: 3, pct: {}, avoid: false };
  function defaultPct() { var o = {}; for (var i = 1; i <= 10; i++) o[i] = Number((DATA && DATA.default_pct[String(i)]) || 0); return o; }
  function parseHash() {
    var m = (location.hash || "").match(/trip=d(\d+)-p([0-9.]+)-a([01])/);
    if (!m) return null;
    var arr = m[2].split(".").map(Number), pct = {};
    for (var i = 0; i < 10; i++) pct[i + 1] = arr[i] || 0;
    return { days: Math.max(1, Math.min(14, Number(m[1]))), pct: pct, avoid: m[3] === "1" };
  }
  function syncControls() {
    var so = $("days-out"); if (so) so.textContent = state.days;
    document.querySelectorAll("#day-chips button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(Number(b.getAttribute("data-days")) === state.days));
    });
    document.querySelectorAll("#dials input[type=range]").forEach(function (r) {
      var tid = r.getAttribute("data-theme");
      r.value = state.pct[tid];
      var out = r.parentNode.querySelector(".dial__val"); if (out) out.textContent = state.pct[tid] + "%";
    });
    var av = $("avoid-toggle"); if (av) av.checked = state.avoid;
    var totalEl = $("dials-total");
    if (totalEl) {
      var s = 0;
      document.querySelectorAll("#dials input[type=range]:not([disabled])").forEach(function (r) { s += Number(r.value); });
      totalEl.textContent = s === 100 ? T.totalFmt(s) : T.normNote(s);
    }
  }
  function updateHash(share) {
    if (!history.replaceState) return;
    var base = location.pathname + location.search;
    try { history.replaceState(null, "", base + "#trip=" + share); } catch (e) { /* noop */ }
  }
  var lastCourse = null;
  function compute() {
    return TFPlanner.buildCourse({ days: state.days, pct: state.pct, avoid: state.avoid, themes: DATA.themes, places: DATA.places, villages: DATA.villages, regions: DATA.regions, defaultPct: DATA.default_pct });
  }
  function recompute(updateUrl) {
    if (!DATA) return;
    lastCourse = compute();
    renderCourse(lastCourse);
    renderHeroSummary(lastCourse);
    renderMap(lastCourse);
    if (updateUrl) updateHash(lastCourse.share);
    var likeBtn = $("like-btn");
    if (likeBtn) { likeBtn.setAttribute("data-share", lastCourse.share); }
  }
  function initPlanner() {
    if (!DATA || !$("dials")) return;
    state.pct = defaultPct();
    var h = parseHash();
    if (h) { state.days = h.days; state.pct = h.pct; state.avoid = h.avoid; }
    if (window.innerWidth < 1024) { var dw = $("dials-wrap"); if (dw) dw.removeAttribute("open"); }
    syncControls();
    if (h) {
      recompute(false);
    } else {
      // 첫 화면은 서버가 그린 SSR 코스가 이미 있다 → 다시 그리지 않는다(레이아웃 이동 0)
      lastCourse = compute();
      renderMap(lastCourse);
      var lb0 = $("like-btn"); if (lb0) lb0.setAttribute("data-share", lastCourse.share);
    }
    document.querySelectorAll("#dials input[type=range]").forEach(function (r) {
      r.addEventListener("input", function () {
        state.pct[Number(r.getAttribute("data-theme"))] = Number(r.value);
        syncControls(); recompute(true);
      });
    });
    document.querySelectorAll("#day-chips button").forEach(function (b) {
      b.addEventListener("click", function () { state.days = Number(b.getAttribute("data-days")); syncControls(); recompute(true); });
    });
    var minus = $("days-minus"), plus = $("days-plus");
    if (minus) minus.addEventListener("click", function () { state.days = Math.max(1, state.days - 1); syncControls(); recompute(true); });
    if (plus) plus.addEventListener("click", function () { state.days = Math.min(14, state.days + 1); syncControls(); recompute(true); });
    var av = $("avoid-toggle");
    if (av) av.addEventListener("change", function () { state.avoid = av.checked; recompute(true); });
  }

  // ── 좋아요 (localStorage only) ────────────────────────────────
  var LIKE_KEY = "tf_likes_v1";
  function getLikes() { try { return JSON.parse(localStorage.getItem(LIKE_KEY) || "[]"); } catch (e) { return []; } }
  function setLikes(arr) { try { localStorage.setItem(LIKE_KEY, JSON.stringify(arr)); } catch (e) { /* noop */ } }
  function currentShare() {
    var btn = $("like-btn");
    if (lastCourse) return lastCourse.share;
    return btn ? btn.getAttribute("data-share") : "";
  }
  function renderLiked() {
    var el = $("liked-list"); if (!el) return;
    var arr = getLikes(); if (!arr.length) { el.innerHTML = ""; return; }
    el.innerHTML = "<p>" + esc(T.liked) + ": " + arr.map(function (x) {
      return '<a href="' + ROOT + PREFIX + "#trip=" + esc(x.share) + '">' + esc(x.share) + "</a>";
    }).join(" ") + "</p>";
  }
  function refreshLikeBtn() {
    var btn = $("like-btn"); if (!btn) return;
    var share = currentShare();
    var on = getLikes().some(function (x) { return x.share === share; });
    btn.setAttribute("aria-pressed", String(on));
    btn.textContent = on ? "★ " + T.likeOn : T.likeOff;
  }
  function initLike() {
    var btn = $("like-btn"); if (!btn) return;
    refreshLikeBtn(); renderLiked();
    btn.addEventListener("click", function () {
      var share = currentShare(); if (!share) return;
      var arr = getLikes();
      var i = arr.findIndex(function (x) { return x.share === share; });
      if (i >= 0) arr.splice(i, 1); else arr.push({ share: share, ts: Date.now() });
      setLikes(arr); refreshLikeBtn(); renderLiked();
      msg(i >= 0 ? "" : T.liked);
    });
  }
  function initShare() {
    var btn = $("share-btn"); if (!btn) return;
    btn.addEventListener("click", function () {
      var share = currentShare();
      var url = new URL(ROOT + PREFIX + "#trip=" + share, location.href).href;
      function fallback() {
        var ta = document.createElement("textarea"); ta.value = url; document.body.appendChild(ta); ta.select();
        var ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
        document.body.removeChild(ta); msg(ok ? T.copied : T.copyFail);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { msg(T.copied + " " + url); }, fallback);
      } else fallback();
    });
  }

  function pngNameOf(id) {
    if (PLACES[id]) return PLACES[id].name;
    if (VILLAGES[id]) return VILLAGES[id].name;
    return "";
  }
  function initPng() {
    var btn = $("png-btn"); if (!btn) return;
    btn.addEventListener("click", function () {
      var course = lastCourse || (DATA ? compute() : null);
      if (!course) { msg(T.pngFail); return; }
      try {
        var W = 1080;
        var lines = [];
        course.itinerary.forEach(function (d) {
          lines.push({ t: "d", day: d.day, zone: zoneName(d.zone), region: regionOf(d.region).name });
          d.items.forEach(function (i) {
            if (!i.place_id) return;
            lines.push({ t: "i", time: i.start, name: pngNameOf(i.place_id), km: i.km, min: i.minutes, key: i.key });
          });
        });
        var H = Math.max(1350, 320 + lines.length * 52 + 80);
        var c = document.createElement("canvas"); c.width = W; c.height = H;
        var x = c.getContext("2d");
        x.fillStyle = "#F7F5EF"; x.fillRect(0, 0, W, H);
        x.fillStyle = "#B4472A"; x.fillRect(0, 0, 16, H);
        x.fillStyle = "#14161A"; x.font = "700 52px 'Malgun Gothic','맑은 고딕','Noto Sans KR',sans-serif";
        x.fillText("Ten Flavors · 열 가지 한국", 60, 92);
        x.font = "700 36px 'Malgun Gothic','맑은 고딕','Noto Sans KR',sans-serif"; x.fillStyle = "#B4472A";
        x.fillText(course.days + "-day route · " + course.share, 60, 148);
        var y = 216;
        lines.forEach(function (l) {
          if (l.t === "d") {
            y += 10;
            x.fillStyle = "#14161A"; x.font = "700 34px 'Malgun Gothic','맑은 고딕','Noto Sans KR',sans-serif";
            x.fillText("DAY " + l.day + " · " + l.region + " (" + l.zone + ")", 60, y); y += 46;
          } else {
            x.fillStyle = "#14161A"; x.font = "400 29px 'Malgun Gothic','맑은 고딕','Noto Sans KR',sans-serif";
            var line = l.time + "  " + l.name + (l.km != null ? "  (" + l.km + " km · " + l.min + " min)" : "");
            x.fillText(line.length > 56 ? line.slice(0, 56) + "…" : line, 84, y); y += 46;
          }
        });
        x.fillStyle = "#6B675E"; x.font = "400 22px 'Malgun Gothic','맑은 고딕','Noto Sans KR',sans-serif";
        x.fillText("GenRank.com 2026-12-27 · k198km-hue.github.io/genrank-korea-route", 60, H - 36);
        var name = "ten-flavors-" + course.share + ".png";
        function save(blob) {
          var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name;
          document.body.appendChild(a); a.click(); document.body.removeChild(a);
          setTimeout(function () { URL.revokeObjectURL(a.href); }, 4000);
          msg(T.pngSaved);
        }
        if (c.toBlob) c.toBlob(function (b) { if (b) save(b); else msg(T.pngFail); }, "image/png");
        else { var a2 = document.createElement("a"); a2.href = c.toDataURL("image/png"); a2.download = name; a2.click(); msg(T.pngSaved); }
      } catch (e) { msg(T.pngFail); }
    });
  }

  // ── 말하기·복사 ──────────────────────────────────────────────
  function speak(text) {
    if (!("speechSynthesis" in window)) { msg(T.speakNo); return; }
    try {
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = "ko-KR"; u.rate = 0.9;
      var voices = window.speechSynthesis.getVoices() || [];
      for (var i = 0; i < voices.length; i++) { if (voices[i].lang && voices[i].lang.indexOf("ko") === 0) { u.voice = voices[i]; break; } }
      window.speechSynthesis.speak(u);
    } catch (e) { msg(T.speakNo); }
  }
  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { msg(done); }, function () { fallbackCopy(text, done); });
    } else fallbackCopy(text, done);
  }
  function fallbackCopy(text, done) {
    var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta); ta.select();
    var ok = false; try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta); msg(ok ? done : T.copyFail);
  }
  function initSpeakCopy() {
    document.querySelectorAll(".js-speak").forEach(function (b) {
      b.addEventListener("click", function () { speak(b.getAttribute("data-speak") || ""); });
    });
    document.querySelectorAll(".js-copy").forEach(function (b) {
      b.addEventListener("click", function () { copyText(b.getAttribute("data-copy") || "", T.copiedKo); });
    });
  }

  // ── 히어로 영상: 여러 클립 크로스페이드 회전 ──────────────────────
  function initVideo() {
    var v = $("hero-video"); if (!v) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var conn = navigator.connection || {};
    var et = conn.effectiveType || "";
    if (reduce || conn.saveData || et === "2g" || et === "slow-2g") {
      v.removeAttribute("src"); v.style.display = "none";
      var st = $("hero-still"); if (st) st.hidden = false;
      return;
    }
    var clips = [];
    try { clips = JSON.parse(v.getAttribute("data-clips") || "[]"); } catch (e) { clips = []; }
    if (!clips.length) return;
    var small = window.innerWidth < 640;
    var canWebm = v.canPlayType && v.canPlayType('video/webm; codecs="vp9"');
    var key = small ? (canWebm ? "webm480" : "mp4480") : (canWebm ? "webm" : "mp4");
    var cur = 0, playing = false, skip = {}, okCount = 0, failedAll = false;
    function showStill() {
      failedAll = true;
      layers.forEach(function (el) { el.style.display = "none"; el.removeAttribute("src"); });
      var st = $("hero-still"); if (st) st.hidden = false;
    }
    var layers = [v, document.createElement("video")];
    layers[1].className = "hero__video hero__video--b";
    layers[1].muted = true; layers[1].loop = true; layers[1].playsInline = true; layers[1].setAttribute("aria-hidden", "true");
    layers[1].preload = "auto"; layers[1].tabIndex = -1;
    layers[1].style.opacity = "0";
    v.parentNode.insertBefore(layers[1], v.nextSibling);
    v.style.transition = layers[1].style.transition = "opacity 1.1s ease";
    var active = 0;
    function nextIndex(i) {
      for (var k = 1; k <= clips.length; k++) { var j = (i + k) % clips.length; if (!skip[j]) return j; }
      return i;
    }
    function loadInto(idx, clipIdx, cb) {
      var el = layers[idx];
      el.dataset.clip = String(clipIdx);
      el.addEventListener("error", function () {
        skip[clipIdx] = 1;
        if (okCount === 0 && !failedAll) { showStill(); }
        cb && cb(false);
      }, { once: true });
      el.src = clips[clipIdx][key] || clips[clipIdx].poster;
      el.load();
      el.addEventListener("loadeddata", function () { okCount++; cb && cb(true); }, { once: true });
      var pr = el.play(); if (pr && pr.catch) pr.catch(function () {});
    }
    var started = false;
    function start() {
      if (started || failedAll) return; started = true;
      var first = nextIndex(-1); cur = first;
      loadInto(0, first, function () { playing = true; scheduleRotate(); });
    }
    function scheduleRotate() {
      setTimeout(function () {
        if (failedAll) return;
        if (document.hidden) { scheduleRotate(); return; }
        var ni = nextIndex(cur);
        if (ni === cur) { scheduleRotate(); return; }
        var other = 1 - active;
        loadInto(other, ni, function (ok) {
          if (!ok) { scheduleRotate(); return; }
          layers[other].style.opacity = "1"; layers[active].style.opacity = "0";
          setTimeout(function () { try { layers[active].pause(); } catch (e) {} }, 1200);
          active = other; cur = ni;
          scheduleRotate();
        });
      }, 8000);
    }
    function startAnim() {
      if ("requestIdleCallback" in window) window.requestIdleCallback(start, { timeout: 2500 });
      else setTimeout(start, 1200);
    }
    if (document.readyState === "complete") startAnim();
    else window.addEventListener("load", startAnim, { once: true });
    document.addEventListener("visibilitychange", function () {
      try { if (document.hidden) layers[active].pause(); else if (started) layers[active].play(); } catch (e) { /* noop */ }
    });
  }

  function init() {
    initPlanner();
    initLike();
    initShare();
    initPng();
    initSpeakCopy();
    initVideo();
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
