#!/usr/bin/env python3
"""히어로 회전용 클립 2~4 — AI 생성 스틸 이미지(hero_src_2/3/4.png)에 느린 Ken-Burns 줌(왕복)을 입혀
8.0초 무음 무한루프(1280×792 = 1.618:1)로 만든다. (영상 생성 도구가 레이트리밋일 때 코드로 만든 클립)

  python scripts/make_hero_stills.py            # 클립 2,3,4 프레임 생성
  → 프레임은 scratch/hero_stills/clip{n}/f_000.png … f_191.png (24 fps × 8.0 s)
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "scratch" / "hero_stills"
N = 192           # 8.0 s @ 24 fps
W, H = 1280, 792  # 1.618:1


def kenburns(src: Path, dst: Path, zoom=0.07, drift=(0.0, 0.0)):
    im = Image.open(src).convert("RGB")
    sw, sh = im.size
    # 1.618:1 중앙 크롭
    cw = int(min(sw, sh * W / H))
    ch = int(cw * H / W)
    x0, y0 = (sw - cw) // 2, (sh - ch) // 2
    base = im.crop((x0, y0, x0 + cw, y0 + ch))
    dst.mkdir(parents=True, exist_ok=True)
    for i in range(N):
        t = i / N
        f = 0.5 - 0.5 * math.cos(2 * math.pi * t)      # 0→1→0 (고리 이음 연속)
        z = 1.0 + zoom * f
        bw, bh = cw / z, ch / z
        dx = drift[0] * (f - 0.5) * cw / z
        dy = drift[1] * (f - 0.5) * ch / z
        cx = x0 + cw / 2 + dx
        cy = y0 + ch / 2 + dy
        left = min(max(cw / 2 + dx - bw / 2, 0.0), cw - bw)
        top = min(max(ch / 2 + dy - bh / 2, 0.0), ch - bh)
        box = (left, top, left + bw, top + bh)
        fr = base.resize((W, H), Image.LANCZOS, box=box)
        fr.save(dst / f"f_{i:03d}.png")


def main() -> int:
    specs = {
        2: dict(src=ROOT / "assets" / "hero_src_2.png", zoom=0.08, drift=(0.01, -0.01)),   # 서울 야경
        3: dict(src=ROOT / "assets" / "hero_src_3.png", zoom=0.08, drift=(0.0, 0.02)),     # 설악산 일출
        4: dict(src=ROOT / "assets" / "hero_src_4.png", zoom=0.08, drift=(-0.01, 0.0)),    # 야시장
    }
    for n, sp in specs.items():
        kenburns(sp["src"], OUT / f"clip{n}", zoom=sp["zoom"], drift=sp["drift"])
        print("frames", n)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
