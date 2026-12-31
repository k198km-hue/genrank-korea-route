/* 코스 짜기 산식 — 브라우저 판. pipeline/planner.py 와 같은 규칙·같은 결과(테스트가 대조).
   2026-12-31 전면 재설계: 권역·구역·섬 단독 블록·영업시간·이동시간·체크인/아웃·막차. */
(function (global) {
  "use strict";
  var FULL_KINDS = { heritage: 1, attraction: 1, experience: 1, mountain: 1, themepark: 1, beach: 1, island: 1, village: 1 };
  var MEAL_KINDS = { food: 1, cafe: 1 };
  var MAX_LEG_MIN = 45;
  var VILLAGE_W6 = 0.55;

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
  function regionCapacityDays(rid, sites) {
    var n = 0;
    for (var i = 0; i < sites.length; i++) { var s = sites[i]; if (s.region === rid && usable(s)) n++; }
    return Math.floor(n / 2);
  }

  function planBlocks(days, norm, order, sites, regions) {
    var R = regions.regions, aff0 = regionAffinity(norm, order, sites, regions), aff = {}, cap = {}, r;
    for (r in R) aff[r] = r6(aff0[r] + (R[r].island ? 0.12 : 0));
    for (r in R) cap[r] = regionCapacityDays(r, sites);
    var seoulNonStay = 0;
    for (var i = 0; i < sites.length; i++) { var s = sites[i]; if (s.region === "seoul" && usable(s) && s.kind !== "stay") seoulNonStay++; }
    var seoulCap = Math.max(1, Math.floor(seoulNonStay / 3));
    if (days <= 2) return [["seoul", days]];
    var maxr = days <= 7 ? 2 : (days <= 10 ? 3 : 4);
    if (days <= 4) {
      var cands = ["gyeonggi", "gangwon"].filter(function (x) { return cap[x] >= 1; });
      cands.sort(function (a, b) { return (aff[b] - aff[a]) || (R[a].order - R[b].order); });
      return [["seoul", days - 1], [cands[0], 1]];
    }
    if (days <= 7) {
      var seoulDays = Math.min(seoulCap, Math.max(2, Math.floor(days * 0.5 + 0.5)), days - 2);
      var remaining = days - seoulDays, best = null;
      for (var pass = 0; pass < 2 && best === null; pass++) {
        var relax = pass === 1;
        for (r in R) {
          var cfg = R[r];
          if (r === "seoul") continue;
          if (cfg.island) {
            var mn = Number(cfg.min_days || 1), mx = Number(cfg.max_days || 1);
            if (!(mn <= remaining && remaining <= mx)) continue;
            if (r === "ulleungdo" && (days < 7 || aff0[r] < 0.3)) continue;
          } else if (cap[r] < remaining) continue;
          if (!relax && aff0[r] < 0.12) continue;
          if (best === null || aff[r] > best.aff || (aff[r] === best.aff && -cfg.order > -best.order)) best = { r: r, aff: aff[r], order: cfg.order };
        }
      }
      if (best === null) return [["seoul", days]];
      return [["seoul", seoulDays], [best.r, remaining]];
    }
    var sDays = Math.min(seoulCap, Math.max(3, Math.floor(days / 2)));
    var rem = days - sDays, chosen = [];
    var passes = [[false, false], [true, false], [true, true]];
    for (var pi = 0; pi < passes.length; pi++) {
      var relax2 = passes[pi][0], ignoreMaxr = passes[pi][1];
      while (rem > 0 && (ignoreMaxr || chosen.length < maxr - 1)) {
        var best2 = null;
        for (r in R) {
          var cfg2 = R[r];
          if (r === "seoul" || chosen.some(function (c) { return c[0] === r; })) continue;
          var bd;
          if (cfg2.island) {
            var mn2 = Number(cfg2.min_days || 1), mx2 = Number(cfg2.max_days || 1);
            if (rem < mn2) continue;
            if (r === "ulleungdo" && (days < 7 || aff0[r] < 0.3)) continue;
            bd = Math.min(rem, mx2);
          } else {
            if (cap[r] < 1) continue;
            bd = Math.min(rem, cap[r], Number(cfg2.typical !== undefined ? cfg2.typical : 2));
            if (bd < 1) continue;
          }
          if (!relax2 && aff0[r] < 0.12) continue;
          if (best2 === null || aff[r] > best2.aff || (aff[r] === best2.aff && -cfg2.order > -best2.order)) best2 = { r: r, bd: bd, aff: aff[r] };
        }
        if (best2 === null) break;
        chosen.push([best2.r, best2.bd]);
        rem -= best2.bd;
      }
      if (rem <= 0) break;
    }
    for (var ci = 0; ci < chosen.length && rem > 0; ci++) {
      var rr = chosen[ci][0], nd = chosen[ci][1];
      var mx3 = Number(R[rr].max_days !== undefined ? R[rr].max_days : cap[rr]);
      var room = Math.min(cap[rr], mx3) - nd;
      if (room > 0) { var add = Math.min(room, rem); chosen[ci] = [rr, nd + add]; rem -= add; }
    }
    if (rem > 0) { var add2 = Math.min(rem, Math.max(0, seoulCap - sDays)); sDays += add2; rem -= add2; }
    sDays += rem;
    var list = [["seoul", sDays]].concat(chosen);
    var head = list.slice(0, 1);
    var tail = list.slice(1).sort(function (a, b) { return R[a[0]].order - R[b[0]].order; });
    return head.concat(tail);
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

  function buildDayItems(zoneSites, role, used, blockStay, scores, avoid, transfer, maxPlaces, hasPrevStay) {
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
      }
    }
    if (role === "final" && hasPrevStay) {
      var coS = Math.max(cur, 630);
      addNote("checkout", coS, coS + 30, "checkout");
      cur = coS + 30;
    }
    // 점심
    var meals = avail.filter(function (s) { return MEAL_KINDS[s.kind] && s.duration === "meal"; });
    if (placedN < maxPlaces) {
      var lr = candidatePick(meals, "lunch", Math.max(720, cur), 90, prev, used, scores);
      if (lr) { addPlace(lr[0], "lunch", lr[1], lr[1] + 90, lr[2], false); cur = lr[1] + 90; }
    }
    // 오후
    var fullSel = items.some(function (i) { return i.full; });
    if (!fullSel && placedN < maxPlaces) {
      var afterDur = role === "final" ? 90 : 120;
      var hs = avail.filter(function (s) { return s.duration === "half" && FULL_KINDS[s.kind]; });
      var ar = candidatePick(hs, "afternoon", Math.max(840, cur), afterDur, prev, used, scores);
      if (ar) { addPlace(ar[0], "afternoon", ar[1], ar[1] + afterDur, ar[2], false); cur = ar[1] + afterDur; }
    }
    // 숙박
    var staySite = null;
    if (!isFinal) {
      var stayCands = avail.filter(function (s) { return s.kind === "stay"; });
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
        if (blockStay && s.id === blockStay.id) break;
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
      else if (!((role === "travel_in" || role === "travel_in_final") && cur > 810)) notes.push(["lunch", 720, 780, "free_lunch"]);
    }
    if (!filled.afternoon && !fullS) notes.push(["afternoon", 840, role !== "final" ? 960 : 900, "free_afternoon"]);
    if (!filled.dinner && !isFinal) notes.push(["dinner", 1080, 1170, "free_dinner"]);
    if (!filled.stay && !isFinal) notes.push(["stay", 1030, 1050, "no_stay"]);
    for (var ni = 0; ni < notes.length; ni++) {
      var key = notes[ni][0], stt = notes[ni][1], enn = notes[ni][2], tk = notes[ni][3], st2;
      if (stt <= 0) continue;
      if (tk === "lunch_onsite") st2 = 720;
      else {
        st2 = stt;
        for (var m = 0; m < items.length; m++) {
          var it = items[m];
          if (hhmm(it.end) > st2 && hhmm(it.start) < enn && it.key !== "checkout") st2 = Math.max(st2, hhmm(it.end));
        }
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
    var blocks = planBlocks(days, norm, order, sitesPlan, regions);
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
      sitesPlan.forEach(function (s) { if (s.region === rid && usable(s) && s.kind !== "stay") M++; });
      var quota = nd > 0 ? Math.max(1, Math.min(4, Math.floor(M / nd))) : 4;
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
          res = buildDayItems([], role, used, blockStay, scores, avoid, transfer, quota, prevHadStay);
          items = res.items; blockStay = res.stay;
        } else {
          var chosenRes = null;
          for (var zi = 0; zi < zc.length; zi++) {
            var usedTry = Object.assign({}, used);
            var tryRes = buildDayItems(zc[zi].zs, role, usedTry, blockStay, scores, avoid, transfer, quota, prevHadStay);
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
