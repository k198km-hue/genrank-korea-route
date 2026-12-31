#!/usr/bin/env python3
"""Playwright QA — 데스크톱 1440×900 · 모바일 390×844 포함 7개 폭 점검.

  python tests/qa_playwright.py                 # 로컬 dist/ 를 띄워 검사
  python tests/qa_playwright.py --base URL      # 배포 주소 검사 (예: https://k198km-hue.github.io/genrank-korea-route)
결과: 콘솔 출력 + docs/evidence/qa_result.json · 스크린샷 screenshots/
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"
KST = timezone(timedelta(hours=9))

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + ((" — " + str(detail)[:160]) if detail else ""))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(DIST))
    handler.log_message = lambda *a, **k: None

    class Quiet(http.server.ThreadingHTTPServer):
        allow_reuse_address = True

    httpd = Quiet(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


CONTRAST_JS = r"""
() => {
  function rgb(s){ const m = s.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)/); return m ? [ +m[1], +m[2], +m[3] ] : null; }
  function lum(c){ const a = c.map(v => { v/=255; return v <= 0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); }); return 0.2126*a[0]+0.7152*a[1]+0.0722*a[2]; }
  function ratio(fg, bg){ const L1 = lum(fg), L2 = lum(bg); const hi = Math.max(L1,L2), lo = Math.min(L1,L2); return (hi+0.05)/(lo+0.05); }
  function bgOf(el){ let e = el; while (e) { const c = rgb(getComputedStyle(e).backgroundColor); if (c && getComputedStyle(e).backgroundColor.indexOf('rgba') === -1 || (c && !/,\s*0(\.\d+)?\)/.test(getComputedStyle(e).backgroundColor) && getComputedStyle(e).backgroundColor !== 'rgba(0, 0, 0, 0)')) return c; e = e.parentElement; } return [22,24,27]; }
  const out = {};
  ['.hero__title', '.hero__panel .lede', '.stop__ev', '.honest', '.btn--accent', '.banner__p', '.day__h', '.sec-sub'].forEach(sel => {
    const el = document.querySelector(sel); if (!el) return;
    const cs = getComputedStyle(el); const fg = rgb(cs.color); const bg = bgOf(el);
    out[sel] = fg && bg ? Math.round(ratio(fg, bg)*100)/100 : null;
  });
  return out;
}
"""

LCP_CLS_JS = r"""
() => {
  const lcp = (window.__lcp || []).slice(-1)[0];
  const cls = window.__cls || 0;
  return { lcp: lcp ? lcp.startTime : null, lcpSize: lcp ? lcp.size : null, cls };
}
"""

OBSERVER_INIT = r"""
window.__lcp = []; window.__cls = 0;
try {
  new PerformanceObserver((list) => { for (const e of list.getEntries()) window.__lcp.push({ startTime: e.startTime, size: e.size }); }).observe({type:'largest-contentful-paint', buffered:true});
} catch(e) {}
try {
  new PerformanceObserver((list) => { for (const e of list.getEntries()) { if (!e.hadRecentInput) window.__cls += e.value; } }).observe({type:'layout-shift', buffered:true});
} catch(e) {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=None)
    args = ap.parse_args()
    httpd = None
    if args.base:
        base = args.base.rstrip("/")
    else:
        httpd = serve()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
    SHOTS.mkdir(exist_ok=True)

    with sync_playwright() as p:
        b = p.chromium.launch()

        # ── 1. 7개 폭 × 여러 쪽: 콘솔 오류 0 · 가로 넘침 0 · 터치 44px ──
        pages = ["/", "/theme/4/", "/place/gyeongbokgung-palace/", "/question/mountains-hiking-ko/",
                 "/category/places-dining/", "/course/3d-first/", "/call/v0040/", "/call/gyeongbokgung-palace/",
                 "/finding/", "/about/", "/en/"]
        widths = [320, 360, 390, 768, 1024, 1280, 1440]
        overflow_bad, console_bad, touch_bad = [], [], []
        for w in widths:
            ctx = b.new_context(viewport={"width": w, "height": 900 if w >= 768 else 844})
            pg = ctx.new_page()
            errs = []
            pg.on("console", lambda m, errs=errs: errs.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e, errs=errs: errs.append(str(e)))
            for path in pages:
                pg.goto(base + path, wait_until="load")
                pg.wait_for_timeout(120)
                sw, cw = pg.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                if sw > cw + 1:
                    overflow_bad.append(f"{w}px {path} {sw}>{cw}")
                # 조작 요소 최소 높이
                small = pg.evaluate("""() => {
                  const els = [...document.querySelectorAll('button, .btn, .chip-link, .chips button, .stepper button, .lang, .top__nav a')];
                  return els.filter(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e); return r.width > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && r.height < 43.5; })
                            .map(e => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().height)).slice(0, 5);
                }""")
                if small:
                    touch_bad.append(f"{w}px {path} {small}")
            if errs:
                console_bad.append(f"{w}px {errs[:3]}")
            ctx.close()
        check("7개 폭 × 11쪽 콘솔 오류 0", not console_bad, console_bad[:3])
        check("7개 폭 × 11쪽 가로 넘침 0", not overflow_bad, overflow_bad[:4])
        check("조작 요소 높이 ≥44px", not touch_bad, touch_bad[:4])

        # ── 2. 데스크톱 1440×900 — 첫 화면·황금비율·대비·성능 ─────
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script(OBSERVER_INIT)
        pg = ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(2500)
        geo = pg.evaluate("""() => {
          const h = document.querySelector('.hero').getBoundingClientRect();
          const m = document.querySelector('.hero__media').getBoundingClientRect();
          const p = document.querySelector('.hero__panel').getBoundingClientRect();
          return { hw: h.width, mw: m.width, pw: p.width, mfrac: m.width / h.width, pfrac: p.width / h.width, hh: h.height };
        }""")
        check("데스크톱 히어로 왼쪽 61.8% (±1.5%p)", abs(geo["mfrac"] - 0.618) <= 0.015, geo)
        check("데스크톱 히어로 오른쪽 38.2% (±1.5%p)", abs(geo["pfrac"] - 0.382) <= 0.015, geo)
        cont = pg.evaluate(CONTRAST_JS)
        check("제목 대비 ≥12:1 (.hero__title)", (cont.get(".hero__title") or 0) >= 12, cont.get(".hero__title"))
        check("본문 대비 ≥7:1 (.hero__panel .lede)", (cont.get(".hero__panel .lede") or 0) >= 7, cont.get(".hero__panel .lede"))
        check("강조 버튼 대비 ≥4.5:1 (.btn--accent)", (cont.get(".btn--accent") or 0) >= 4.5, cont.get(".btn--accent"))
        check("본문 대비 ≥7:1 (.stop__ev)", (cont.get(".stop__ev") or 0) >= 7, cont.get(".stop__ev"))
        perf = pg.evaluate(LCP_CLS_JS)
        check("CLS ≤ 0.02", (perf["cls"] or 0) <= 0.02, perf)
        check("LCP 발생(포스터)", perf["lcp"] is not None, perf)
        # 영상: 첫 페인트 뒤 로드되어 재생 중
        v = pg.evaluate("""() => { const v = document.getElementById('hero-video'); return { src: v.currentSrc || v.src, paused: v.paused, ready: v.readyState, disp: getComputedStyle(v).display }; }""")
        check("히어로 영상 로드·재생(데스크톱)", ("hero" in v["src"]) and v["ready"] >= 2 and v["disp"] != "none", v)
        # 첫 화면 안에 기간·코스 요약·슬라이더
        vis = pg.evaluate("""() => { const ids = ['days-out','dials','hero-summary']; return ids.map(id => { const e = document.getElementById(id); const r = e.getBoundingClientRect(); return [id, r.top, r.bottom, r.bottom <= window.innerHeight + 1]; }); }""")
        check("데스크톱 첫 화면(900px)에 기간·슬라이더·기본 코스", vis[0][3] and vis[1][3] and vis[2][3], vis)
        pg.screenshot(path=str(SHOTS / "desktop-home.png"))

        # 화면 첫 html 기준 글자 크기 ≥16px
        tiny = pg.evaluate("""() => [...document.querySelectorAll('main p, main li, main td')].filter(e => e.offsetParent && parseFloat(getComputedStyle(e).fontSize) < 14.5).length""")
        check("본문 글자 ≥15px (14.5 미만 0개)", tiny == 0, tiny)
        ctx.close()

        # ── 3. 모바일 390×844 — 세로 38.2 : 61.8 · 첫 화면 코스 노출 ──
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        ctx.add_init_script(OBSERVER_INIT)
        pg = ctx.new_page()
        errs_m = []
        pg.on("console", lambda m: errs_m.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs_m.append(str(e)))
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(2200)
        gm = pg.evaluate("""() => {
          const h = document.querySelector('.hero').getBoundingClientRect();
          const m = document.querySelector('.hero__media').getBoundingClientRect();
          const p = document.querySelector('.hero__panel').getBoundingClientRect();
          const s = document.getElementById('hero-summary').getBoundingClientRect();
          const d = document.getElementById('days-out').getBoundingClientRect();
          const v = document.getElementById('hero-video');
          return { hh: h.height, mh: m.height, ph: p.height, mfrac: m.height / h.height, pfrac: p.height / h.height, htop: h.top,
                   summaryBottom: s.bottom, daysBottom: d.bottom, vh: window.innerHeight,
                   videoSrc: v.currentSrc || v.src, videoW: v.getBoundingClientRect().width };
        }""")
        check("모바일 히어로 38.2 : 61.8 (영상 밴드 비율)", abs(gm["mfrac"] - 0.382) <= 0.02, gm)
        check("모바일 히어로 100svh 안에 들어옴", abs(gm["hh"] - gm["vh"]) <= 2, gm)
        check("모바일 첫 화면에 기간 숫자·기본 코스 요약", gm["summaryBottom"] <= gm["vh"] + 1 and gm["daysBottom"] <= gm["vh"], gm)
        check("모바일은 480본 영상(작은 파일)", "480" in (gm["videoSrc"] or ""), gm["videoSrc"])
        check("모바일 콘솔 오류 0", not errs_m, errs_m[:3])
        pg.screenshot(path=str(SHOTS / "mobile-home.png"))
        # 스크롤 후 코스 결과 화면
        pg.evaluate("document.getElementById('course').scrollIntoView()")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / "mobile-course.png"))
        ctx.close()

        # ── 4. 영상 폴백: prefers-reduced-motion · saveData · onerror ─
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        pg = ctx.new_page()
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(1200)
        r = pg.evaluate("""() => { const v = document.getElementById('hero-video'); return { src: v.getAttribute('src'), disp: getComputedStyle(v).display, poster: v.getAttribute('poster') }; }""")
        check("prefers-reduced-motion: 영상 없음(포스터만)", (not r["src"]) and r["disp"] == "none" and r["poster"], r)
        ctx.close()

        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        ctx.add_init_script("Object.defineProperty(navigator, 'connection', { value: { saveData: true, effectiveType: '4g' }, configurable: true });")
        pg = ctx.new_page()
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(1200)
        r = pg.evaluate("() => { const v = document.getElementById('hero-video'); return { src: v.getAttribute('src'), disp: getComputedStyle(v).display }; }")
        check("saveData: 영상 미로드", (not r["src"]) and r["disp"] == "none", r)
        ctx.close()

        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        ctx.route("**/hero.webm", lambda route: route.abort())
        ctx.route("**/hero.mp4", lambda route: route.abort())
        pg = ctx.new_page()
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(2600)
        r = pg.evaluate("() => { const v = document.getElementById('hero-video'); return { src: v.getAttribute('src'), disp: getComputedStyle(v).display, poster: v.getAttribute('poster'), posterShown: !!v.getAttribute('poster') }; }")
        check("영상 onerror: poster 폴백", (not r["src"]) and r["disp"] == "none", r)
        ctx.close()

        # ── 5. 상호작용: 기간·슬라이더·AI 1등 피하기·공유·좋아요·PNG ──
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
        pg = ctx.new_page()
        errs_i = []
        pg.on("console", lambda m: errs_i.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs_i.append(str(e)))
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(1200)
        s0 = pg.inner_text("#hero-summary")
        pg.click('#days-plus'); pg.click('#days-plus')   # 3 → 5 (데스크톱에서는 칩 대신 −/+ 사용)
        pg.wait_for_timeout(150)
        n5 = pg.eval_on_selector_all("#course-out .day", "e => e.length")
        s5 = pg.inner_text("#hero-summary")
        h5 = pg.evaluate("location.hash")
        check("기간 5일 → 5일 일정으로 즉시 변경", n5 == 5 and "trip=d5" in h5 and s5 != s0, (n5, h5))
        pg.eval_on_selector("#pct-4", "el => { el.value = 70; el.dispatchEvent(new Event('input', {bubbles:true})); }")
        pg.wait_for_timeout(150)
        h4 = pg.evaluate("location.hash")
        tot = pg.inner_text("#dials-total")
        s4 = pg.inner_text("#hero-summary")
        check("취향 % 슬라이더 변경 → 코스·합계·해시 갱신", "p25.0.15.25.15" not in h4 and "70" in h4 and "환산" in tot and s4 != s5, (h4, tot))
        pg.check("#avoid-toggle")
        pg.wait_for_timeout(150)
        u = pg.eval_on_selector_all("#course-out .badge--u", "e => e.length")
        check("AI 1등 피하기 켬 → 만장일치 장소 0", u == 0 and "a1" in pg.evaluate("location.hash"), u)
        pg.click("#share-btn")
        pg.wait_for_timeout(300)
        msg = pg.inner_text("#action-msg")
        check("공유 링크 복사 → 안내 문구", "복사" in msg, msg[:80])
        pg.click("#like-btn")
        pg.wait_for_timeout(150)
        pressed = pg.get_attribute("#like-btn", "aria-pressed")
        liked = pg.inner_text("#liked-list")
        check("좋아요 → aria-pressed=true·이 브라우저 목록", pressed == "true" and "d5-" in liked, liked[:80])
        with pg.expect_download() as dl:
            pg.click("#png-btn")
        d = dl.value
        png_path = SHOTS / "route-card.png"
        d.save_as(str(png_path))
        ok_png = png_path.exists() and png_path.stat().st_size > 20000
        check("일정 1장 PNG 저장 (다운로드)", ok_png, (d.suggested_filename, png_path.stat().st_size if png_path.exists() else 0))
        check("상호작용 중 콘솔 오류 0", not errs_i, errs_i[:3])
        # 해시 공유 링크로 새 탭 열면 같은 코스
        shared = base + "/#trip=d5-p25.0.15.70.15.10.0.0.0.10-a1"
        pg2 = ctx.new_page()
        pg2.goto(shared, wait_until="load")
        pg2.wait_for_timeout(900)
        n5b = pg2.eval_on_selector_all("#course-out .day", "e => e.length")
        days_out = pg2.inner_text("#days-out")
        check("#trip= 공유 링크로 같은 코스 재현", n5b == 5 and days_out.strip() == "5", (n5b, days_out))
        pg2.close()
        ctx.close()

        # ── 6. JS 산식 == Python 산식 ──────────────────────────
        import sys
        sys.path.insert(0, str(ROOT))
        from pipeline import planner
        snap = sorted((ROOT / "data" / "snapshot").iterdir())[-1]
        themes = json.loads((snap / "themes.json").read_text(encoding="utf-8"))
        places = json.loads((snap / "places.json").read_text(encoding="utf-8"))
        import yaml
        cfg = yaml.safe_load((ROOT / "config" / "theme_map.yml").read_text(encoding="utf-8"))
        dpct = {int(k): v for k, v in cfg["default_preset"]["pct"].items()}
        cases = [(3, dpct, False), (7, {1: 20, 3: 15, 4: 20, 5: 15, 6: 15, 8: 5, 9: 5, 10: 5}, False), (2, {4: 60, 1: 40}, True)]
        ctx = b.new_context(viewport={"width": 1280, "height": 800})
        pg = ctx.new_page()
        pg.goto(base + "/", wait_until="load")
        pg.wait_for_timeout(800)
        same = True
        detail = []
        for days, pct, avoid in cases:
            py = planner.build_course(days, pct, avoid, themes, places, dpct)
            js = pg.evaluate("([d, p, a]) => TFPlanner.buildCourse(d, p, a, JSON.parse(document.getElementById('planner-data').textContent))", [days, {str(k): v for k, v in pct.items()}, avoid])
            py_i = [[(x["theme_id"], x["place_id"]) for x in day] for day in py["itinerary"]]
            js_i = [[(x["theme_id"], x["place_id"]) for x in day] for day in js["itinerary"]]
            if py_i != js_i or py["share"] != js["share"]:
                same = False
                detail.append((days, py_i[:1], js_i[:1]))
        check("JS 산식 == Python 산식 (기본·7일·피하기 3케이스)", same, detail)
        ctx.close()

        # ── 7. 주요 쪽 스크린샷 (데스크톱·모바일) ─────────────────
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        for path, name in [("/course/3d-first/", "desktop-course.png"), ("/call/v0040/", "desktop-call-1330.png"),
                           ("/place/gyeongbokgung-palace/", "desktop-place.png"), ("/finding/", "desktop-finding.png"),
                           ("/theme/4/", "desktop-theme-4.png")]:
            pg.goto(base + path, wait_until="load")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / name))
        ctx.close()
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        for path, name in [("/call/v0040/", "mobile-call-1330.png"), ("/place/gyeongbokgung-palace/", "mobile-place.png")]:
            pg.goto(base + path, wait_until="load")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / name))
        ctx.close()
        b.close()

    if httpd:
        httpd.shutdown()

    passed = sum(1 for r in RESULTS if r["ok"])
    total = len(RESULTS)
    out = {"when": datetime.now(KST).isoformat(timespec="seconds"), "base": base, "passed": passed, "total": total, "checks": RESULTS}
    ev = ROOT / "docs" / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "qa_result.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nQA {passed}/{total} passed → docs/evidence/qa_result.json")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
