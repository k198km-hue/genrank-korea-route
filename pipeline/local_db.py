#!/usr/bin/env python3
"""OpenStreetMap 캐시(data/local_osm/raw) → local_places.json (한국 실제 장소 확충).

- 상호·주소·전화·영업시간·홈페이지가 OSM 에 적힌 장소만, 구역(zone)마다 종류별 상한 안에서 고른다.
- AI 추천(GenRank) 장소가 우선하도록 로컬 장소의 테마 가중치는 낮게(≤0.62) 둔다.
- 표기: Local verified · OpenStreetMap (ODbL). AI 추천 배지와 섞지 않는다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "local_osm" / "raw"

BRAND_RE = re.compile(
    r"스타벅스|이디야|투썸|메가커피|컴포즈|빽다방|할리스|파리바게뜨|뚜레쥬르|던킨|배스킨|서브웨이|맥도날드|버거킹|KFC|롯데리아|"
    r"맘스터치|김밥천국|한솥|본죽|세븐일레븐|GS25|이마트24|노브랜드|올리브영|다이소|코스트코|이마트|홈플러스|롯데마트|"
    r"메가박스|CGV|롯데시네마|폴바셋|커피빈|엔제리너스|탐앤탐스|요거프레소|신전떡볶이|홍콩반점|미스터피자|도미노피자|파파존스|"
    r"피자헛|크리스피|봉구스|애슐리|빕스|아웃백|샐러디|이삭토스트|공차|배달의민족|컬리|쿠팡|무인|자판기|ATM|주차장|"
    r"맥도날드|던킨도너츠|배스킨라빈스|베스킨라빈스|31아이스크림|요기요|네이버|카카오|SK|GS |S-OIL|HD현대|현대오일|신한은행|국민은행|우리은행|하나은행|농협은행|기업은행|"
    r"쿠우쿠우|BBQ|60계|59쌀피자|설빙|파스쿠찌|카페베네|메가MGC|커피베이|역전할머니|유가네|교촌|굽네|비비큐|처갓집|네네치킨|호식이|페리카나|반올림피자|청년피자|알볼로|투썸|피자먹다|피자베이|명륜진사|"
    r"파리바게트|봉구스|이삭토스트|노브랜드|맘스터치|스타벅스|할리스|탐앤탐스|요거프레소|던킨|배달|픽업|드라이브스루|무인|셀프빨래|코인노래|당구장|PC방|편의점|약국|의원|병원|치과|한의원|미용실|헤어|네일"
)
# 한 장소가 아니다 / 폐업·방치·이름만 있는 것
BAD_RE = re.compile(r"폐업|방치|비석 무리|남문 유적|비좌|내몽고|동물병원|동물농장|오리집|사슴우리|고양이 카페|펫샵|분양|전시장 매표소|매표소|주차장|화장실|버스정류장|지하철역|입구$")


# 종류별 (kind, duration, 테마 가중치)
THEME_W = {
    # 2026-12-31 조정: GenRank AI 추천(가중치 0.3~1.0)이 앞서고, 로컬 장소(최대 0.30)는 빈 슬롯을 채운다
    # 식당·카페·바는 '맛집탐방(4)'에만 — 음식 0%면 식사 슬롯에 넣지 않는다(하드룰)
    "restaurant": {"4": 0.30},
    "bakery": {"4": 0.24},
    "cafe": {"4": 0.24},
    "bar": {"4": 0.26},
    "museum": {"1": 0.18, "5": 0.30, "8": 0.14, "9": 0.24, "10": 0.16},
    "gallery": {"1": 0.18, "5": 0.30, "8": 0.14, "9": 0.24, "10": 0.16},
    "heritage": {"1": 0.28, "5": 0.14, "8": 0.08, "9": 0.10, "10": 0.10},
    "attraction": {"1": 0.14, "8": 0.22, "9": 0.22, "10": 0.22, "3": 0.10},
    "park": {"1": 0.12, "8": 0.20, "9": 0.22, "10": 0.22, "3": 0.14},
    "mall": {"1": 0.10, "8": 0.16, "9": 0.14, "10": 0.22},
    "themepark": {"5": 0.18, "10": 0.30, "8": 0.12, "9": 0.08},
    "zoo": {"5": 0.18, "10": 0.30, "8": 0.12, "9": 0.08},
    "aquarium": {"5": 0.18, "10": 0.30, "8": 0.12, "9": 0.08},
    "stay": {"9": 0.26, "8": 0.12, "10": 0.12},
}
KIND = {
    "restaurant": ("food", "meal"), "bakery": ("cafe", "meal"), "cafe": ("cafe", "meal"), "bar": ("food", "meal"),
    "museum": ("experience", "half"), "gallery": ("experience", "half"), "heritage": ("heritage", "half"),
    "attraction": ("attraction", "half"), "park": ("attraction", "half"), "mall": ("attraction", "half"),
    "themepark": ("themepark", "half"), "zoo": ("themepark", "half"), "aquarium": ("themepark", "half"), "stay": ("stay", "stay"),
}
# 구역별 종류 상한 (서울 도심은 식당·카페를 조금 더)
CAPS_SEOUL = {"restaurant": 9, "bakery": 2, "cafe": 5, "bar": 2, "museum": 3, "gallery": 2, "heritage": 3,
              "attraction": 3, "park": 2, "mall": 1, "themepark": 1, "zoo": 1, "aquarium": 1, "stay": 3}
CAPS_DEFAULT = {"restaurant": 7, "bakery": 2, "cafe": 4, "bar": 2, "museum": 3, "gallery": 1, "heritage": 2,
                "attraction": 3, "park": 2, "mall": 1, "themepark": 1, "zoo": 1, "aquarium": 1, "stay": 3}


URL_RE = re.compile(r"^(https?://)?[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+(/[^\s<>\"]*)?$")


def clean_url(u: str) -> str:
    """OSM website 태그 정리 — 도메인처럼 생긴 값만 https:// 를 붙여 남긴다('ok', 인스타 아이디 같은 값은 버림)."""
    u = (u or "").strip()
    if not u or not URL_RE.match(u) or "(" in u:
        return ""
    return u if u.startswith("http") else "https://" + u


