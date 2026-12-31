/* app.js — 열 가지 한국: 첫 화면 코스 계산·렌더, 좋아요/공유/PNG, 전화 카드 듣기·복사, 히어로 영상 로딩 */
(function () {
  "use strict";
  var body = document.body;
  var ROOT = body.getAttribute("data-root") || "";
  var LANG = body.getAttribute("data-lang") || "ko";
  var PREFIX = body.getAttribute("data-lang-prefix") || "";

  var T = {
    ko: {
      day: "DAY", evidence: "AI 답변", evidence2: "건에서 언급", questions: "질문", week: "측정",
      unanimous: "AI 만장일치", dist: "앞 장소에서 직선", callCard: "전화·통역 카드", village: "농어촌체험휴양마을", public: "공공데이터",
      openCard: "통화 카드 열기", noCourse: "배정할 수 있는 장소가 없습니다.", copied: "공유 링크를 복사했습니다.", copyFail: "복사가 되지 않았습니다 — 주소창의 링크를 복사해 주세요.",
      liked: "좋아요한 코스 (이 브라우저에 저장)", likeOn: "좋아요함", likeOff: "이 코스 좋아요", pngSaved: "일정 PNG를 저장했습니다.", pngFail: "PNG 저장을 지원하지 않는 환경입니다.",
      speakNo: "이 브라우저는 한국어 읽어 주기를 지원하지 않습니다.", copiedKo: "한국어 문장을 복사했습니다.",
      totalFmt: function (s) { return "합계 " + s + "%"; },
      normNote: function (s) { return "합계 " + s + "% → 100%로 환산"; }
    },
    en: {
      day: "DAY", evidence: "Named in", evidence2: " AI answers", questions: "questions", week: "measured",
      unanimous: "AI unanimous", dist: "straight line from previous", callCard: "Call & 1330 card", village: "Rural village", public: "public data",
      openCard: "Open call card", noCourse: "No places left to assign.", copied: "Share link copied.", copyFail: "Copy failed — copy the address bar link.",
      liked: "Routes you liked (saved in this browser)", likeOn: "Liked", likeOff: "Like this route", pngSaved: "Route PNG saved.", pngFail: "PNG save is not supported here.",
      speakNo: "This browser cannot speak Korean.", copiedKo: "Korean sentence copied.",
      totalFmt: function (s) { return "total " + s + "%"; },
      normNote: function (s) { return "total " + s + "% → rescaled to 100%"; }
    }
  }[LANG];

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function $(id) { return document.getElementById(id); }
  function msg(text) { var el = $("action-msg"); if (el) { el.textContent = text; } }

  var dataEl = $("planner-data");
  var DATA = dataEl ? JSON.parse(dataEl.textContent) : null;
  var PLACES = {}, THEMES = {}, VILLAGES = {};
  if (DATA) {
    DATA.places.forEach(function (p) { PLACES[p.id] = p; });
    DATA.themes.forEach(function (t) { THEMES[t.id] = t; });
    DATA.villages.forEach(function (v) { if (!VILLAGES[v.anchor]) VILLAGES[v.anchor] = v; });
  }

  function themeName(tid) { var t = THEMES[tid]; return t ? (LANG === "ko" ? t.name_ko : t.name_en) : ""; }
  function shortModel(m) {
    var map = {
      "anthropic/claude-haiku-5.5": "Claude Haiku 5.5", "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
      "openai/gpt-6-luna": "GPT-6 Luna", "serpapi/google-ai-overview": "Google AI Overviews",
      "serpapi/naver-ai-mode": "Naver AI Tab", "serpapi/naver-ai-overview": "Naver AI Briefing"
    };
    return map[m] || String(m || "").split("/").pop();
  }

  // ── 코스 렌더 (서버 템플릿 _course_days.html 과 같은 구조) ──────────
  function renderCourse(course) {
    var out = $("course-out");
    if (!out) return;
    if (!course.itinerary.length || !course.itinerary.some(function (d) { return d.length; })) {
      out.innerHTML = '<p class="note">' + esc(T.noCourse) + "</p>";
      return;
    }
    var html = "";
    course.itinerary.forEach(function (day, di) {
      if (!day.length) return;
      var dayThemes = [], seen = {};
      day.forEach(function (x) { if (!seen[x.theme_id]) { seen[x.theme_id] = 1; dayThemes.push(x.theme_id); } });
      var stops = "", prev = null;
      day.forEach(function (x) {
        var p = PLACES[x.place_id];
        if (!p) return;
        var hit = p.theme_hits[String(x.theme_id)] || { answers: 0, of: 0, questions: 0, questions_of: 0, pct: 0 };
        var dist = null;
        if (prev && prev.lat != null && p.lat != null) dist = Math.round(TFPlanner.haversine(prev.lat, prev.lon, p.lat, p.lon));
        var ev = LANG === "ko"
          ? T.evidence + " " + hit.answers + "/" + hit.of + T.evidence2 + " · " + T.questions + " " + hit.questions + "/" + hit.questions_of + " · " + hit.pct + "%"
          : "Named in " + hit.answers + " of " + hit.of + " AI answers (" + hit.questions + " of " + hit.questions_of + " questions, " + hit.pct + "%)";
        var s = '<li class="stop" data-place="' + esc(p.id) + '" data-theme="' + x.theme_id + '">';
        s += '<p class="stop__top"><span class="stop__theme">' + esc(themeName(x.theme_id)) + "</span>";
        if (p.unanimous) s += '<span class="badge badge--u">' + esc(T.unanimous) + "</span>";
        if (dist !== null) s += '<span class="stop__dist">' + esc(T.dist) + " " + dist + " km</span>";
        s += "</p>";
        s += '<h4 class="stop__name"><a href="' + ROOT + PREFIX + "place/" + esc(p.slug) + '/">' + esc(p.name) + "</a>" + (p.name_en ? '<span class="stop__en">' + esc(p.name_en) + "</span>" : "") + "</h4>";
        s += '<p class="stop__ev">' + esc(ev) + ' · <a href="' + esc(p.genrank_url) + '" target="_blank" rel="noopener">GenRank.com ↗</a> · ' + esc(T.week) + " " + esc(DATA.week_start) + "</p>";
        if (p.quote) s += '<p class="stop__quote">“' + esc(p.quote.length > 120 ? p.quote.slice(0, 120) + "…" : p.quote) + '” <span class="stop__qm">— ' + esc(shortModel(p.quote_model)) + "</span></p>";
        s += '<p class="stop__acts">' +
          '<a class="chip-link" href="https://map.kakao.com/?q=' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">카카오맵</a>' +
          '<a class="chip-link" href="https://map.naver.com/p/search/' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">네이버지도</a>' +
          '<a class="chip-link" href="https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(p.name) + '" target="_blank" rel="noopener">Google Maps</a>' +
          '<a class="chip-link chip-link--accent" href="' + ROOT + PREFIX + "call/" + esc(p.slug) + '/">' + esc(T.callCard) + "</a></p>";
        var v = (x.theme_id === 6) ? VILLAGES[p.id] : null;
        if (v) {
          s += '<div class="vmini"><p class="vmini__tag">' + esc(T.village) + " · " + v.distance_km + " km · " + esc(T.public) + "</p>" +
            '<p class="vmini__name">' + esc(v.name) + " <span>" + esc(v.sido) + " " + esc(v.sigungu) + "</span></p>" +
            '<p class="vmini__prog">' + esc(v.program.length > 64 ? v.program.slice(0, 64) + "…" : v.program) + "</p>" +
            '<p class="vmini__acts"><a class="btn btn--accent" href="tel:' + esc(v.phone_tel) + '">☎ ' + esc(v.phone) + '</a> <a class="btn" href="' + ROOT + PREFIX + "call/" + esc(v.id) + '/">' + esc(T.openCard) + "</a></p></div>";
        }
        s += "</li>";
        stops += s;
        prev = p;
      });
      html += '<section class="day" data-day="' + (di + 1) + '"><h3 class="day__h"><span class="day__n">' + T.day + " " + (di + 1) + '</span><span class="day__themes">' +
        dayThemes.map(function (t) { return '<span class="tbadge tbadge--' + esc(THEMES[t].key) + '">' + esc(themeName(t)) + "</span>"; }).join("") +
        '</span></h3><ol class="stops">' + stops + "</ol></section>";
    });
    out.innerHTML = html;
  }

  function renderHeroSummary(course) {
    var el = $("hero-summary");
    if (!el) return;
    var html = "";
    course.itinerary.slice(0, 3).forEach(function (day, di) {
      if (!day.length) return;
      html += '<p class="hs__day"><span class="hs__n">' + T.day + " " + (di + 1) + "</span>" +
        day.map(function (x) { return '<span class="hs__stop">' + esc(PLACES[x.place_id].name) + "</span>"; }).join(' <span class="hs__arrow" aria-hidden="true">→</span> ') + "</p>";
    });
    if (course.days > 3) html += '<p class="hs__day"><span class="hs__n">+' + (course.days - 3) + "</span></p>";
    el.innerHTML = html;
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
  function recompute(updateUrl) {
    if (!DATA) return;
    lastCourse = TFPlanner.buildCourse(state.days, state.pct, state.avoid, DATA);
    renderCourse(lastCourse);
    renderHeroSummary(lastCourse);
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
    if (h) recompute(false); else recompute(false);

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
  function initPng() {
    var btn = $("png-btn"); if (!btn) return;
    btn.addEventListener("click", function () {
      var course = lastCourse;
      if (!course && DATA) course = TFPlanner.buildCourse(state.days, state.pct, state.avoid, DATA);
      if (!course) { msg(T.pngFail); return; }
      try {
        var W = 1080;
        var nStops = course.itinerary.reduce(function (a, d) { return a + d.length; }, 0);
        var H = Math.max(1350, 300 + course.days * 46 + nStops * 84 + 90);
        var c = document.createElement("canvas");
        c.width = W; c.height = H;
        var x = c.getContext("2d");
        x.fillStyle = "#F4F1EA"; x.fillRect(0, 0, W, H);
        x.fillStyle = "#B23A1F"; x.fillRect(0, 0, 18, H);
        x.fillStyle = "#16181B"; x.font = "700 54px Pretendard, 'Noto Sans KR', sans-serif";
        x.fillText("열 가지 한국 · Ten Flavors", 64, 90);
        x.font = "700 40px Pretendard, 'Noto Sans KR', sans-serif";
        x.fillStyle = "#B23A1F";
        x.fillText(course.days + (LANG === "ko" ? "일 코스" : "-day route"), 64, 150);
        var y = 214;
        course.itinerary.forEach(function (day, di) {
          x.fillStyle = "#16181B"; x.font = "700 34px Pretendard, 'Noto Sans KR', sans-serif";
          x.fillText(T.day + " " + (di + 1), 64, y); y += 52;
          day.forEach(function (s, si) {
            var p = PLACES[s.place_id];
            x.font = "400 32px Pretendard, 'Noto Sans KR', sans-serif"; x.fillStyle = "#16181B";
            var line = (si + 1) + ". " + p.name + (p.name_en ? "  " + p.name_en : "");
            x.fillText(line.length > 40 ? line.slice(0, 40) + "…" : line, 96, y);
            x.font = "400 22px Pretendard, 'Noto Sans KR', sans-serif"; x.fillStyle = "#5E5A50";
            x.fillText(themeName(s.theme_id), 96, y + 28);
            y += 78;
          });
          y += 14;
        });
        x.fillStyle = "#5E5A50"; x.font = "400 22px Pretendard, 'Noto Sans KR', sans-serif";
        x.fillText("GenRank.com 2026-12-27 · k198km-hue.github.io/genrank-korea-route", 64, H - 40);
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

  // ── 히어로 영상 ──────────────────────────────────────────────
  function initVideo() {
    var v = $("hero-video"); if (!v) return;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var conn = navigator.connection || {};
    var et = conn.effectiveType || "";
    if (reduce || conn.saveData || et === "2g" || et === "slow-2g") {
      v.removeAttribute("src"); v.style.display = "none"; return;
    }
    var small = window.innerWidth < 640;
    var webm = v.getAttribute(small ? "data-webm-480" : "data-webm");
    var mp4 = v.getAttribute(small ? "data-mp4-480" : "data-mp4");
    var canWebm = v.canPlayType && v.canPlayType('video/webm; codecs="vp9"');
    var src = canWebm ? webm : mp4;
    function fail() { v.removeAttribute("src"); v.style.display = "none"; }
    function load() {
      if (v.getAttribute("data-loaded")) return;
      v.setAttribute("data-loaded", "1");
      v.addEventListener("error", fail, { once: true });
      v.src = src;
      try { v.load(); var pr = v.play(); if (pr && pr.catch) pr.catch(function () {}); } catch (e) { /* noop */ }
    }
    function afterPaint() {
      if ("requestIdleCallback" in window) window.requestIdleCallback(load, { timeout: 2500 });
      else setTimeout(load, 1200);
    }
    if (document.readyState === "complete") afterPaint();
    else window.addEventListener("load", afterPaint, { once: true });
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (e.isIntersecting && e.intersectionRatio >= 0.25) { if (v.src && v.paused) { var pr = v.play(); if (pr && pr.catch) pr.catch(function () {}); } }
          else { try { v.pause(); } catch (err) { /* noop */ } }
        });
      }, { threshold: [0, 0.25] }).observe(v);
    }
    document.addEventListener("visibilitychange", function () {
      try { if (document.hidden) v.pause(); else if (v.src && !reduce) v.play(); } catch (e) { /* noop */ }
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
