/* 코스 짜기 산식 — 브라우저 판. pipeline/planner.py 와 같은 규칙·같은 결과(테스트가 대조).
   2026-12-31 전면 재설계: 권역·구역·섬 단독 블록·영업시간·이동시간·체크인/아웃·막차. */
(function (global) {
  "use strict";
  var FULL_KINDS = { heritage: 1, attraction: 1, experience: 1, mountain: 1, themepark: 1, beach: 1, island: 1, village: 1 };
  var MEAL_KINDS = { food: 1, cafe: 1 };
  var MAX_LEG_MIN = 45;
  var VILLAGE_W6 = 0.75;

  function haversine(lat1, lon1, lat2, lon2) {
    var R = 6371.0, rad = Math.PI / 180;
    var p1 = lat1 * rad, p2 = lat2 * rad, dp = (lat2 - lat1) * rad, dl = (lon2 - lon1) * rad;
    var a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * R * Math.asin(Math.sqrt(Math.min(1.0, a)));
  }
  function hhmm(s) { var p = s.split(":"); return parseInt(p[0], 10) * 60 + parseInt(p[1], 10); }
  function fmt(m) { m = Math.round(m); var h = Math.floor(m / 60), mm = m % 60; return (h < 10 ? "0" : "") + h + ":" + (mm < 10 ? "0" : "") + mm; }
  function r6(x) { return Math.round(x * 1e6) / 1e6; }
  function transit(km) {
    if (km <= 1.2) return ["walk", Math.max(3, Math.round(km / 4.5 * 60))];
    return ["transit", Math.round(6 + 2.0 * km)];
  }
  function usable(s) { return (s.duration === "half" || s.duration === "full" || s.duration === "meal" || s.duration === "stay") && s.kind !== "hub" && s.kind !== "stay"; }

  function normalizePct(pct, themes, defaultPct) {
    var placeable = themes.filter(function (t) { return t.placeable; }).map(function (t) { return t.id; });
    var vals = {}, total = 0, i, tid;
    for (i = 0; i < placeable.length; i++) {
      tid = placeable[i];
      var raw = pct[tid] !== undefined ? pct[tid] : pct[String(tid)];
      vals[tid] = Math.max(0, Math.round(Number(raw || 0)));
      total += vals[tid];
    }
    if (total <= 0) {
      total = 0;
      for (i = 0; i < placeable.length; i++) { tid = placeable[i]; vals[tid] = Number(defaultPct[tid] || defaultPct[String(tid)] || 0); total += vals[tid]; }
      if (!total) total = 1;
    }
    var out = {};
    for (i = 0; i < placeable.length; i++) { tid = placeable[i]; out[tid] = vals[tid] / total; }
    return { norm: out, order: placeable };
  }

  function siteScore(site, norm, order) {
    var sum = 0, w = site.w || {};
    for (var i = 0; i < order.length; i++) { var tid = order[i]; sum += (norm[tid] || 0) * Number(w[String(tid)] || 0); }
    return sum;
  }

  function buildSites(places, villages, zones) {
    var sites = [], i;
    for (i = 0; i < places.length; i++) {
      var p = places[i];
      if (!p.zone || !zones[p.zone]) continue;
      sites.push({ id: p.id, slug: p.slug, name: p.name, name_en: p.name_en || "", zone: p.zone, region: zones[p.zone].region,
        kind: p.kind, duration: p.duration, lat: p.lat, lon: p.lon, theme_ids: p.theme_ids || [], w: p.w || {},
        unanimous: !!p.unanimous, mention: Number(p.mention_answers || 0), hours: p.hours || null, source: "genrank" });
    }
    for (i = 0; i < villages.length; i++) {
      var v = villages[i];
      if (!v.zone || !zones[v.zone]) continue;
      sites.push({ id: v.id, slug: v.id, name: v.name, name_en: v.name_en || "", zone: v.zone, region: zones[v.zone].region,
        kind: "village", duration: "half", lat: v.lat, lon: v.lon, theme_ids: [6], w: { "6": VILLAGE_W6 },
        unanimous: false, mention: 0, hours: null, source: "public" });
    }
    return sites;
  }

  function regionAffinity(norm, order, sites, regions) {
    var out = {}, rid, i, tid;
    for (rid in regions.regions) {
      var best = {}, nb = 0;
      for (i = 0; i < sites.length; i++) {
        var s = sites[i];
        if (s.region !== rid || !usable(s)) continue;
        for (var j = 0; j < order.length; j++) {
          tid = order[j];
          var w = s.kind === "village" ? (tid === 6 ? VILLAGE_W6 : 0) : Number((s.w || {})[String(tid)] || 0);
          if (w > (best[tid] || 0)) { best[tid] = w; }
        }
      }
      for (tid in best) nb++;
      var acc = 0;
      for (i = 0; i < order.length; i++) { tid = order[i]; acc += (norm[tid] || 0) * (best[tid] || 0); }
      out[rid] = r6(acc + 0.03 * Math.min(1.0, nb / 5));
    }
    return out;
  }
  function zoneActiveDays(zs, scores) {
    var half = 0, full = 0;
    for (var i = 0; i < zs.length; i++) {
      var s = zs[i];
      if (!(scores[s.id] > 0)) continue;
      if (MEAL_KINDS[s.kind] || s.kind === "stay") continue;
      if (s.duration === "half") half++;
      else if (s.duration === "full") full++;
    }
    return full + Math.floor((half + 1) / 2);
  }
  function regionCaps(sites, scores, regions) {
    var R = regions.regions, zones = regions.zones, caps = {}, byZone = {}, r, z, i;
    for (r in R) caps[r] = 0;
    for (i = 0; i < sites.length; i++) {
      var s = sites[i];
      if (!usable(s)) continue;
      (byZone[s.zone] = byZone[s.zone] || []).push(s);
    }
    for (z in byZone) {
      var rg = zones[z] ? zones[z].region : null;
      if (rg && R[rg]) caps[rg] = (caps[rg] || 0) + zoneActiveDays(byZone[z], scores);
    }
    for (r in R) {
      if (caps[r] > 0) continue;
      var meals = 0, stays = 0;
      for (i = 0; i < sites.length; i++) {
        var t = sites[i];
        if (t.region !== r) continue;
        if (usable(t) && MEAL_KINDS[t.kind] && scores[t.id] > 0) meals++;
        if (t.kind === "stay" && scores[t.id] > 0) stays++;
      }
      caps[r] = Math.max(Math.floor((meals + 1) / 2), stays);
    }
    return caps;
  }
  function planBlocks(days, norm, order, sites, regions, scores) {
    var R = regions.regions, aff0 = regionAffinity(norm, order, sites, regions), aff = {}, caps, r;
    for (r in R) aff[r] = r6(aff0[r] + (R[r].island ? 0.12 : 0));
    caps = regionCaps(sites, scores, regions);
    function isIsland(x) { return !!R[x].island; }
    function mn(x) { return isIsland(x) ? Number(R[x].min_days || 1) : 1; }
    function mx(x) { return isIsland(x) ? Number(R[x].max_days !== undefined ? R[x].max_days : caps[x]) : caps[x]; }
    function maxAlloc(x) { return x === "ulleungdo" ? mx(x) : Math.min(mx(x), caps[x]); }
    function eligible(x) {
      var c = caps[x] || 0;
      if (c <= 0) return false;
      if (x === "ulleungdo") return days >= 7 && aff0[x] >= 0.3;
      if (isIsland(x) && (days < mn(x) || c < mn(x))) return false;
      return true;
    }
    var ord = [];
    for (r in R) if (eligible(r)) ord.push(r);
    ord.sort(function (a, b) { return (aff[b] - aff[a]) || (R[a].order - R[b].order); });
    if (!ord.length) return [["seoul", days]];
    var alloc = {}, rem = days;
    function give(x, n) {
      n = Math.max(0, Math.min(rem, Math.floor(n)));
      if (n <= 0) return 0;
      alloc[x] = (alloc[x] || 0) + n; rem -= n; return n;
    }
    function keysOf(o) { return Object.keys(o); }
    var p0 = ord[0];
    var want = days <= 2 ? days : Math.floor((days + 1) / 2);
    if (isIsland(p0)) give(p0, Math.min(maxAlloc(p0), Math.max(mn(p0), want)));
    else give(p0, Math.min(caps[p0], want));
    var maxRegions = days <= 7 ? 2 : (days <= 10 ? 3 : 4);
    function inAlloc(x) { return Object.prototype.hasOwnProperty.call(alloc, x); }
    if (days <= 4 && p0 === "seoul" && rem > 0) {
      for (var i1 = 1; i1 < ord.length; i1++) {
        var q1 = ord[i1];
        if (q1 === "gyeonggi" || q1 === "gangwon") { give(q1, Math.min(rem, Number(R[q1].typical !== undefined ? R[q1].typical : 1), caps[q1])); break; }
      }
    }
    if (days >= 5 && days <= 7 && rem > 0) {
      for (var i2 = 1; i2 < ord.length; i2++) {
        var q2 = ord[i2];
        if (isIsland(q2) && mn(q2) <= rem && rem <= maxAlloc(q2) && !inAlloc(q2)) { give(q2, rem); break; }
      }
    }
    for (var i3 = 1; i3 < ord.length; i3++) {
      if (rem <= 0 || keysOf(alloc).length >= maxRegions) break;
      var q3 = ord[i3];
      if (inAlloc(q3)) continue;
      if (isIsland(q3)) {
        var blk = Math.min(maxAlloc(q3), rem);
        if (blk < mn(q3)) continue;
        give(q3, blk);
      } else {
        give(q3, Math.min(Number(R[q3].typical !== undefined ? R[q3].typical : 1), caps[q3]));
      }
    }
    var guard = 0;
    while (rem > 0 && guard < 20) {
      guard++;
      var progressed = false, ks = keysOf(alloc), k;
      for (k = 0; k < ks.length; k++) {
        var rr = ks[k], room = maxAlloc(rr) - alloc[rr];
        if (room > 0) { give(rr, room); progressed = true; if (rem <= 0) break; }
      }
      if (rem <= 0) break;
      for (var i4 = 0; i4 < ord.length; i4++) {
        var q4 = ord[i4];
        if (inAlloc(q4)) continue;
        if (isIsland(q4)) {
          var blk2 = Math.min(maxAlloc(q4), rem);
          if (blk2 < mn(q4)) continue;
          give(q4, blk2);
        } else give(q4, Math.min(caps[q4], rem));
        progressed = true;
        if (rem <= 0) break;
      }
      if (!progressed) break;
    }
    if (rem > 0) alloc[p0] = (alloc[p0] || 0) + rem;
    var blocks = [];
    for (r in alloc) if (alloc[r] > 0) blocks.push([r, alloc[r]]);
    blocks.sort(function (a, b) { return R[a[0]].order - R[b[0]].order; });
    return blocks;
  }

  function hoursFit(site, slot, earliest, dur) {
    var h = site.hours;
    if (!h) return earliest;
    var o = hhmm(h.open), c = hhmm(h.close), br = h.break, w0, w1;
    if (slot === "lunch") { w0 = o; w1 = br ? hhmm(br[0]) : c; }
    else if (slot === "dinner") { w0 = br ? hhmm(br[1]) : o; w1 = c; }
    else { w0 = o; w1 = c; }
    var st = Math.max(earliest, w0);
    if (st + dur > w1) return null;
    return st;
  }
  function leg(prev, site) {
    if (!prev) return null;
    if (prev.lat === null || prev.lat === undefined || site.lat === null || site.lat === undefined) return [null, "transit", 20];
    var km = haversine(prev.lat, prev.lon, site.lat, site.lon);
    var t = transit(km);
    return [Math.round(km * 10) / 10, t[0], t[1]];
  }
  function cmpKey(a, b) { // a,b: [num, num, num, num, str]
    for (var i = 0; i < 4; i++) { if (a[i] !== b[i]) return a[i] > b[i] ? 1 : -1; }
    return a[4] > b[4] ? 1 : (a[4] < b[4] ? -1 : 0);
  }
  function candidatePick(avail, slot, earliest, dur, prev, used, scores) {
    var best = null;
    for (var i = 0; i < avail.length; i++) {
      var s = avail[i];
      if (used[s.id]) continue;
      if (!(scores[s.id] > 0)) continue;
      var lg = prev ? leg(prev, s) : null;
      var t0 = earliest;
      if (lg) { if (lg[2] > MAX_LEG_MIN) continue; t0 = Math.max(earliest, prev._end + lg[2]); }
      var st = hoursFit(s, slot, t0, dur);
      if (st === null) continue;
      var sc = scores[s.id] || 0;
      var key = [r6(sc), -s.mention, -(s.kind === "village" ? 9 : 0), -s.name.length, s.name];
      if (best === null || cmpKey(key, best.key) > 0) best = { key: key, s: s, st: st, leg: lg };
    }
    if (best === null) return null;
    return [best.s, best.st, best.leg];
  }

  function buildDayItems(zoneSites, role, used, blockStay, scores, avoid, transfer, maxPlaces, hasPrevStay, foodOff, daysLeft) {
    var avail = zoneSites.filter(function (s) { return !(avoid && s.unanimous); });
    var items = [], prev = null, cur = 570, stayNoteNeeded = false, placedN = 0;
    function addNote(key, start, end, tk) {
      items.push({ key: key, start: fmt(start), end: fmt(end), place_id: null, text_key: tk, km: null, mode: null, minutes: null, dur_min: end - start, full: false });
    }
    function addPlace(site, key, start, end, lg, full) {
      if (key !== "stay") placedN++;
      var sc = Object.assign({}, site); sc._end = end;
      items.push({ key: key, start: fmt(start), end: fmt(end), place_id: site.id, text_key: null,
        km: lg ? lg[0] : null, mode: lg ? lg[1] : null, minutes: lg ? lg[2] : null, dur_min: end - start, full: !!full });
      prev = sc; used[site.id] = 1;
    }
    var isFinal = role === "final" || role === "travel_in_final";
    var isTravelIn = role === "travel_in" || role === "travel_in_final";
    if (role === "arrival") { addNote("arrive", 570, 590, "arrive"); cur = 590; }
    else if (isTravelIn) {
      addNote("checkout", 510, 520, "checkout");
      var arr = 520 + Number(transfer.minutes);
      items.push({ key: "transfer", start: fmt(520), end: fmt(arr), place_id: null, text_key: "transfer", km: null, mode: transfer.mode, minutes: Number(transfer.minutes), dur_min: Number(transfer.minutes), full: false });
      cur = arr;
    } else if (role === "final") { cur = hasPrevStay ? 540 : 570; }

    var morningDur = (role === "final" && hasPrevStay) ? 90 : 120;
    if ((!isTravelIn) || cur <= 600) {
      var halfs = avail.filter(function (s) { return s.duration === "half" && FULL_KINDS[s.kind]; });
      var fulls = role !== "final" ? avail.filter(function (s) { return s.duration === "full" && FULL_KINDS[s.kind]; }) : [];
      var bestHalf = placedN < maxPlaces ? candidatePick(halfs, "morning", role === "final" ? 540 : Math.max(cur, 570), morningDur, null, used, scores) : null;
      var bestFull = (role !== "final" && placedN < maxPlaces) ? candidatePick(fulls, "morning", Math.max(cur, 570), 420, null, used, scores) : null;
      if (bestFull && (!bestHalf || (scores[bestFull[0].id] || 0) >= (scores[bestHalf[0].id] || 0))) {
        addPlace(bestFull[0], "morning", bestFull[1], bestFull[1] + 420, null, true);
        cur = bestFull[1] + 420;
      } else if (bestHalf) {
        addPlace(bestHalf[0], "morning", bestHalf[1], bestHalf[1] + morningDur, null, false);
        cur = bestHalf[1] + morningDur;
      } else if (role === "final" && placedN < maxPlaces) {
        var fullsF = avail.filter(function (s) { return s.duration === "full" && FULL_KINDS[s.kind]; });
        var bf = candidatePick(fullsF, "morning", Math.max(cur, 540), morningDur, null, used, scores);
        if (bf) { addPlace(bf[0], "morning", bf[1], bf[1] + morningDur, null, false); cur = bf[1] + morningDur; }
      }
    }
    if (role === "final" && hasPrevStay) {
      var coS = Math.max(cur, 630);
      addNote("checkout", coS, coS + 30, "checkout");
      cur = coS + 30;
    }
    // 점심 (종일 장소가 오전~오후를 채운 날은 현장 점심 메모로 대신한다)
    var fullSel = items.some(function (i) { return i.full; });
    if (!fullSel && placedN < maxPlaces) {
      var meals = avail.filter(function (s) { return MEAL_KINDS[s.kind] && s.duration === "meal"; });
      var lr = candidatePick(meals, "lunch", Math.max(720, cur), 90, prev, used, scores);
      if (lr) { addPlace(lr[0], "lunch", lr[1], lr[1] + 90, lr[2], false); cur = lr[1] + 90; }
    }
    // 오후
    if (!fullSel && placedN < maxPlaces) {
      var afterDur = role === "final" ? 90 : 120;
      var hs = avail.filter(function (s) { return s.duration === "half" && FULL_KINDS[s.kind]; });
      var ar = candidatePick(hs, "afternoon", Math.max(840, cur), afterDur, prev, used, scores);
      if (!ar && ((!isTravelIn) || daysLeft <= 1)) {
        var fs2 = avail.filter(function (s) { return s.duration === "full" && FULL_KINDS[s.kind]; });
        ar = candidatePick(fs2, "afternoon", Math.max(840, cur), 180, prev, used, scores);
        if (ar) afterDur = 180;
      }
      if (ar) { addPlace(ar[0], "afternoon", ar[1], ar[1] + afterDur, ar[2], false); cur = ar[1] + afterDur; }
    }
    // 숙박
    var staySite = null;
    if (!isFinal) {
      var stayCands = avail.filter(function (s) { return s.kind === "stay"; });
      stayCands.sort(function (a, b) {
        var sa = scores[a.id] || 0, sb = scores[b.id] || 0;
        if (sa !== sb) return sb - sa;
        if (a.mention !== b.mention) return b.mention - a.mention;
        if (a.name.length !== b.name.length) return a.name.length - b.name.length;
        return a.name > b.name ? 1 : (a.name < b.name ? -1 : 0);
      });
      var needStart = Math.max(900, cur);
      var candSites = [];
      if (blockStay) candSites.push(blockStay);
      for (var i = 0; i < stayCands.length; i++) { if (!blockStay || stayCands[i].id !== blockStay.id) candSites.push(stayCands[i]); }
      var pick = null;
      for (var k = 0; k < candSites.length; k++) {
        var s = candSites[k];
        var lg = leg(prev, s);
        if (lg && lg[2] > MAX_LEG_MIN) continue;
        var st = Math.max(needStart, 900 + (lg ? lg[2] : 0));
        st = Math.max(st, 900);
        if (prev && lg) st = Math.max(st, prev._end + lg[2]);
        pick = { s: s, st: st, lg: lg };
        break;   // candidates are sorted best-first: the first valid stay is the best stay
      }
      if (pick) {
        var en = pick.st + 20;
        items.push({ key: "stay", start: fmt(pick.st), end: fmt(en), place_id: pick.s.id, text_key: null,
          km: pick.lg ? pick.lg[0] : null, mode: pick.lg ? pick.lg[1] : null, minutes: pick.lg ? pick.lg[2] : null, dur_min: 20, full: false });
        staySite = pick.s;
        var copy = Object.assign({}, pick.s); copy._end = en; prev = copy; cur = en;
      }
    }
    // 저녁
    if (!isFinal && placedN < maxPlaces) {
      var dinnerCands = avail.filter(function (s) { return s.kind === "food" && s.duration === "meal"; });
      var dr = candidatePick(dinnerCands, "dinner", Math.max(1080, cur), 90, prev, used, scores);
      if (dr) { addPlace(dr[0], "dinner", dr[1], dr[1] + 90, dr[2], false); cur = dr[1] + 90; }
    }
    // 복귀
    if (staySite && !isFinal) {
      var rl = leg(prev, staySite);
      if (rl && rl[0] !== null && prev && prev.id !== staySite.id) {
        var ret = prev._end + rl[2];
        items.push({ key: "return", start: fmt(ret), end: fmt(ret), place_id: null, text_key: "return", km: rl[0], mode: rl[1], minutes: rl[2], dur_min: 0, full: false });
        cur = ret;
      }
    }
    if (isFinal) addNote("depart", Math.max(cur, 900), Math.max(cur, 900) + 30, "depart");

    // 빈 슬롯 노트
    var filled = {}; items.forEach(function (i) { filled[i.key] = 1; });
    var fullS = items.some(function (i) { return i.full; });
    var notes = [];
    if (role !== "final" && !isTravelIn && !filled.morning && !fullS) notes.push(["morning", 570, 690, "free_morning"]);
    if (role === "final" && !filled.morning && !fullS) notes.push(["morning", 540, 630, "free_morning"]);
    if (!filled.lunch) {
      if (fullS) notes.push(["lunch", 720, 810, "lunch_onsite"]);
      else if (!((role === "travel_in" || role === "travel_in_final") && cur > 810)) notes.push(["lunch", 720, 780, foodOff ? "free_lunch_zero" : "free_lunch"]);
    }
    if (!filled.afternoon && !fullS) notes.push(["afternoon", 840, isFinal ? 900 : 960, "free_afternoon"]);
    if (!filled.dinner && !isFinal) notes.push(["dinner", 1080, 1170, foodOff ? "free_dinner_zero" : "free_dinner"]);
    if (!filled.stay && !isFinal) notes.push(["stay", 1030, 1050, "no_stay"]);
    for (var ni = 0; ni < notes.length; ni++) {
      var key = notes[ni][0], stt = notes[ni][1], enn = notes[ni][2], tk = notes[ni][3], st2;
      if (stt <= 0) continue;
      if (tk === "lunch_onsite") st2 = 720;
      else {
        st2 = stt;
        for (var m = 0; m < items.length; m++) {
          var it = items[m];
          if (hhmm(it.end) > st2 && hhmm(it.start) < enn && it.key !== "checkout" && it.key !== "stay") st2 = Math.max(st2, hhmm(it.end));
        }
        var hasDepart = items.some(function (it) { return it.key === "depart" && hhmm(it.start) <= st2; });
        if (hasDepart) continue;      // 출발 뒤에 '자유 시간' 메모를 붙이지 않는다
      }
      if (st2 + 20 > 1350) continue;
      items.push({ key: key, start: fmt(st2), end: fmt(Math.min(st2 + 20, 1350)), place_id: null, text_key: tk, km: null, mode: null, minutes: null, dur_min: 20, full: false });
    }
    items.sort(function (a, b) {
      var d = hhmm(a.start) - hhmm(b.start);
      if (d) return d;
      var pa = (a.place_id || a.key === "transfer" || a.key === "checkout" || a.key === "arrive") ? 0 : 1;
      var pb = (b.place_id || b.key === "transfer" || b.key === "checkout" || b.key === "arrive") ? 0 : 1;
      return pa - pb;
    });
    return { items: items, stay: staySite || blockStay };
  }

  function buildCourse(opts) {
    var days = Math.max(1, Math.min(14, parseInt(opts.days, 10) || 1));
    var avoid = !!opts.avoid, themes = opts.themes, places = opts.places, villages = opts.villages;
    var regions = opts.regions, defaultPct = opts.defaultPct;
    var zones = regions.zones;
    var sites = buildSites(places, villages, zones);
    var nz = normalizePct(opts.pct || {}, themes, defaultPct);
    var norm = nz.norm, order = nz.order;
    var scores = {};
    sites.forEach(function (s) { scores[s.id] = r6(siteScore(s, norm, order)); });
    var sitesPlan = sites.filter(function (s) { return !(avoid && s.unanimous); });
    var foodOff = (norm[4] || 0) <= 0;
    var blocks = planBlocks(days, norm, order, sitesPlan, regions, scores);
    var R = regions.regions;
    var zonesOf = {};
    for (var zid in zones) { var rg = zones[zid].region; (zonesOf[rg] = zonesOf[rg] || []).push(zid); }
    var byZone = {};
    sites.forEach(function (s) { (byZone[s.zone] = byZone[s.zone] || []).push(s); });

    var used = {}, itinerary = [], dayNo = 0, prevRegion = null, prevHadStay = false;
    for (var bi = 0; bi < blocks.length; bi++) {
      var rid = blocks[bi][0], nd = blocks[bi][1];
      var blockStay = null, zoneUsed = {};
      var M = 0;
      sitesPlan.forEach(function (s) { if (s.region === rid && usable(s) && s.kind !== "stay" && scores[s.id] > 0) M++; });
      var quota = nd > 0 ? Math.max(1, Math.min(4, Math.floor((M + nd - 1) / nd))) : 4;
      for (var di = 0; di < nd; di++) {
        dayNo++;
        var role;
        if (dayNo === days && bi === 0 && nd === 1 && days === 1) role = "final";
        else if (dayNo === 1) role = "arrival";
        else if (dayNo === days && bi > 0 && di === 0) role = "travel_in_final";
        else if (dayNo === days) role = "final";
        else if (bi > 0 && di === 0) role = "travel_in";
        else role = "normal";
        var transfer = null;
        if (role === "travel_in" || role === "travel_in_final") {
          var tr = R[rid].transfer;
          transfer = { mode: tr.mode, minutes: Number(tr.minutes), from: prevRegion, to: rid };
        }
        var zc = [];
        (zonesOf[rid] || []).forEach(function (z, idx) {
          var zs = (byZone[z] || []).filter(function (s) { return !used[s.id] && !(avoid && s.unanimous); });
          if (!zs.length) return;
          var top = Math.max.apply(null, zs.map(function (s) { return scores[s.id] || 0; }));
          zc.push({ key: [r6(top * (!zoneUsed[z] ? 1.0 : 0.55)), zs.length, -idx], zid: z, zs: zs });
        });
        zc.sort(function (a, b) { for (var i = 0; i < 3; i++) { if (a.key[i] !== b.key[i]) return b.key[i] - a.key[i]; } return 0; });
        var zone, items, res, fallback = null;
        if (!zc.length) {
          zone = (zonesOf[rid] || ["?"])[0];
          res = buildDayItems([], role, used, blockStay, scores, avoid, transfer, quota, prevHadStay, foodOff, nd - di);
          items = res.items; blockStay = res.stay;
        } else {
          var chosenRes = null;
          for (var zi = 0; zi < zc.length; zi++) {
            var usedTry = Object.assign({}, used);
            var tryRes = buildDayItems(zc[zi].zs, role, usedTry, blockStay, scores, avoid, transfer, quota, prevHadStay, foodOff, nd - di);
            var nPlaces = tryRes.items.filter(function (i) { return i.place_id && i.key !== "stay"; }).length;
            var nAll = tryRes.items.filter(function (i) { return i.place_id; }).length;
            if (!fallback) fallback = { zid: zc[zi].zid, res: tryRes, usedTry: usedTry };
            if (nPlaces > 0 || nAll > 0) { chosenRes = { zid: zc[zi].zid, res: tryRes, usedTry: usedTry }; break; }
          }
          if (!chosenRes) chosenRes = fallback;
          zone = chosenRes.zid; items = chosenRes.res.items; blockStay = chosenRes.res.stay; used = chosenRes.usedTry;
        }
        zoneUsed[zone] = (zoneUsed[zone] || 0) + 1;
        itinerary.push({ day: dayNo, region: rid, zone: zone, role: role, transfer: transfer, items: items });
        prevHadStay = items.some(function (i) { return i.key === "stay" && i.place_id; });
      }
      prevRegion = rid;
    }
    var sigSrc = itinerary.map(function (d) { return d.day + ":" + d.items.map(function (i) { return i.key + "/" + (i.place_id == null ? "None" : i.place_id) + "/" + i.start; }).join(","); }).join("|");
    var pctRounded = {};
    order.forEach(function (t) { pctRounded[t] = Math.round((norm[t] || 0) * 100); });
    var pctIn = {};
    for (var t = 1; t <= 10; t++) { var v = opts.pct ? (opts.pct[t] !== undefined ? opts.pct[t] : opts.pct[String(t)]) : 0; pctIn[t] = Math.round(Number(v || 0)); }
    var share = checkSig(days, pctIn, avoid);
    var sig = sha1(share + "|" + sigSrc).slice(0, 10);
    var pctNorm = {};
    order.forEach(function (t) { pctNorm[String(t)] = Math.round((norm[t] || 0) * 1000) / 10; });
    return { days: days, pct_norm: pctNorm, blocks: blocks.map(function (b) { return { region: b[0], days: b[1] }; }),
      itinerary: itinerary, sig: sig, share: share };
  }

  function checkSig(days, pct, avoid) {
    var p = [];
    for (var t = 1; t <= 10; t++) p.push(String(Math.round(Number(pct[t] || 0))));
    return "d" + days + "-p" + p.join(".") + "-a" + (avoid ? 1 : 0);
  }

  // SHA-1 (작은 문자열용, 공유 서명 sig 계산에만 사용)
  function sha1(msg) {
    function rotl(n, s) { return (n << s) | (n >>> (32 - s)); }
    var utf8 = unescape(encodeURIComponent(msg)), bytes = [], i;
    for (i = 0; i < utf8.length; i++) bytes.push(utf8.charCodeAt(i));
    var ml = bytes.length * 8;
    bytes.push(0x80);
    while (bytes.length % 64 !== 56) bytes.push(0);
    for (i = 7; i >= 0; i--) bytes.push((i >= 4 ? 0 : (ml >>> (i * 8)) & 0xff));
    var h0 = 0x67452301, h1 = 0xEFCDAB89, h2 = 0x98BADCFE, h3 = 0x10325476, h4 = 0xC3D2E1F0;
    var w = new Array(80);
    for (var off = 0; off < bytes.length; off += 64) {
      for (i = 0; i < 16; i++) w[i] = (bytes[off + i * 4] << 24) | (bytes[off + i * 4 + 1] << 16) | (bytes[off + i * 4 + 2] << 8) | bytes[off + i * 4 + 3];
      for (i = 16; i < 80; i++) w[i] = rotl(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
      var a = h0, b = h1, c = h2, d = h3, e = h4, f, k;
      for (i = 0; i < 80; i++) {
        if (i < 20) { f = (b & c) | ((~b) & d); k = 0x5A827999; }
        else if (i < 40) { f = b ^ c ^ d; k = 0x6ED9EBA1; }
        else if (i < 60) { f = (b & c) | (b & d) | (c & d); k = 0x8F1BBCDC; }
        else { f = b ^ c ^ d; k = 0xCA62C1D6; }
        var temp = (rotl(a, 5) + f + e + k + w[i]) | 0;
        e = d; d = c; c = rotl(b, 30); b = a; a = temp;
      }
      h0 = (h0 + a) | 0; h1 = (h1 + b) | 0; h2 = (h2 + c) | 0; h3 = (h3 + d) | 0; h4 = (h4 + e) | 0;
    }
    function hex(n) { var s = (n >>> 0).toString(16); while (s.length < 8) s = "0" + s; return s; }
    return hex(h0) + hex(h1) + hex(h2) + hex(h3) + hex(h4);
  }

  global.TFPlanner = { buildCourse: buildCourse, checkSig: checkSig, haversine: haversine, fmt: fmt, hhmm: hhmm };
})(typeof window !== "undefined" ? window : globalThis);