def _qual(t: dict) -> bool:
    return bool(clean_url(t.get("website") or t.get("contact:website") or "") or t.get("wikidata") or t.get("wikipedia") or t.get("phone"))


def _score(t: dict) -> float:
    s = 0.0
    if t.get("wikidata"):
        s += 3
    if t.get("wikipedia"):
        s += 3
    if t.get("website") or t.get("contact:website"):
        s += 2
    if t.get("opening_hours"):
        s += 1.5
    if t.get("phone") or t.get("contact:phone"):
        s += 1
    if t.get("cuisine"):
        s += 0.5
    if t.get("name:en"):
        s += 0.5
    if t.get("description"):
        s += 0.5
    try:
        s += float(t.get("stars") or 0) / 2
    except ValueError:
        pass
    if t.get("heritage"):
        s += 1
    return s


def _classify(t: dict) -> str | None:
    amb, tou, his, lei, shop = t.get("amenity"), t.get("tourism"), t.get("historic"), t.get("leisure"), t.get("shop")
    if amb == "restaurant":
        return "restaurant" if (_qual(t) or (t.get("opening_hours") and t.get("phone"))) else None
    if amb == "bakery":
        return "bakery" if _qual(t) else None
    if amb == "cafe":
        return "cafe" if _qual(t) else None
    if amb in ("bar", "pub"):
        return "bar" if (_qual(t) or t.get("opening_hours") or t.get("phone")) else None
    if tou == "museum":
        return "museum"
    if tou == "gallery":
        return "gallery"
    if tou in ("zoo", "aquarium"):
        return tou
    if tou == "theme_park":
        return "themepark"
    if tou == "attraction":
        return "attraction" if (_qual(t) or t.get("opening_hours")) else None
    if his:
        return "heritage"
    if lei in ("park", "garden"):
        return "park"
    if shop == "mall":
        return "mall"
    if tou == "hotel":
        return "stay" if clean_url(t.get("website") or t.get("contact:website") or "") else None
    return None


def _slug(en: str, cat: str, eid) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (en or "").lower()).strip("-")
    return s or f"{cat}-{str(eid).replace('/', '-')}"


