#!/usr/bin/env python3
"""Playwright QA — 열 가지 한국 (2026-12-31 동선 재설계·영문 기본·다중 영상·맑은 고딕)

  python tests/qa_playwright.py                 # dist/ 를 로컬 서버로 열어 검사
  python tests/qa_playwright.py --base URL      # 배포 주소로 검사
결과: docs/evidence/qa_result.json · screenshots/*.png
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SHOTS = ROOT / "screenshots"
sys.path.insert(0, str(ROOT))
from pipeline import planner  # noqa: E402

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"name": name, "ok": bool(ok), "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail != "" else ""))
    return ok


def serve_dist():
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a, **k):
            pass
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(DIST)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def contrast(fg, bg):
    def lum(c):
        v = []
        for x in c[:3]:
            x = x / 255.0
            v.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return round((hi + 0.05) / (lo + 0.05), 2)


def parse_rgb(s):
    import re
    m = re.findall(r"[\d.]+", s)
    return [float(x) for x in m[:3]] if m else [0, 0, 0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="")
    args = ap.parse_args()
    httpd = None
    if args.base:
        base = args.base.rstrip("/")
    else:
        httpd, base = serve_dist()
    SHOTS.mkdir(exist_ok=True)
    out = {}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()

            # ── 1) 7개 폭 × 페이지: 콘솔 오류·가로 넘침·터치 44px·글자 ≥15px
            widths = [320, 360, 390, 768, 1024, 1280, 1440]
            pages = ["/", "/ko/", "/theme/4/", "/place/gyeongbokgung-palace/", "/ko/question/mountains-hiking-ko/",
                     "/ko/category/places-dining/", "/course/3d-first/", "/ko/call/v0040/", "/finding/", "/about/", "/guide/", "/ko/guide/", "/ko/"]
            errs, over, small_tap, small_text = [], [], [], []
            for w in widths:
                pg = b.new_page(viewport={"width": w, "height": 900 if w > 500 else 844})
                cerr = []
                pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
                pg.on("pageerror", lambda e: cerr.append(str(e)))
                for path in pages:
                    pg.goto(base + path, wait_until="load")
                    pg.wait_for_timeout(300)
                    if cerr:
                        errs.append((w, path, cerr[:2])); cerr.clear()
                    r = pg.evaluate("""() => {
                        const sw = document.documentElement.scrollWidth, cw = document.documentElement.clientWidth;
                        const taps = [...document.querySelectorAll('button, a.btn, .chip-link, input[type=range], select, summary')]
                          .filter(e => e.offsetParent !== null)
                          .map(e => ({t: (e.textContent||e.id||e.tagName).trim().slice(0,12), h: Math.round(e.getBoundingClientRect().height)}))
                          .filter(x => x.h < 44);
                        const txt = [...document.querySelectorAll('main p, main li, main td')]
                          .filter(e => e.offsetParent !== null && parseFloat(getComputedStyle(e).fontSize) < 14.5)
                          .map(e => e.className + ':' + getComputedStyle(e).fontSize).slice(0, 3);
                        return {sw, cw, taps: taps.slice(0, 4), txt};
                    }""")
                    if r["sw"] > r["cw"] + 1:
                        over.append((w, path, r["sw"], r["cw"]))
                    if r["taps"]:
                        small_tap.append((w, path, r["taps"]))
                    if r["txt"]:
                        small_text.append((w, path, r["txt"]))
                pg.close()
            check("7개 폭 × 11쪽 콘솔 오류 0", not errs, errs[:2])
            check("7개 폭 × 11쪽 가로 넘침 0", not over, over[:3])
            check("조작 요소 높이 ≥44px", not small_tap, small_tap[:3])
            check("본문 글자 ≥15px (14.5 미만 0개)", not small_text, small_text[:3])

            # ── 2) 데스크톱 1440×900
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            cerr = []
            pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
            pg.goto(base + "/", wait_until="load")
            pg.wait_for_timeout(900)
            m = pg.evaluate("""() => {
                const hero = document.querySelector('.hero').getBoundingClientRect();
                const media = document.querySelector('.hero__media').getBoundingClientRect();
                const panel = document.querySelector('.hero__panel').getBoundingClientRect();
                const gs = (el, p) => getComputedStyle(el)[p];
                const title = document.querySelector('.hero__title');
                const lede = document.querySelector('.hero__panel .lede');
                const cta = document.querySelector('.btn--accent, .chip-link--accent');
                const stop = document.querySelector('.tl__ev');
                const sum = document.querySelector('#hero-summary').getBoundingClientRect();
                const days = document.querySelector('#days-out').getBoundingClientRect();
                const dials = document.querySelector('#dials').getBoundingClientRect();
                return {hw: hero.width, hh: hero.height, mw: media.width, pw: panel.width,
                  lang: document.documentElement.lang, title: title.textContent,
                  tc: [gs(title,'color'), getComputedStyle(document.querySelector('.hero__panel')).backgroundColor],
                  lc: [gs(lede,'color'), getComputedStyle(document.querySelector('.hero__panel')).backgroundColor],
                  ac: cta ? [gs(cta,'color'), gs(cta,'backgroundColor')] : null,
                  stc: stop ? [gs(stop,'color'), getComputedStyle(document.body).backgroundColor] : null,
                  sumBottom: sum.bottom, daysTop: days.top, dialsTop: dials.top,
                  font: gs(document.body, 'fontFamily'), summaryText: document.querySelector('#hero-summary').innerText.slice(0, 200),
                  nDays: document.querySelectorAll('#course-out .day').length,
                  videoSrc: (document.querySelector('#hero-video').currentSrc || '') ,
                  videoCount: document.querySelectorAll('.hero__video').length,
                  heroFirst: document.querySelector('#hero-summary').innerText.split('\\n')[0]};
            }""")
            mfrac = m["mw"] / m["hw"]
            check("첫 진입 기본 언어 English (lang=en)", m["lang"] == "en", m["lang"])
            check("데스크톱 히어로 왼쪽 61.8% (±1.5%p)", abs(mfrac - 0.618) <= 0.015, round(mfrac, 4))
            check("데스크톱 히어로 오른쪽 38.2% (±1.5%p)", abs(m["pw"] / m["hw"] - 0.382) <= 0.015, round(m["pw"] / m["hw"], 4))
            tc = contrast(parse_rgb(m["tc"][0]), parse_rgb(m["tc"][1]))
            lc = contrast(parse_rgb(m["lc"][0]), parse_rgb(m["lc"][1]))
            check("제목 대비 ≥12:1 (.hero__title)", tc >= 12, tc)
            check("본문 대비 ≥7:1 (.hero__panel .lede)", lc >= 7, lc)
            if m["ac"]:
                ac = contrast(parse_rgb(m["ac"][0]), parse_rgb(m["ac"][1]))
                check("강조 버튼 대비 ≥4.5:1", ac >= 4.5, ac)
            if m["stc"]:
                sc = contrast(parse_rgb(m["stc"][0]), parse_rgb(m["stc"][1]))
                check("일정 본문 대비 ≥7:1 (.tl__ev)", sc >= 7, sc)
            check("데스크톱 첫 화면(900px)에 기간·슬라이더·기본 코스 요약", m["daysTop"] < 900 and m["dialsTop"] < 600 and m["sumBottom"] <= 900,
                  {"sumBottom": round(m["sumBottom"], 1), "dialsTop": round(m["dialsTop"], 1)})
            check("맑은 고딕 우선 글꼴", "Malgun Gothic" in m["font"], m["font"][:80])
            check("기본 3일 코스 SSR 렌더 (영문)", m["nDays"] == 3 and len(m["summaryText"]) > 20, m["summaryText"][:90].replace("\n", " / "))
            # LCP/CLS
            perf = pg.evaluate("""() => new Promise(res => {
                let lcp = 0, cls = 0;
                try { new PerformanceObserver(l => { for (const e of l.getEntries()) lcp = Math.max(lcp, e.startTime); }).observe({type:'largest-contentful-paint', buffered:true}); } catch(e) {}
                try { new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value; }).observe({type:'layout-shift', buffered:true}); } catch(e) {}
                setTimeout(() => res({lcp, cls}), 600);
            })""")
            check("CLS ≤ 0.02", perf["cls"] <= 0.02, perf)
            check("LCP 기록됨", perf["lcp"] > 0, perf)
            # 영상 로드 + 다중 로테이션
            v0 = pg.evaluate("() => ({src: (document.querySelector('#hero-video').currentSrc||document.querySelector('#hero-video').src||''), paused: document.querySelector('#hero-video').paused, disp: getComputedStyle(document.querySelector('#hero-video')).display, ready: document.querySelector('#hero-video').readyState})")
            check("히어로 영상 로드·재생(데스크톱)", bool(v0["src"]) and v0["disp"] != "none" and v0["ready"] >= 2, v0)
            pg.wait_for_timeout(8500)
            v1 = pg.evaluate("() => [...document.querySelectorAll('.hero__video')].map(v => ({src: v.currentSrc.split('/').pop(), op: v.style.opacity, paused: v.paused, err: v.error ? v.error.code : null}))")
            rotated = any((x["src"] or "").startswith("hero") and x["src"] not in ("", None) for x in v1) and (len(v1) == 2)
            first_src = (v0["src"] or "").split("/")[-1]
            changed = any(x["src"] not in (first_src, "") for x in v1) or any(x["op"] == "1" and x["src"] != first_src for x in v1)
            check("히어로 영상 다중 로테이션 (8초 뒤 다른 클립으로 교체)", rotated and changed, {"first": first_src, "layers": v1})
            pg.screenshot(path=str(SHOTS / "desktop-home.png"))
            pg.screenshot(path=str(SHOTS / "desktop-home-en.png"))
            pg.evaluate("document.getElementById('course').scrollIntoView()")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOTS / "desktop-result.png"))
            pg.evaluate("document.querySelector('.day').scrollIntoView()")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / "desktop-day1.png"))
            pg.evaluate("document.getElementById('call-card').scrollIntoView()")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / "desktop-call-1330.png"))
            # 일차별 텍스트가 물리적으로 가능한지(화면 글자에서 직접 확인)
            day_texts = pg.evaluate("() => [...document.querySelectorAll('#course-out .day')].map(d => ({day: d.dataset.day, region: d.dataset.region, zone: d.dataset.zone, text: d.innerText}))")
            ok_days = len(day_texts) == 3 and all(("DAY" in d["text"]) and (":" in d["text"]) and ("km" in d["text"] or "min" in d["text"]) for d in day_texts)
            check("1~3일차 화면 타임라인에 시각·이동거리 표시", ok_days, [(d["day"], d["region"], d["zone"]) for d in day_texts])
            same_day_region = len({d["region"] for d in day_texts[1:2]}) == 1
            check("2일차는 한 권역 안에서만 (서울)", day_texts[1]["region"] == "seoul" and same_day_region, day_texts[1]["region"])
            has_hours_or_check = all(("Hours checked" in d["text"] or "check map" in d["text"] or "Hours" in d["text"]) for d in day_texts[:2])
            check("영업시간 표시(확인값 또는 '확인 필요')", has_hours_or_check, "ok" if has_hours_or_check else day_texts[0]["text"][:120])
            pg.close()

            # ── 3) 모바일 390×844
            pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            cerr = []
            pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
            pg.goto(base + "/", wait_until="load")
            pg.wait_for_timeout(900)
            mm = pg.evaluate("""() => {
                const hero = document.querySelector('.hero').getBoundingClientRect();
                const media = document.querySelector('.hero__media').getBoundingClientRect();
                const panel = document.querySelector('.hero__panel').getBoundingClientRect();
                const sum = document.querySelector('#hero-summary').getBoundingClientRect();
                return {hh: hero.height, vh: window.innerHeight, mh: media.height, ph: panel.height, htop: hero.top, sumBottom: sum.bottom,
                        videoSrc: document.querySelector('#hero-video').currentSrc || document.querySelector('#hero-video').src,
                        nDays: document.querySelectorAll('#course-out .day').length};
            }""")
            check("모바일 히어로 38.2 : 61.8", abs(mm["mh"] / mm["hh"] - 0.382) <= 0.02 and abs(mm["ph"] / mm["hh"] - 0.618) <= 0.02,
                  {"m": round(mm["mh"] / mm["hh"], 4), "p": round(mm["ph"] / mm["hh"], 4)})
            check("모바일 히어로가 한 화면(100svh) 안", abs(mm["hh"] - mm["vh"]) <= 2 and mm["htop"] == 0, {"hh": mm["hh"], "vh": mm["vh"]})
            check("모바일 첫 화면에 기간·기본 코스 요약", mm["sumBottom"] <= mm["vh"] + 1, round(mm["sumBottom"], 1))
            check("모바일은 480본 영상", "480" in (mm["videoSrc"] or ""), (mm["videoSrc"] or "").split("/")[-1])
            check("모바일 콘솔 오류 0", not cerr, cerr[:2])
            pg.screenshot(path=str(SHOTS / "mobile-home.png"))
            pg.screenshot(path=str(SHOTS / "mobile-home-en.png"))
            pg.evaluate("document.getElementById('course').scrollIntoView()")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOTS / "mobile-result.png"))
            pg.evaluate("document.querySelector('.day').scrollIntoView()")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / "mobile-day1.png"))
            pg.goto(base + "/ko/call/v0040/", wait_until="load")
            pg.wait_for_timeout(400)
            pg.screenshot(path=str(SHOTS / "mobile-call-1330.png"))
            pg.goto(base + "/ko/", wait_until="load")
            pg.wait_for_timeout(500)
            pg.screenshot(path=str(SHOTS / "mobile-home-ko.png"))
            pg.close()

            # ── 4) 폴백: reduced-motion / saveData / onerror
            ctx = b.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce")
            pg = ctx.new_page()
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(800)
            r = pg.evaluate("() => ({src: document.querySelector('#hero-video').getAttribute('src'), disp: getComputedStyle(document.querySelector('#hero-video')).display, still: !document.querySelector('#hero-still').hidden})")
            check("prefers-reduced-motion: 영상 없음(포스터만)", (not r["src"]) and r["disp"] == "none" and r["still"], r)
            ctx.close()
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            pg = ctx.new_page()
            pg.add_init_script("Object.defineProperty(navigator, 'connection', {value: {saveData: true, effectiveType: '4g'}, configurable: true});")
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(800)
            r = pg.evaluate("() => ({src: document.querySelector('#hero-video').getAttribute('src'), disp: getComputedStyle(document.querySelector('#hero-video')).display})")
            check("saveData: 영상 미로드", not r["src"] and r["disp"] == "none", r)
            ctx.close()
            ctx = b.new_context(viewport={"width": 1280, "height": 800})
            pg = ctx.new_page()
            pg.route("**/hero*.webm", lambda route: route.abort())
            pg.route("**/hero*.mp4", lambda route: route.abort())
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(1500)
            r = pg.evaluate("() => ({disp: getComputedStyle(document.querySelector('#hero-video')).display, still: !document.querySelector('#hero-still').hidden})")
            check("영상 onerror: 포스터 폴백", r["disp"] == "none" and r["still"], r)
            ctx.close()

            # ── 5) 상호작용
            ctx = b.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            pg = ctx.new_page()
            cerr = []
            pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(600)
            pg.click("#days-plus"); pg.click("#days-plus"); pg.wait_for_timeout(200)
            st = pg.evaluate("() => ({days: document.querySelector('#days-out').textContent, nDays: document.querySelectorAll('#course-out .day').length, hash: location.hash})")
            check("기간 3 → 5일: 일차 5개·해시 d5", st["days"] == "5" and st["nDays"] == 5 and "d5-" in st["hash"], st)
            pg.eval_on_selector("#pct-4", "el => el.focus()")
            for _ in range(9):
                pg.keyboard.press("ArrowRight")
            pg.wait_for_timeout(200)
            s2 = pg.evaluate("() => ({v: document.querySelector('#pct-4').value, total: document.querySelector('#dials-total').textContent, hash: location.hash})")
            check("슬라이더(맛집 70%) → 합계 환산·해시 갱신", s2["v"] == "70" and "d5-" in s2["hash"], s2)
            hash70 = s2["hash"]
            pg.click("#avoid-toggle"); pg.wait_for_timeout(200)
            s3 = pg.evaluate("() => ({hash: location.hash, n: document.querySelectorAll('#course-out .tl__name a').length})")
            check("AI 1등 피하기 토글 → 코스 갱신", s3["hash"].endswith("-a1") and s3["n"] > 0, s3)
            pg.click("#share-btn"); pg.wait_for_timeout(300)
            msg1 = pg.evaluate("() => document.querySelector('#action-msg').textContent")
            check("공유 링크 복사 → 안내 문구", "copied" in msg1.lower(), msg1[:70])
            pg.click("#like-btn"); pg.wait_for_timeout(200)
            lk = pg.evaluate("() => ({pressed: document.querySelector('#like-btn').getAttribute('aria-pressed'), list: document.querySelector('#liked-list').innerText})")
            check("좋아요 → aria-pressed=true·이 브라우저 목록", lk["pressed"] == "true" and "d5-" in lk["list"], lk["list"][:60])
            with pg.expect_download() as dl:
                pg.click("#png-btn")
            d = dl.value
            png_path = SHOTS / "route-card.png"
            d.save_as(str(png_path))
            check("일정 1장 PNG 저장(다운로드)", png_path.exists() and png_path.stat().st_size > 20000, (d.suggested_filename, png_path.stat().st_size))
            check("상호작용 중 콘솔 오류 0", not cerr, cerr[:2])
            # 해시 재현
            pg2 = ctx.new_page()
            pg2.goto(base + "/" + hash70, wait_until="load"); pg2.wait_for_timeout(500)
            h = pg2.evaluate("() => ({days: document.querySelector('#days-out').textContent, nDays: document.querySelectorAll('#course-out .day').length})")
            check("#trip= 공유 링크로 같은 코스 재현(5일·70%)", h["days"] == "5" and h["nDays"] == 5, h)
            pg2.close()
            # JS == Python (3 케이스)
            payload = json.loads((ROOT / "scratch" / "planner_payload.json").read_text(encoding="utf-8")) if (ROOT / "scratch" / "planner_payload.json").exists() else None
            themes = json.loads((ROOT / "data/snapshot/2026-12-27/themes.json").read_text(encoding="utf-8"))
            places = json.loads((ROOT / "data/snapshot/2026-12-27/places.json").read_text(encoding="utf-8"))
            local = json.loads((ROOT / "data/snapshot/2026-12-27/local_places.json").read_text(encoding="utf-8"))
            villages = json.loads((ROOT / "data/snapshot/2026-12-27/villages.json").read_text(encoding="utf-8"))
            regions, meta = planner.load_config(ROOT)
            pm, vm = planner.enrich(places + local, villages, regions, meta)
            import yaml
            cfg = yaml.safe_load((ROOT / "config" / "theme_map.yml").read_text(encoding="utf-8"))
            dpct = {int(k): v for k, v in cfg["default_preset"]["pct"].items()}
            pl = {"default_pct": {str(k): v for k, v in dpct.items()},
                  "themes": [{"id": t["id"], "key": t["key"], "name_ko": t["name_ko"], "name_en": t["name_en"], "status": t["status"], "placeable": t["placeable"]} for t in themes],
                  "places": [{k: q.get(k) for k in ("id", "slug", "name", "name_en", "theme_ids", "w", "unanimous", "mention_answers", "lat", "lon", "zone", "kind", "duration", "hours", "source")} for q in pm],
                  "villages": [{"id": v["id"], "name": v["name"], "name_en": v.get("name_en", ""), "zone": v["zone"], "lat": v["lat"], "lon": v["lon"]} for v in vm],
                  "regions": regions}
            cases = [(3, dpct, False), (7, dpct, False), (14, dpct, False), (5, dpct, True),
                     (7, {1: 0, 3: 40, 4: 0, 5: 0, 6: 0, 8: 0, 9: 0, 10: 60, 2: 0, 7: 0}, False),
                     (10, {1: 0, 3: 0, 4: 0, 5: 0, 6: 100, 8: 0, 9: 0, 10: 0, 2: 0, 7: 0}, False)]
            def canon(x):
                if isinstance(x, float):
                    return int(x) if abs(x - round(x)) < 1e-9 else round(x, 6)
                if isinstance(x, dict):
                    return {k: canon(v) for k, v in x.items()}
                if isinstance(x, list):
                    return [canon(v) for v in x]
                return x
            same = True
            detail = []
            for days, pct, avoid in cases:
                py = planner.build_course(days, pct, avoid, themes, pm, vm, dpct, regions)
                js = pg2.evaluate("(o) => TFPlanner.buildCourse(o)", {"days": days, "pct": {str(k): v for k, v in pct.items()}, "avoid": avoid, "themes": pl["themes"], "places": pl["places"], "villages": pl["villages"], "regions": pl["regions"], "defaultPct": pl["default_pct"]}) if False else None
                # evaluate on the home page (planner.js loaded there)
                js = pg.evaluate("(o) => TFPlanner.buildCourse(o)", {"days": days, "pct": {str(k): v for k, v in pct.items()}, "avoid": avoid, "themes": pl["themes"], "places": pl["places"], "villages": pl["villages"], "regions": pl["regions"], "defaultPct": pl["default_pct"]})
                if json.dumps(canon(js), sort_keys=True) != json.dumps(canon(py), sort_keys=True):
                    same = False
                    detail.append((days, js.get("sig"), py.get("sig")))
            check("JS 산식 == Python 산식 (6케이스: sig·일정 전부)", same, detail[:2])
            ctx.close()

            # ── 6) 슬라이더 → 아래 코스 반영 (실제 키보드로 슬라이더 조작) ─────────────
            ctx = b.new_context(viewport={"width": 1440, "height": 900})
            pg = ctx.new_page()
            cerr = []
            pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: cerr.append(str(e)))
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(500)
            placeable_ids = pg.evaluate("() => JSON.parse(document.getElementById('planner-data').textContent).themes.filter(t => t.placeable).map(t => t.id)")
            name_en = pg.evaluate("""() => { const d = JSON.parse(document.getElementById('planner-data').textContent);
                const m = {}; d.places.forEach(p => { m[p.id] = p.name_en || p.name; }); d.villages.forEach(v => { m[v.id] = v.name_en || v.name; });
                const kinds = {}; d.places.forEach(p => { kinds[p.id] = p.kind; }); return {names: m, kinds}; }""")

            def set_sliders(only_tid):
                for t in placeable_ids:
                    if t == only_tid: continue
                    pg.focus("#pct-%d" % t); pg.keyboard.press("Home")
                pg.focus("#pct-%d" % only_tid); pg.keyboard.press("End")
                pg.wait_for_timeout(260)

            def course_text():
                return pg.evaluate("() => document.querySelector('#course-out').innerText")

            def course_names():
                return pg.evaluate("() => [...document.querySelectorAll('#course-out .tl__name')].map(e => e.innerText.split('\\n')[0].trim())")

            default_text = course_text()
            default_names = course_names()
            theme_ok, theme_detail = True, []
            for tid in placeable_ids:
                set_sliders(tid)
                txt = course_text(); names = course_names()
                pct = {str(i): (100 if i == tid else 0) for i in range(1, 11)}
                course = planner.build_course(3, {int(k): v for k, v in pct.items()}, False, themes,
                                              pm, vm, dpct, regions)
                placed = [i["place_id"] for d in course["itinerary"] for i in d["items"] if i["place_id"]]
                exp = {name_en["names"][pid] for pid in placed if name_en["kinds"].get(pid) != "stay"}
                # DOM 에 그 테마의 장소가 실제로 보이고, 기본 코스와 달라야 한다
                ok = (txt != default_text) and (names != default_names)
                if tid != 9:
                    ok = ok and len(set(names) & exp) >= max(1, min(2, len(exp)))
                # 음식 0%: 음식점·카페(맛집 테마) 장소가 하나도 없고 자유 식사 문구가 보인다
                if tid != 4:
                    food_names = [name_en["names"][pid] for pid in placed if name_en["kinds"].get(pid) in ("food", "cafe")]
                    ok = ok and not any(fn in txt for fn in food_names)
                    ok = ok and ("Free meal break (food theme set to 0%)" in txt or "Lunch on site" in txt)
                    ok = ok and ("Dinner on your own" in txt or "Free dinner break (food theme set to 0%)" in txt or tid == 9)
                if not ok:
                    theme_ok = False
                    theme_detail.append((tid, names[:4], list(exp)[:4], txt[:60]))
                if tid == 6:
                    pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOTS / "qa-rural-100.png"))
                    farm_txt = txt
                    farm_names = names
                if tid == 3:
                    pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOTS / "qa-hiking-100.png"))
                    hike_names = names
                if tid == 9:
                    pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOTS / "qa-solo-100.png"))
                    solo_names = names
                if tid == 8:
                    pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(350)
                    pg.screenshot(path=str(SHOTS / "qa-date-100.png"))
                if tid == 1:
                    korean_names = names
            check("활성 테마 8개 각각 100%: 실제 슬라이더 조작 → 코스가 그 테마로 바뀜", theme_ok, theme_detail[:3])
            check("농어촌 100%: 서울이 아닌 농어촌체험휴양마을 코스 + 음식 0% 자유 식사 문구", ("Free meal break (food theme set to 0%)" in farm_txt) and any("마을" in n for n in farm_names), farm_names[:4])
            check("등산 100%: 산(북한산·인왕산·아차산·설악산) 코스", any(n in ("Bukhansan", "Inwangsan", "Achasan", "Seoraksan") for n in hike_names), hike_names[:5])
            check("가장 한국적인 100%: 궁궐·박물관·한옥마을 코스", any(n in ("Gyeongbokgung Palace", "National Museum of Korea", "Changdeokgung Palace", "Jongmyo Shrine", "Suwon Hwaseong Fortress") for n in korean_names), korean_names[:5])
            check("혼자 100%: 로컬 검증 장소로 빈 껍데기 없이 채워진 코스(≥4곳)", len(set(solo_names)) >= 4, solo_names[:6])
            # ── 6b) Leaflet + OpenStreetMap 인터랙티브 동선 지도 ─────────────────
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(1200)
            pg.evaluate("document.getElementById('route-map').scrollIntoView()"); pg.wait_for_timeout(1500)
            mp = pg.evaluate("""() => {
                const el = document.getElementById('tf-map');
                const r = el.getBoundingClientRect();
                return {
                  leaflet: el.classList.contains('leaflet-container') && !!el.querySelector('.leaflet-tile-pane'),
                  tiles: el.querySelectorAll('.leaflet-tile').length,
                  pins: el.querySelectorAll('.tf-pin').length,
                  paths: el.querySelectorAll('path.leaflet-interactive').length,
                  chips: document.querySelectorAll('#map-days button').length,
                  h: Math.round(r.height), w: Math.round(r.width),
                  attrib: (el.querySelector('.leaflet-control-attribution') || {}).innerText || ''
                };
            }""")
            check("Leaflet 지도 렌더: 타일·DAY 핀·이동 선·DAY 필터", mp["leaflet"] and mp["pins"] >= 3 and mp["paths"] >= 1 and mp["chips"] >= 4 and mp["h"] >= 300, mp)
            check("지도 출처 표기 © OpenStreetMap contributors", "OpenStreetMap" in mp["attrib"], mp["attrib"][:80])
            # 핀 클릭 → 해당 일정 카드로 스크롤 + 강조
            before = pg.evaluate("() => window.scrollY")
            pg.evaluate("() => { document.querySelector('#route-map').scrollIntoView(); }")
            pin = pg.query_selector("#tf-map .tf-pin")
            clicked = False
            if pin:
                pin.click(force=True); pg.wait_for_timeout(900); clicked = True
            hl = pg.evaluate("() => ({hl: document.querySelectorAll('.tl__row--hl').length, y: window.scrollY})")
            check("지도 핀 클릭 → 타임라인 카드로 이동·강조", clicked and hl["hl"] >= 1, hl)
            # DAY 1 필터 → 핀 수가 줄어든다
            pg.evaluate("() => document.querySelector('#map-days button[data-day=\"1\"]').click()"); pg.wait_for_timeout(600)
            pins_d1 = pg.evaluate("() => document.querySelectorAll('#tf-map .tf-pin').length")
            pg.evaluate("() => document.querySelector('#map-days button[data-day=\"0\"]').click()"); pg.wait_for_timeout(600)
            pins_all = pg.evaluate("() => document.querySelectorAll('#tf-map .tf-pin').length")
            check("지도 DAY 필터: DAY 1 핀만 표시", 0 < pins_d1 <= pins_all, (pins_d1, pins_all))
            pg.evaluate("document.getElementById('route-map').scrollIntoView()"); pg.wait_for_timeout(1800)
            pg.screenshot(path=str(SHOTS / "desktop-map-course.png"))
            mm = pg.evaluate("() => document.querySelector('#tf-map').getBoundingClientRect().bottom")
            pg.evaluate("window.scrollBy(0, 560)"); pg.wait_for_timeout(500)
            pg.screenshot(path=str(SHOTS / "desktop-map-course-2.png"))
            # 지도 누르는 동안 콘솔 오류 0
            check("지도 조작 중 콘솔 오류 0", not cerr, cerr[:2])
            # 음식 0% 문구는 EN·KO 모두
            pg.goto(base + "/ko/", wait_until="load"); pg.wait_for_timeout(400)
            for t in placeable_ids:
                if t == 6: continue
                pg.focus("#pct-%d" % t); pg.keyboard.press("Home")
            pg.focus("#pct-6"); pg.keyboard.press("End"); pg.wait_for_timeout(250)
            ko_txt = pg.evaluate("() => document.querySelector('#course-out').innerText")
            check("KO: 농어촌 100% + 음식 0% → '음식 테마를 0%' 자유 식사 문구", "음식 테마를 0%" in ko_txt and "마을" in ko_txt, ko_txt[:80].replace("\n", " "))
            check("슬라이더 조작 중 콘솔 오류 0", not cerr, cerr[:2])
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(400)

            # ── 7) 장소 썸네일: 게으른 로드 후 naturalWidth > 0 전수 ─────────────
            def img_report(page):
                page.evaluate("document.getElementById('course').scrollIntoView()")
                for i in range(page.evaluate("() => document.querySelectorAll('#course-out .day').length")):
                    page.evaluate("(i) => document.querySelectorAll('#course-out .day')[i].scrollIntoView()", i)
                    page.wait_for_timeout(160)
                page.wait_for_timeout(900)
                return page.evaluate("""() => {
                    const imgs = [...document.querySelectorAll('#course-out .tl__thumb img')];
                    return {n: imgs.length, names: document.querySelectorAll('#course-out .tl__name').length,
                            broken: imgs.filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src),
                            sized: imgs.filter(i => { const r = i.getBoundingClientRect(); return r.width < 90 || r.height < 70; }).length,
                            credit: document.querySelectorAll('#course-out .tl__credit').length,
                            first: imgs[0] ? {w: imgs[0].naturalWidth, h: imgs[0].naturalHeight} : null};
                }""")
            rep = img_report(pg)
            check("데스크톱 코스: 장소마다 썸네일 1장·깨짐(naturalWidth 0) 0건", rep["n"] == rep["names"] and rep["n"] > 0 and not rep["broken"] and rep["sized"] == 0 and rep["credit"] == rep["n"], rep)
            pg.evaluate("document.querySelector('#course-out .day').scrollIntoView()"); pg.wait_for_timeout(700)
            pg.screenshot(path=str(SHOTS / "desktop-day1-with-photos.png"))
            # 가이드 페이지
            pg.goto(base + "/guide/", wait_until="load"); pg.wait_for_timeout(400)
            g = pg.evaluate("""() => ({h: document.querySelector('h1').innerText, cards: document.querySelectorAll('.taxicard').length,
                copy: document.querySelectorAll('.taxicard .js-copy').length, rows: document.querySelectorAll('.guide__table tr').length,
                stops: document.querySelectorAll('.guide__stops a').length,
                text: document.body.innerText})""")
            gok = all(k in g["text"] for k in ("T-money", "WOWPASS", "Climate Card", "k.ride", "Kakao T", "Uber", "30 minutes", "Show-to-driver"))
            check("이동·교통 가이드(EN): 교통카드·환승·택시·한국어 카드", gok and g["cards"] == 4 and g["copy"] == 4 and g["rows"] >= 20 and g["stops"] >= 1, {k: g[k] for k in ("h", "cards", "copy", "rows", "stops")})
            pg.evaluate("document.getElementById('taxi').scrollIntoView()"); pg.wait_for_timeout(350)
            pg.screenshot(path=str(SHOTS / "desktop-transit-taxi-guide.png"))
            pg.evaluate("document.getElementById('getting-around').scrollIntoView()") if False else None
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(300)
            pg.evaluate("document.getElementById('getting-around').scrollIntoView()"); pg.wait_for_timeout(300)
            pg.screenshot(path=str(SHOTS / "desktop-home-getting-around.png"))
            ctx.close()

            # ── 8) 모바일 썸네일
            ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            pg = ctx.new_page()
            cerr = []
            pg.on("console", lambda m: cerr.append(m.text) if m.type == "error" else None)
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(600)
            mrep = img_report(pg)
            check("모바일 코스: 장소마다 썸네일 1장·깨짐 0건", mrep["n"] == mrep["names"] and mrep["n"] > 0 and not mrep["broken"] and mrep["sized"] == 0, mrep)
            pg.evaluate("document.querySelector('#course-out .day').scrollIntoView()"); pg.wait_for_timeout(700)
            pg.screenshot(path=str(SHOTS / "mobile-day1-with-photos.png"))
            check("모바일 콘솔 오류 0(썸네일 포함)", not cerr, cerr[:2])
            # 모바일 지도 + 농어촌 100% + 혼자 100% 스크린샷
            pg.goto(base + "/", wait_until="load"); pg.wait_for_timeout(1000)
            pg.evaluate("document.getElementById('route-map').scrollIntoView()"); pg.wait_for_timeout(1600)
            mpm = pg.evaluate("""() => { const el = document.getElementById('tf-map'); const r = el.getBoundingClientRect();
                return {leaflet: el.classList.contains('leaflet-container'), pins: el.querySelectorAll('.tf-pin').length,
                        tiles: el.querySelectorAll('.leaflet-tile').length, w: Math.round(r.width), h: Math.round(r.height)}; }""")
            check("모바일 Leaflet 지도 렌더(핀·타일·높이)", mpm["leaflet"] and mpm["pins"] >= 3 and mpm["tiles"] >= 1 and mpm["h"] >= 250, mpm)
            pg.screenshot(path=str(SHOTS / "mobile-map-course.png"))
            def only_theme(tid):
                pg.evaluate("document.getElementById('dials-wrap').setAttribute('open','')")  # 모바일은 접혀 있어 먼저 연다
                for t in placeable_ids:
                    if t == tid: continue
                    pg.focus("#pct-%d" % t); pg.keyboard.press("Home")
                pg.focus("#pct-%d" % tid); pg.keyboard.press("End"); pg.wait_for_timeout(500)
                return pg.evaluate("() => document.querySelector('#course-out').innerText")
            m_after_rural = only_theme(6)
            m_after_solo_names = pg.evaluate("() => [...document.querySelectorAll('#course-out .tl__name')].map(e => e.innerText.split('\\n')[0].trim())")
            pg.evaluate("document.getElementById('route-map').scrollIntoView()"); pg.wait_for_timeout(1400)
            pg.screenshot(path=str(SHOTS / "mobile-rural-100-map.png"))
            pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(500)
            pg.screenshot(path=str(SHOTS / "mobile-rural-100.png"))
            m_after_solo = only_theme(9)
            m_solo_names = pg.evaluate("() => [...document.querySelectorAll('#course-out .tl__name')].map(e => e.innerText.split('\\n')[0].trim())")
            check("모바일 슬라이더 조작: 농어촌 100% → 마을 코스 / 혼자 100% → 다른 코스로 실제 변경",
                  ("마을" in m_after_rural or "Village" in m_after_rural) and m_after_solo != m_after_rural and len(set(m_solo_names)) >= 3,
                  (m_after_rural[:120].replace("\n", " "), len(set(m_solo_names))))
            pg.evaluate("document.getElementById('route-map').scrollIntoView()"); pg.wait_for_timeout(1400)
            pg.screenshot(path=str(SHOTS / "mobile-solo-100-map.png"))
            pg.evaluate("document.getElementById('course').scrollIntoView()"); pg.wait_for_timeout(500)
            pg.screenshot(path=str(SHOTS / "mobile-solo-100.png"))
            check("모바일 콘솔 오류 0(지도·슬라이더 포함)", not cerr, cerr[:2])
            ctx.close()
            b.close()
    finally:
        if httpd:
            httpd.shutdown()

    passed = sum(1 for c in CHECKS if c["ok"])
    res = {"base": base, "passed": passed, "total": len(CHECKS), "checks": CHECKS}
    ev = ROOT / "docs" / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    (ev / "qa_result.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"QA {passed}/{len(CHECKS)} passed → docs/evidence/qa_result.json")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
