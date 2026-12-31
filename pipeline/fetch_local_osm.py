#!/usr/bin/env python3
"""Local Korean places from OpenStreetMap (Overpass API) — build-time only, cached.

목적: GenRank AI 추천 장소(163곳)만으로는 "음식점·명소가 이렇게 없나"라는 지적을 받아,
한국 실제 장소(식당·카페·바·명소·박물관·공원·호텔)를 OpenStreetMap 태그로 확충한다.

원칙
- 상호·주소·전화·영업시간·홈페이지가 OSM 에 실제로 적힌 장소만 후보로 둔다(지어내지 않음).
- 프랜차이즈·편의점·마트 같은 브랜드는 거르고, 구역(zone) 중심 반경 안의 장소만 모은다.
- 라이선스: © OpenStreetMap contributors, ODbL. 각 장소는 OSM 객체 링크를 함께 저장한다.
- 응답은 data/local_osm/raw/<zone>__<class>.json 에 캐시한다(재실행 시 네트워크 호출 없음).

사용: python -m pipeline.fetch_local_osm [--zones seoul-jongno,seoul-gangnam] [--force]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "local_osm" / "raw"
UA = "TenFlavorsLocalDB/1.0 (https://k198km-hue.github.io/genrank-korea-route)"
MIRRORS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.osm.ch/api/interpreter",
]

# 구역별 반경(m): 서울 도심은 좁게, 지방은 넓게
RADIUS = {
    "seoul-jongno": 3200, "seoul-gangnam": 3600, "busan-haeundae": 5200, "jeju-east": 9000,
    "jeju-west": 9000, "gyeonggi-south": 6500, "incheon": 5000, "gangwon-sokcho": 6000,
    "daejeon": 6000, "gyeongju": 6500, "gunsan": 5000, "jeonju": 5000, "yeosu": 5000,
    "tongyeong": 6000, "daegu": 5000, "gwangju": 5500,
}
DEFAULT_RADIUS = 5000

# 한 번의 Overpass 질의로 구역의 '품질 태그가 실제로 있는' 장소만 받는다:
#   식당·베이커리 — 홈페이지 / 위키데이터 / (영업시간+전화) 중 하나
#   카페 — 홈페이지 / 위키데이터
#   바·펍, 관광지(박물관·미술관·명소·동물원·수족관·테마파크), 사적(궁궐·성문·유적), 공원(위키데이터),
#   쇼핑몰, 호텔(홈페이지)
QUERY_PARTS = [
    'nwr["amenity"~"^(restaurant|bakery)$"]["name"]["website"]({bbox});',
    'nwr["amenity"="restaurant"]["name"]["wikidata"]({bbox});',
    'nwr["amenity"="restaurant"]["name"]["opening_hours"]["phone"]({bbox});',
    'nwr["amenity"="cafe"]["name"]["website"]({bbox});',
    'nwr["amenity"="cafe"]["name"]["wikidata"]({bbox});',
    'nwr["amenity"~"^(bar|pub)$"]["name"]({bbox});',
    'nwr["tourism"~"^(museum|gallery|attraction|zoo|aquarium|theme_park)$"]["name"]({bbox});',
    'nwr["historic"~"^(castle|palace|fort|gate|city_gate|ruins|archaeological_site)$"]["name"]({bbox});',
    'nwr["leisure"~"^(park|garden)$"]["name"]["wikidata"]({bbox});',
    'nwr["shop"="mall"]["name"]({bbox});',
    'nwr["tourism"="hotel"]["name"]["website"]({bbox});',
]


def zone_body(bbox: str) -> str:
    return "[out:json][timeout:150];\n(\n" + "\n".join(p.format(bbox=bbox) for p in QUERY_PARTS) + "\n);\nout center tags;"


def bbox_of(lat: float, lon: float, radius_m: int) -> str:
    import math as _m
    dlat = radius_m / 111000.0
    dlon = radius_m / (111000.0 * _m.cos(_m.radians(lat)))
    return f"{lat - dlat:.4f},{lon - dlon:.4f},{lat + dlat:.4f},{lon + dlon:.4f}"


KEEP_TAGS = ("name", "name:en", "name:ko", "amenity", "tourism", "historic", "leisure", "shop", "cuisine",
             "opening_hours", "phone", "contact:phone", "website", "contact:website", "wikidata", "wikipedia",
             "addr:city", "addr:district", "addr:street", "addr:housenumber", "addr:postcode", "addr:subdistrict",
             "stars", "description", "description:en", "description:ko", "image", "wikimedia_commons", "heritage")


def trim(e: dict) -> dict:
    t = e.get("tags") or {}
    return {"type": e.get("type"), "id": e.get("id"), "lat": e.get("lat") or (e.get("center") or {}).get("lat"),
            "lon": e.get("lon") or (e.get("center") or {}).get("lon"),
            "tags": {k: t[k] for k in KEEP_TAGS if k in t}}


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def zone_centroids() -> dict[str, tuple[float, float]]:
    """기존 기준 장소(스냅샷 + place_meta)에서 구역 중심을 계산한다."""
    snap = ROOT / "data" / "snapshot"
    week = sorted(d for d in snap.iterdir() if d.is_dir())[-1]
    places = json.loads((week / "places.json").read_text(encoding="utf-8"))
    meta = yaml.safe_load((ROOT / "config" / "place_meta.yml").read_text(encoding="utf-8"))["places"]
    # 이 파일이 만든 local 장소는 제외(기준 좌표가 아니라 결과물)
    pts: dict[str, list[tuple[float, float]]] = {}
    for p in places:
        m = meta.get(p["slug"], {})
        z = m.get("zone")
        if z and p.get("lat") is not None:
            pts.setdefault(z, []).append((p["lat"], p["lon"]))
    out = {}
    for z, v in pts.items():
        out[z] = (sum(x[0] for x in v) / len(v), sum(x[1] for x in v) / len(v))
    return out


def overpass(body: str, cache_file: Path, force: bool = False) -> list[dict]:
    if cache_file.exists() and not force:
        return json.loads(cache_file.read_text(encoding="utf-8")).get("elements", [])
    last = ""
    for attempt in range(10):
        url = MIRRORS[attempt % len(MIRRORS)]
        try:
            r = requests.post(url, data={"data": body}, headers={"User-Agent": UA}, timeout=90)
            if r.status_code == 200:
                data = r.json()
                els = [trim(e) for e in data.get("elements", [])]
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps({"fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "elements": els},
                                                 ensure_ascii=False), encoding="utf-8")
                return els
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = type(e).__name__
        time.sleep(4 + attempt * 2)
    print("  ! overpass failed:", last, cache_file.name)
    return []


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zones", default="", help="comma separated zone ids (default: all with a centroid)")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    cent = zone_centroids()
    zones = [z for z in args.zones.split(",") if z] or sorted(cent)
    for z in zones:
        if z not in cent:
            print("skip (no centroid):", z)
            continue
        lat, lon = cent[z]
        bb = bbox_of(lat, lon, RADIUS.get(z, DEFAULT_RADIUS))
        cf = OUT / f"{z}__all.json"
        t0 = time.time()
        els = overpass(zone_body(bb), cf, args.force)
        print(f"{z:18s} {len(els):5d} elems ({time.time() - t0:.1f}s)")
        time.sleep(2.0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
