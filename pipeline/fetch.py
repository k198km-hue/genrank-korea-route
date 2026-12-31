#!/usr/bin/env python3
"""GenRank.com API v2 에서 이번 주 데이터를 받아 data/raw 에 캐시한다 (빌드 타임 전용).

  python -m pipeline.fetch                     # 이번 주 확인 + 필요한 요청(이미 받은 것은 캐시 재사용)
  python -m pipeline.fetch --only-if-new-week  # 새 주가 아니면 아무것도 하지 않는다 (주간 자동화용)

호출 순서 (한도 절약):
  1. GET /runs?weeks=3                          → 가장 최근 완료 주 확인
  2. GET /categories?limit=1000                 → 카탈로그(657)
  3. 테마 카테고리마다 GET /categories/{key}/questions?limit=200  → 질문 목록
  4. 테마 카테고리마다 GET /categories/{key}/rankings?limit=60    → 카테고리 순위
  5. 설정(config/theme_map.yml)의 테마 질문 전체를 GET /questions/results?slugs=… (50개씩)
키는 환경변수 GENRANK_API_KEY 또는 ~/.config/genrank.env 에서만 읽는다(출력·저장 금지).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pipeline.genrank import GenRankClient  # noqa: E402

SNAP_ROOT = ROOT / "data" / "snapshot"
CONFIG = ROOT / "config" / "theme_map.yml"
CATALOG_FILE = ROOT / "data" / "raw" / "_catalog_summary.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only-if-new-week", action="store_true")
    ap.add_argument("--rebuild", action="store_true", help="캐시가 있어도 스냅샷만 다시 계산(네트워크 호출 없음)")
    args = ap.parse_args(argv)

    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    if args.rebuild:
        print("rebuild: snapshot 은 `python -m pipeline.snapshot` 이 계산합니다 (네트워크 호출 없음)")
        return 0

    client = GenRankClient()
    runs = client.get("/runs", {"weeks": 3})
    done = [r for r in runs.get("runs", []) if r.get("status") == "completed" and r.get("week_start")]
    if not done:
        print("no completed GenRank run found")
        return 1
    week_start = max(r["week_start"] for r in done)
    print("latest completed week_start:", week_start, "| quota left:", client.state.get("quota_remaining"))
    if args.only_if_new_week and (SNAP_ROOT / week_start).exists():
        print("snapshot for this week already exists — nothing to fetch")
        return 0

    cats = client.get("/categories", {"limit": 1000})
    print("catalog categories:", len(cats.get("categories", [])))

    theme_cats = sorted({c for t in cfg["themes"] for c in t.get("categories", [])})
    for key in theme_cats:
        q = client.get(f"/categories/{key}/questions", {"limit": 200})
        client.get(f"/categories/{key}/rankings", {"limit": 60})
        print(f"  {key}: {len(q.get('questions', q))} questions")

    slugs = []
    for t in cfg["themes"]:
        for s in t["questions"]:
            if s not in slugs:
                slugs.append(s)
    got = 0
    for i in range(0, len(slugs), 50):
        batch = slugs[i:i + 50]
        d = client.get("/questions/results", {"slugs": ",".join(batch)})
        got += len(d.get("results", []))
    print("question results:", got, "/", len(slugs), "| quota left:", client.state.get("quota_remaining"))
    print("next: python -m pipeline.snapshot && python build.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
