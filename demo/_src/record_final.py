#!/usr/bin/env python3
"""최종 60초 시연 영상 (1920×1080) — 배포된 라이브 사이트를 Playwright로 실제 조작하며 녹화한다.

  python demo/_src/record_final.py
출력: demo/_src/raw_final/session.webm (1920×1080) → ffmpeg 로 내레이션과 합쳐 demo/ten-flavors-final-60s.mp4

장면:
  1) 홈 히어로(황금비율·English 기본) + AI 답변 348/0/0/2 배너
  2) Leaflet+OpenStreetMap 동선 지도 — 핀·선·DAY 1/DAY 2/All 필터 클릭
  3) 기본 코스 타임라인 — 실제 한국 사진 + 정직한 타이포 카드
  4) 슬라이더 실제 조작(드래그·클릭): 음식 0% · 농어촌 100% → 체험마을 코스 즉시 전환 + Free meal break
  5) /guide/ — T-money·WOWPASS·기후동행카드 + 외국인 택시(k.ride·Kakao T·Uber) 비교표 + 한국어 카드
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "demo" / "_src" / "raw_final"
BASE = "https://k198km-hue.github.io/genrank-korea-route"
W, H = 1920, 1080


def main() -> int:
    if RAW.exists():
        shutil.rmtree(RAW)
    RAW.mkdir(parents=True)
    t0 = time.time()

    def mark(label: str):
        print(f"[{time.time() - t0:6.2f}s] {label}", flush=True)

    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": W, "height": H}, record_video_dir=str(RAW),
                            record_video_size={"width": W, "height": H}, accept_downloads=True)
        pg = ctx.new_page()
        pg.goto(BASE + "/", wait_until="load")
        time.sleep(1.0)
        pg.mouse.move(700, 520)

        # 1) 히어로 (0~6.5s)
        mark("hero start")
        time.sleep(5.0)

        # 1b) AI 0건 발견 배너
        mark("finding banner")
        pg.evaluate("document.getElementById('finding-banner').scrollIntoView({behavior:'smooth'})")
        time.sleep(1.4)
        time.sleep(3.6)

        # 2) 동선 지도
        mark("route map")
        pg.evaluate("document.getElementById('route-map').scrollIntoView({behavior:'smooth'})")
        time.sleep(2.4)
        time.sleep(1.2)
        # DAY 1 필터
        pg.click('#map-days button[data-day="1"]')
        mark("map DAY 1")
        time.sleep(2.0)
        # DAY 2 필터
        pg.click('#map-days button[data-day="2"]')
        mark("map DAY 2")
        time.sleep(1.7)
        # 전체
        pg.click('#map-days button[data-day="0"]')
        mark("map All")
        time.sleep(1.7)

        # 3) 기본 코스 타임라인 — 실제 한국 사진 + 타이포 카드
        mark("timeline default")
        pg.evaluate("document.querySelector('#course-out .day').scrollIntoView({behavior:'smooth'})")
        time.sleep(1.4)
        time.sleep(2.5)
        pg.mouse.wheel(0, 300)
        time.sleep(1.2)
        pg.mouse.wheel(0, 300)
        time.sleep(1.2)

        # 4) 히어로로 돌아가 슬라이더 실제 조작: 음식 0% · 농어촌 100%
        mark("back to controls")
        pg.evaluate("window.scrollTo({top:0,behavior:'smooth'})")
        time.sleep(1.6)

        def rng(i):
            return pg.evaluate("(i)=>{const e=document.querySelector('#pct-'+i); const r=e.getBoundingClientRect(); return {x:r.x,y:r.y,w:r.width,h:r.height,v:Number(e.value)}}", i)

        # 1,3,5,10 테마를 왼쪽 끝 클릭으로 0%
        for i in (1, 3, 5, 10):
            r = rng(i)
            pg.mouse.click(r["x"] + 2, r["y"] + r["h"] / 2)
            time.sleep(0.38)
        # Food & Dining(4): 노브 드래그 25% → 0%
        r = rng(4)
        kx = r["x"] + r["w"] * (r["v"] / 100.0)
        ky = r["y"] + r["h"] / 2
        pg.mouse.move(kx, ky)
        pg.mouse.down()
        for s in range(1, 11):
            pg.mouse.move(r["x"] + 2 + (kx - (r["x"] + 2)) * (1 - s / 10), ky)
            time.sleep(0.03)
        pg.mouse.up()
        mark("food -> 0")
        time.sleep(0.4)
        # Rural Korea(6): 노브 드래그 10% → 100%
        r = rng(6)
        kx = r["x"] + r["w"] * (r["v"] / 100.0)
        ky = r["y"] + r["h"] / 2
        pg.mouse.move(kx, ky)
        pg.mouse.down()
        for s in range(1, 16):
            pg.mouse.move(kx + (r["x"] + r["w"] - 2 - kx) * (s / 15), ky)
            time.sleep(0.04)
        pg.mouse.up()
        mark("rural -> 100")
        time.sleep(0.7)
        time.sleep(1.4)

        # 4b) 바뀐 코스: 농어촌 체험마을 지도 + 타임라인 + Free meal break
        mark("rural course + free meal break")
        pg.evaluate("document.getElementById('route-map').scrollIntoView({behavior:'smooth'})")
        time.sleep(1.5)
        time.sleep(1.7)
        pg.mouse.wheel(0, 300)
        time.sleep(1.2)
        pg.mouse.wheel(0, 300)
        time.sleep(1.5)

        # 5) /guide/ 교통카드 + 외국인 택시 비교표
        mark("guide")
        pg.goto(BASE + "/guide/", wait_until="load")
        time.sleep(1.3)
        for sec, settle, hold in (("tmoney", 1.0, 1.1), ("wowpass", 0.8, 1.0), ("climate", 0.8, 1.0),
                                  ("taxi", 1.1, 5.3), ("card", 1.0, 1.4)):
            pg.evaluate("(s)=>document.getElementById(s).scrollIntoView({behavior:'smooth'})", sec)
            time.sleep(settle)
            mark("guide #" + sec)
            time.sleep(hold)
        time.sleep(1.5)
        mark("end")

        video = pg.video
        path = video.path() if video else None
        ctx.close()
        b.close()
        if path:
            dest = RAW / "session.webm"
            shutil.move(path, dest)
            print("recorded", dest, dest.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
