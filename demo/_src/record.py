#!/usr/bin/env python3
"""60초 시연 영상 — 배포된 라이브 사이트를 Playwright로 실제 조작하며 녹화한다.

  python demo/_src/record.py
출력: demo/_src/raw/*.webm (1280×720)  → ffmpeg 로 내레이션과 합쳐 demo/ten-flavors-demo-60s.mp4
"""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
RAW = ROOT / "demo" / "_src" / "raw"
BASE = "https://k198km-hue.github.io/genrank-korea-route"


def main() -> int:
    if RAW.exists():
        shutil.rmtree(RAW)
    RAW.mkdir(parents=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 1280, "height": 720}, record_video_dir=str(RAW),
                            record_video_size={"width": 1280, "height": 720}, accept_downloads=True)
        pg = ctx.new_page()
        pg.goto(BASE + "/", wait_until="load")
        time.sleep(1.0)
        pg.mouse.move(640, 360)

        # 1) 첫 화면: 영상 히어로 + 기본 3일 코스 (0-8s)
        time.sleep(7.5)

        # 2) 기간 3 → 5일 (스테퍼 + 두 번)
        pg.click("#days-plus")
        time.sleep(0.6)
        pg.click("#days-plus")
        time.sleep(0.4)
        pg.mouse.wheel(0, 40)
        time.sleep(2.2)

        # 3) 취향 % 슬라이더: 맛집 25 → 70 (키보드로 9칸) — 슬라이더는 접혀 있지 않음(데스크톱 open)
        pg.eval_on_selector("#pct-4", "el => el.focus()")
        for _ in range(9):
            pg.keyboard.press("ArrowRight")
            time.sleep(0.18)
        time.sleep(1.6)

        # 4) AI 1등 피하기 켜기
        pg.click("#avoid-toggle")
        time.sleep(1.8)

        # 5) 날짜별 코스로 천천히 스크롤
        pg.evaluate("document.getElementById('course').scrollIntoView({behavior:'smooth'})")
        time.sleep(1.4)
        for _ in range(4):
            pg.mouse.wheel(0, 330)
            time.sleep(1.25)
        time.sleep(1.0)

        # 6) 좋아요 + 공유
        pg.evaluate("document.querySelector('.course-actions').scrollIntoView({behavior:'smooth', block:'center'})")
        time.sleep(0.8)
        pg.click("#like-btn")
        time.sleep(0.8)
        pg.click("#share-btn")
        time.sleep(1.4)

        # 7) 농어촌 전화·통역 카드 (홈 섹션) → 카드에서 듣기
        pg.evaluate("document.getElementById('call-card').scrollIntoView({behavior:'smooth'})")
        time.sleep(1.4)
        pg.click("#call-card .js-speak")
        time.sleep(2.6)
        pg.mouse.wheel(0, 260)
        time.sleep(1.6)

        # 8) 마을 통화 카드 페이지
        pg.goto(BASE + "/ko/call/v0040/", wait_until="load")
        time.sleep(1.2)
        pg.mouse.wheel(0, 330)
        time.sleep(1.6)
        pg.mouse.wheel(0, 520)
        time.sleep(1.6)
        pg.mouse.wheel(0, 420)
        time.sleep(1.8)

        # 9) 발견 페이지
        pg.goto(BASE + "/finding/", wait_until="load")
        time.sleep(1.0)
        pg.mouse.wheel(0, 260)
        time.sleep(2.2)
        pg.mouse.wheel(0, 360)
        time.sleep(2.0)

        # 10) 한국어 판(/ko/) → 영어 기본 화면으로
        pg.goto(BASE + "/ko/", wait_until="load")
        time.sleep(1.6)
        pg.mouse.wheel(0, 120)
        time.sleep(1.2)
        pg.goto(BASE + "/", wait_until="load")
        time.sleep(1.6)
        pg.evaluate("window.scrollTo({top: document.body.scrollHeight, behavior:'smooth'})")
        time.sleep(2.0)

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
