/* planner.js — 코스 짜기 산식 (Python pipeline/planner.py 와 같은 규칙; tests 가 두 결과를 대조한다)
   window.TFPlanner.buildCourse(days, pct, avoid, data) */
(function () {
  "use strict";
  var SLOTS = 3;

  function rad(x) { return (x * Math.PI) / 180; }
  function haversine(lat1, lon1, lat2, lon2) {
    var R = 6371;
    var p1 = rad(lat1), p2 = rad(lat2);
    var dp = rad(lat2 - lat1), dl = rad(lon2 - lon1);
    var a = Math.sin(dp / 2) * Math.sin(dp / 2) + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) * Math.sin(dl / 2);
    return 2 * R * Math.asin(Math.sqrt(Math.min(1, a)));
  }

  function normalizePct(pct, data) {
    var placeable = data.themes.filter(function (t) { return t.placeable; }).map(function (t) { return t.id; });
    var vals = {}, total = 0;
    placeable.forEach(function (id) {
      var v = Math.round(Number(pct[id] != null ? pct[id] : pct[String(id)]) || 0);
      if (v < 0) v = 0;
      vals[id] = v; total += v;
    });
    if (total <= 0) {
      total = 0;
      placeable.forEach(function (id) { vals[id] = Number(data.default_pct[String(id)] || 0); total += vals[id]; });
    }
    var norm = {};
    placeable.forEach(function (id) { norm[id] = vals[id] / total; });
    return norm;
  }

  function allocateSlots(slots, norm) {
    var ids = Object.keys(norm).map(Number).sort(function (a, b) { return a - b; });
    var raw = {}, base = {}, sum = 0;
    ids.forEach(function (id) { raw[id] = slots * norm[id]; base[id] = Math.floor(raw[id] + 1e-9); sum += base[id]; });
    var rem = slots - sum;
    var order = ids.slice().sort(function (a, b) {
      var ra = raw[a] - base[a], rb = raw[b] - base[b];
      if (Math.abs(rb - ra) > 1e-12) return rb - ra;
      return a - b;
    });
    for (var i = 0; i < rem; i++) { base[order[i % order.length]] += 1; }
    return base;
  }

  function checkSig(days, pct, avoid) {
    var parts = [];
    for (var t = 1; t <= 10; t++) parts.push(String(Math.round(Number(pct[t] != null ? pct[t] : pct[String(t)]) || 0)));
    return "d" + days + "-p" + parts.join(".") + "-a" + (avoid ? 1 : 0);
  }

  function pickPlace(tid, chosen, byTheme, used, avoid) {
    var list = byTheme[tid] || [];
    var best = null, bestScore = -1;
    for (var i = 0; i < list.length; i++) {
      var p = list[i];
      if (used[p.id]) continue;
      if (avoid && p.unanimous) continue;
      var w = Number(p.w[String(tid)] || 0);
      var factor = 1;
      if (chosen.length) {
        var dmin = null;
        for (var j = 0; j < chosen.length; j++) {
          var c = chosen[j];
          if (c.lat == null || p.lat == null) continue;
          var d = haversine(c.lat, c.lon, p.lat, p.lon);
          if (dmin === null || d < dmin) dmin = d;
        }
        if (dmin === null) factor = 0.5;
        else factor = dmin <= 35 ? 1 : (dmin <= 90 ? 0.35 : 0.12);
      }
      var score = (w + 0.001) * factor;
      if (score > bestScore) { bestScore = score; best = p; }
    }
    return best;
  }

  function buildCourse(days, pct, avoid, data) {
    days = Math.max(1, Math.min(14, Math.round(Number(days) || 3)));
    var norm = normalizePct(pct, data);
    var slots = days * SLOTS;
    var alloc = allocateSlots(slots, norm);
    var seq = [];
    Object.keys(alloc).map(Number).sort(function (a, b) { return a - b; }).forEach(function (tid) {
      for (var k = 0; k < alloc[tid]; k++) seq.push(tid);
    });

    var byTheme = {};
    data.themes.forEach(function (t) {
      var ps = data.places.filter(function (p) { return p.theme_ids.indexOf(t.id) !== -1; });
      ps.sort(function (a, b) {
        var wa = Number(a.w[String(t.id)] || 0), wb = Number(b.w[String(t.id)] || 0);
        if (wb !== wa) return wb - wa;
        if ((b.mention_answers || 0) !== (a.mention_answers || 0)) return (b.mention_answers || 0) - (a.mention_answers || 0);
        return a.name < b.name ? -1 : (a.name > b.name ? 1 : 0);
      });
      byTheme[t.id] = ps;
    });

    var used = {}, itinerary = [];
    for (var d = 0; d < days; d++) itinerary.push([]);
    var grid = [];
    for (var dd = 0; dd < days; dd++) {
      grid.push([]);
      for (var s = 0; s < SLOTS; s++) {
        var idx = s * days + dd;
        grid[dd].push(idx < seq.length ? seq[idx] : null);
      }
    }

    for (var d2 = 0; d2 < days; d2++) {
      var chosen = [];
      for (var s2 = 0; s2 < SLOTS; s2++) {
        var tid = grid[d2][s2];
        if (tid === null) continue;
        var place = pickPlace(tid, chosen, byTheme, used, avoid);
        if (!place) {
          var alts = Object.keys(alloc).map(Number).sort(function (a, b) {
            if (alloc[b] !== alloc[a]) return alloc[b] - alloc[a];
            return a - b;
          });
          for (var ai = 0; ai < alts.length; ai++) {
            place = pickPlace(alts[ai], chosen, byTheme, used, avoid);
            if (place) { tid = alts[ai]; break; }
          }
        }
        if (!place) continue;
        used[place.id] = true;
        chosen.push(place);
        itinerary[d2].push({ place_id: place.id, theme_id: tid });
      }
    }
    var sigSrc = itinerary.map(function (day, i) {
      return i + ":" + day.map(function (x) { return x.theme_id + "/" + x.place_id; }).join(",");
    }).join("|");
    var pctNormOut = {}, pctNormRound = {};
    Object.keys(norm).forEach(function (k) {
      pctNormOut[k] = Math.round(norm[k] * 1000) / 10;
      pctNormRound[k] = Math.round(norm[k] * 100);
    });
    // share string은 입력 pct 그대로 (Python: check_sig(days, pct, avoid))
    return {
      days: days,
      pctNorm: pctNormOut,
      alloc: alloc,
      itinerary: itinerary,
      share: checkSig(days, pct, avoid),
      sigSrc: sigSrc
    };
  }

  window.TFPlanner = { buildCourse: buildCourse, haversine: haversine, checkSig: checkSig };
})();