def build(zones: dict, genrank_names: set[str]) -> list[dict]:
    """zones: {zone_id: {...}} (regions.yml). 캐시 파일이 없으면 빈 목록."""
    out: list[dict] = []
    seen_names = {re.sub(r"\s+", "", n) for n in genrank_names}
    used_slugs: set[str] = set()
    for f in sorted(RAW_DIR.glob("*__all.json")):
        zone = f.name.split("__")[0]
        if zone not in zones:
            continue
        caps = CAPS_SEOUL if zone.startswith("seoul-") else CAPS_DEFAULT
        els = json.loads(f.read_text(encoding="utf-8")).get("elements", [])
        seen_ids = set()
        buckets: dict[str, list] = {}
        for e in els:
            key = (e.get("type"), e.get("id"))
            if key in seen_ids:
                continue
            seen_ids.add(key)
            t = e.get("tags") or {}
            name = (t.get("name:ko") or t.get("name") or "").strip()
            if not name or len(name) > 30:
                continue
            if not re.search(r"[\uac00-\ud7a3]", name):
                continue  # 한국어 상호만
            if BRAND_RE.search(name) or BAD_RE.search(name):
                continue
            nm = re.sub(r"\s+", "", name)
            if nm in seen_names:
                continue
            # GenRank 장소와 이름이 겹치면(부분 포함 포함) 로컬에서 또 넣지 않는다
            if any((nm in g or g in nm) and min(len(nm), len(g)) >= 4 for g in seen_names if len(g) >= 4):
                continue
            if e.get("lat") is None or e.get("lon") is None:
                continue
            cat = _classify(t)
            if not cat:
                continue
            buckets.setdefault(cat, []).append((e, t, name, cat))
        for cat, items in buckets.items():
            items.sort(key=lambda x: (-_score(x[1]), x[2]))
            cap = caps.get(cat, 2)
            n = 0
            for e, t, name, cat in items:
                if n >= cap:
                    break
                nm = re.sub(r"\s+", "", name)
                if nm in seen_names or any((nm in g or g in nm) and min(len(nm), len(g)) >= 4 for g in seen_names if len(g) >= 4):
                    continue  # 종류가 달라도 같은 이름(예: 풍남문 유적·명소)은 한 번만
                kind, dur = KIND[cat]
                en = (t.get("name:en") or "").strip()
                slug = _slug(en, cat, f"{e.get('type')}{e.get('id')}")
                if slug in used_slugs:
                    slug = f"{slug}-{e.get('id')}"
                used_slugs.add(slug)
                seen_names.add(re.sub(r"\s+", "", name))
                w = THEME_W[cat]
                district = (t.get("addr:district") or t.get("addr:subdistrict") or "").strip()
                addr = " ".join(x for x in (t.get("addr:city") or "", district, t.get("addr:street") or "", t.get("addr:housenumber") or "") if x).strip()
                out.append({
                    "id": f"osm:{e.get('type')}/{e.get('id')}", "slug": slug, "name": name, "name_en": en,
                    "source": "osm", "category": cat, "kind": kind, "duration": dur, "zone": zone,
                    "lat": float(e["lat"]), "lon": float(e["lon"]),
                    "theme_ids": sorted(int(k) for k in w), "w": w,
                    "mention_answers": 0, "unanimous": False, "theme_hits": {},
                    "address": addr, "district": district,
                    "phone": (t.get("phone") or t.get("contact:phone") or "").strip(),
                    "website": clean_url(t.get("website") or t.get("contact:website") or ""),
                    "opening_hours": (t.get("opening_hours") or "").strip(),
                    "cuisine": (t.get("cuisine") or "").strip(),
                    "description": (t.get("description:ko") or t.get("description") or "").strip()[:200],
                    "wikidata": t.get("wikidata") or "", "wikipedia": t.get("wikipedia") or "",
                    "wikimedia_commons": t.get("wikimedia_commons") or "",
                    "osm_url": f"https://www.openstreetmap.org/{e.get('type')}/{e.get('id')}",
                    "local_score": round(_score(t), 2),
                })
                n += 1
    return out


if __name__ == "__main__":
    import sys
    import yaml
    sys.path.insert(0, str(ROOT))
    snap = sorted((ROOT / "data" / "snapshot").iterdir())[-1]
    places = json.loads((snap / "places.json").read_text(encoding="utf-8"))
    regions = yaml.safe_load((ROOT / "config" / "regions.yml").read_text(encoding="utf-8"))
    res = build(regions["zones"], {p["name"] for p in places})
    (snap / "local_places.json").write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    from collections import Counter
    print(len(res), Counter(p["category"] for p in res))
    print(Counter(p["zone"] for p in res).most_common())
