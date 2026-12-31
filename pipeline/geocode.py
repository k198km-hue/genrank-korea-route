"""Nominatim (OpenStreetMap) 좌표 조회 — 빌드 타임 전용, 결과는 data/geocode.json 에 캐시.

- 이용 규칙: 1초에 1회 이하, 고유 User-Agent. 좌표 © OpenStreetMap contributors (ODbL).
- countrycodes=kr 로 대한민국 결과만 받는다 → 해외 장소는 결과가 없어 '국내 아님'으로 걸러진다.
- 기존 genrank-nalssi/data/geocache.json 의 검증된 좌표(41곳)를 씨앗으로 복사해 재조회를 줄인다.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "geocode.json"
SEED = ROOT.parent / "genrank-nalssi" / "data" / "geocache.json"
UA = "genrank-korea-route/1.0 (+https://github.com/k198km-hue/genrank-korea-route; k198km@gmail.com)"
KST = timezone(timedelta(hours=9))


def load_cache() -> dict:
    if CACHE.exists():
        return json.loads(CACHE.read_text(encoding="utf-8"))
    data: dict = {}
    if SEED.exists():
        try:
            seed = json.loads(SEED.read_text(encoding="utf-8"))
            for k, v in seed.items():
                if v.get("lat") and v.get("lon"):
                    data[k] = {
                        "lat": v["lat"],
                        "lon": v["lon"],
                        "display_name": v.get("display_name", ""),
                        "source": "seed:genrank-nalssi(data/geocache.json)",
                    }
        except Exception:
            pass
    return data


def save_cache(cache: dict) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


ADMIN_WORDS = ("면", "읍", "리", "동", "군", "구", "시")


def _looks_like_region(query: str, display_name: str) -> bool:
    """질의(장소명)가 행정구역 이름과 우연히 겹친 결과인지(예: '몽탄' → '몽탄면') 표시.

    결과 이름의 첫 조각이 '질의+행정구역 낱말'(몽탄면·몽탄리 등)일 때만 약한 매칭으로 본다.
    ('도미인' → '도미인 Express 서울인사동' 처럼 주소 끝이 '동'인 경우는 약한 매칭이 아니다.)
    """
    first = display_name.split(",")[0].strip()
    for w in ADMIN_WORDS:
        if first == query + w:
            return True
    return False


def geocode(name: str, cache: dict, session: requests.Session, sleep: float = 1.1) -> dict | None:
    """대한민국 결과 1건 반환. 없으면 None(= 국내 장소 아님)."""
    if name in cache:
        rec = cache[name]
        if rec.get("missing"):
            return None
        if not rec.get("manual"):
            rec["weak_match"] = _looks_like_region(name, rec.get("display_name", ""))
        return rec
    try:
        r = session.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": name, "format": "json", "countrycodes": "kr", "limit": 1, "accept-language": "ko"},
            headers={"User-Agent": UA},
            timeout=25,
        )
        time.sleep(sleep)
        res = r.json() if r.status_code == 200 else []
    except Exception:
        res = []
    if not res:
        cache[name] = {"missing": True, "source": "nominatim", "fetched_at": datetime.now(KST).isoformat(timespec="seconds")}
        return None
    top = res[0]
    rec = {
        "lat": float(top["lat"]),
        "lon": float(top["lon"]),
        "display_name": top.get("display_name", ""),
        "osm_class": top.get("class"),
        "osm_type": top.get("type"),
        "source": "nominatim",
        "fetched_at": datetime.now(KST).isoformat(timespec="seconds"),
    }
    rec["weak_match"] = _looks_like_region(name, rec["display_name"])
    cache[name] = rec
    return rec


def new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    return s
