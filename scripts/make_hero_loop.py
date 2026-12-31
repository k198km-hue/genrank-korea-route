#!/usr/bin/env python3
"""Build the 8.0 s seamless hero loop from the AI-generated source frames.

- Source: 192 frames (24 fps, 1280x792) cropped to the golden ratio 1.618:1.
- Slow the motion to 219 frames (x1.1406) so the loop-crossfade fits inside 8.0 s.
- Loop crossfade d=27 frames: the last 27 frames of the slowed clip fade into the first 27,
  so the last output frame flows straight into the first one (no visible jump at the loop).
Output: scratch/hero_loop/f_000.png … f_191.png  (192 frames = 8.000 s @ 24 fps)
Memory-safe: PIL blending only, two frames kept in memory at a time.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "scratch" / "hero_src_frames"
DST = ROOT / "scratch" / "hero_loop"
N_SRC = 192
N_SLOW = 219
D = 27  # crossfade frames → output length 219-27 = 192 = 8.0 s


class Slowed:
    """Random-ish access to the slowed clip, with a 2-frame cache."""

    def __init__(self):
        self.cache: dict[int, Image.Image] = {}

    def src(self, i: int) -> Image.Image:
        if i not in self.cache:
            if len(self.cache) >= 3:
                self.cache.pop(next(iter(self.cache)))
            self.cache[i] = Image.open(SRC / f"f_{i + 1:03d}.png").convert("RGB")
        return self.cache[i]

    def frame(self, i: int) -> Image.Image:
        p = i * (N_SRC - 1) / (N_SLOW - 1)
        a = int(p)
        b = min(a + 1, N_SRC - 1)
        w = p - a
        if w < 1e-4:
            return self.src(a).copy()
        return Image.blend(self.src(a), self.src(b), w)


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    for f in DST.glob("*.png"):
        f.unlink()
    sl = Slowed()
    n = N_SLOW - D  # 192 frames
    # 회전: 재생이 깨끗한 프레임(27번)에서 시작하고, 크로스페이드 구간은 끝에 오게 한다.
    #   z[i] = y[(i + D) % n]  → 시작 y[27]=slow[27] (깨끗), 끝 y[26]≈slow[26] → 고리 이음이 연속.
    for i in range(n):
        t = (i + D) % n
        if t < D:
            u = (t + 0.5) / D  # 0→1 fade: tail (out) → head (in)
            img = Image.blend(sl.frame(N_SLOW - D + t), sl.frame(t), u)
        else:
            img = sl.frame(t)
        img.save(DST / f"f_{i:03d}.png")
    print("wrote", n, "frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
