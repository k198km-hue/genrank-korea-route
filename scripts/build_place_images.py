#!/usr/bin/env python3
"""장소 이미지 재구축 (2026-12-31) — '엉뚱한 해외 대표사진 0건' 원칙.

- 검수된 실제 한국 장소 사진만 `photo` 로 쓴다:
    (a) 2026-12-31 눈으로 검수한 기존 Wikimedia Commons 사진 37장(장소 일치 확인)
    (b) 새 장소는 한국어 위키백과 문서 좌표 ≤3km 이거나, Commons 지오서치에서 이름이 맞고 파일 GPS ≤0.8km 인 사진만
    (c) OSM `wikimedia_commons` 태그가 있으면 그 파일(무료 라이선스 + 좌표 확인)
- 맞는 사진이 없으면 **해외 사진을 대신 쓰지 않고** 깔끔한 타이포 카드(한국어 이름 + 지역)를 만든다.
  카드의 크레딧은 "Representative photo · typographic card" 로 정직하게 표시한다.
- 출력: assets/places/*.webp (480×360) · data/place_images.json

실행: python scripts/build_place_images.py [--no-commons]
"""
from __future__ import annotations

import argparse
import html
import io
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT_IMG = ROOT / "assets" / "places"
OUT_JSON = ROOT / "data" / "place_images.json"
CACHE = ROOT / "scratch" / "commons_cache"
UA = "TenFlavorsImageBuild/1.0 (https://k198km-hue.github.io/genrank-korea-route)"
FREE_RE = re.compile(r"^(cc[ -]?by|cc0|public domain|pd|kogl\s*type\s*1)", re.I)
FONT_B = str(ROOT / "assets" / "fonts_src" / "Pretendard-Bold.otf")
FONT_R = str(ROOT / "assets" / "fonts_src" / "Pretendard-Regular.otf")

# 2026-12-31 눈으로 확인한 기존 사진 37장 (장소 일치·한국 확인). 국립과천과학관(K-EMU 기차 사진)은 제외.
AUDITED_OK = [
    "deokgu-hot-spring", "lotte-world-adventure", "seokchon-lake", "jongmyo-shrine", "bukhansan", "seoraksan",
    "deogyusan", "hallasan", "changdeokgung-palace", "ulleungdo-island", "seoraksan-national-park",
    "inwangsan", "jeonju-hanok-village", "gwangan-bridge", "mmca-deoksugung", "bulguksa-temple", "coex-aquarium",
    "seoul-children-s-grand-park", "suwon-hwaseong-fortress", "everland", "taegeukdang", "aqua-planet-jeju",
    "naejangsan", "jirisan", "donggung-palace-and-wolji-pond", "gyeongju-world", "geomundo-island",
    "iseongdang-bakery", "gyeongbokgung-palace", "daereungwon-tomb-complex", "national-museum-of-korea",
    "naksan-park", "lotte-world-tower", "gwangjang-market", "achasan", "leeum-museum-of-art", "seongsimdang",
]
AUDITED_FILES = {"seongsimdang": "Sungsimdang_2019.jpg"}

# 2026-12-31 눈으로 보고 거른 사진(다른 장소·불분명·품질 불량) → 타입 카드로 대체
REJECT = {
    "gwacheon-national-science-museum",  # K-EMU 기차 사진(박물관 아님)
    "ddp-dongdaemun-design-plaza",       # 인파 사진 — 장소 식별 불분명
    "songdo-central-park-hotel",         # 공원 사진(호텔 아님)
    "busan-business-hotel",              # 부산역 간판 사진(호텔 아님)
    "pungnammun", "pungnammun-157646770",  # 어두운 사진
    "changgyeonggung-palace",            # 버스정류장 사진(궁 아님)
    "marronnier-park",                   # 공원이 아닌 거리 전경
    "namsan-mountain-seoul",             # 2026-12-31 최종 감사: CCTV/자물쇠 사진(산 아님)
    "konkuk-university-museum",          # 2026-12-31 최종 감사: 옆 병원 건물 사진(박물관 아님)
}

# 카드 색 (에디토리얼 팔레트의 저채도 변주)
CARD_TONES = {
    "food": ("#F3E7DA", "#9A3B22"), "cafe": ("#EFE6D8", "#7A4A2B"), "bar": ("#E9E4EA", "#5B3A66"),
    "heritage": ("#EAE6D8", "#6B5320"), "experience": ("#E3EAE4", "#2F5D4A"), "attraction": ("#E6E9EC", "#2C4A63"),
    "themepark": ("#F2E3E6", "#8C2F4A"), "stay": ("#E8E8E2", "#3F4A3C"), "mountain": ("#E2EAE0", "#33553A"),
    "beach": ("#E0EBF0", "#1F5B7A"), "island": ("#E0ECE9", "#1F6B63"), "village": ("#E6ECDD", "#3E5B2A"),
    "default": ("#EDEAE2", "#3A362E"),
}
CARD_LABEL = {
    "food": ("RESTAURANT", "음식점"), "cafe": ("CAFE · BAKERY", "카페 · 베이커리"), "bar": ("BAR · PUB", "바 · 펍"),
    "heritage": ("HERITAGE", "유적 · 궁궐"), "experience": ("MUSEUM · EXPERIENCE", "미술관 · 체험"),
    "attraction": ("ATTRACTION", "명소 · 공원"), "themepark": ("THEME PARK", "테마파크"),
    "stay": ("STAY", "숙소"), "mountain": ("MOUNTAIN", "산"), "beach": ("BEACH", "해변"),
    "island": ("ISLAND", "섬"), "village": ("RURAL EXPERIENCE VILLAGE", "농어촌체험휴양마을"),
}


def api(url: str, params: dict | None = None) -> dict:
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    key = re.sub(r"[^a-zA-Z0-9]+", "_", url)[-180:]
    CACHE.mkdir(parents=True, exist_ok=True)
    cf = CACHE / (key + ".json")
    if cf.exists():
        return json.loads(cf.read_text(encoding="utf-8"))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
    except Exception:  # noqa: BLE001
        d = {}
    cf.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    time.sleep(0.25)
    return d


def hav(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def file_from_url(url: str) -> str:
    if "/wikipedia/commons/" not in url:
        return ""
    rest = url.split("/wikipedia/commons/", 1)[1].split("?", 1)[0]
    parts = rest.split("/")
    if parts[0] == "thumb":
        return urllib.parse.unquote(parts[3]) if len(parts) >= 5 else ""
    return urllib.parse.unquote(parts[2]) if len(parts) >= 3 else ""


def commons_info(file_title: str, width: int = 640) -> dict | None:
    d = api("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "format": "json", "prop": "imageinfo|coordinates", "iiprop": "url|extmetadata|size|mime",
        "iiurlwidth": str(width), "titles": "File:" + file_title, "redirects": "1",
    })
    for _, pg in (d.get("query") or {}).get("pages", {}).items():
        ii = (pg.get("imageinfo") or [None])[0]
        if not ii:
            continue
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        if not FREE_RE.match(lic.strip()):
            return None
        if not (ii.get("mime") or "").startswith("image/") or ii.get("mime") == "image/svg+xml":
            return None
        if int(ii.get("width") or 0) < 600:
            return None
        artist = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", ""))
        artist = html.unescape(re.sub(r"\s+", " ", artist)).strip()[:70] or "Wikimedia Commons"
        coord = (pg.get("coordinates") or [None])[0]
        desc = re.sub(r"<[^>]+>", "", (md.get("ImageDescription") or {}).get("value", ""))[:300]
        return {"license": lic.strip(), "author": artist, "thumb": ii.get("thumburl") or ii.get("url"),
                "page": ii.get("descriptionurl"), "file": file_title, "lat": coord.get("lat") if coord else None,
                "lon": coord.get("lon") if coord else None, "desc": desc,
                "wikipedia": (md.get("Artist") or {}).get("value", "")}
    return None


def wiki_photo(name: str, lat: float | None, lon: float | None) -> dict | None:
    """한국어 위키백과 문서 대표 사진 — 문서 좌표가 장소 좌표 3km 이내일 때만."""
    if lat is None:
        return None
    q = re.sub(r"\s*\(.*?\)\s*", "", name).strip()
    s = api("https://ko.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(q))
    orig = s.get("originalimage") or s.get("thumbnail") or {}
    url = orig.get("source", "")
    if not url or not s.get("title"):
        return None
    ft = file_from_url(url)
    if not ft:
        return None
    wd = api("https://ko.wikipedia.org/w/api.php", {"action": "query", "format": "json", "prop": "coordinates",
                                                     "titles": s["title"], "redirects": "1"})
    coords = None
    for pg in (wd.get("query") or {}).get("pages", {}).values():
        coords = (pg.get("coordinates") or [None])[0]
    if not coords or hav(lat, lon, coords["lat"], coords["lon"]) > 3.0:
        return None
    info = commons_info(ft)
    if not info:
        return None
    if info.get("lat") is not None and hav(lat, lon, info["lat"], info["lon"]) > 5.0:
        return None
    return info


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


def commons_near(name: str, lat: float | None, lon: float | None, radius_m: int = 500) -> dict | None:
    """Commons 지오서치 — 파일 제목에 장소 이름이 들어 있고, 파일 GPS 가 0.8km 이내일 때만."""
    if lat is None:
        return None
    nm = norm(re.sub(r"\s*\(.*?\)\s*", "", name))
    if len(nm) < 2:
        return None
    d = api("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "format": "json", "list": "geosearch",
        "gscoord": f"{lat}|{lon}", "gsradius": str(radius_m), "gslimit": "40", "gsnamespace": "6"})
    for g in (d.get("query") or {}).get("geosearch", []):
        title = g["title"].replace("File:", "")
        if nm not in norm(title) and not title.lower().startswith(nm[:4]):
            continue
        info = commons_info(title)
        if not info:
            continue
        if info.get("lat") is not None and hav(lat, lon, info["lat"], info["lon"]) > 0.8:
            continue
        if hav(lat, lon, g["lat"], g["lon"]) > 2.0:
            continue
        return info
    return None


def download_webp(url: str, dest: Path) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:  # noqa: BLE001
        return False
    # 4:3 중앙 크롭 후 480×360
    w, h = im.size
    if w / h > 4 / 3:
        nw = int(h * 4 / 3)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w * 3 / 4)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    im = im.resize((480, 360), Image.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "WEBP", quality=78, method=4)
    return True


def wrap(draw, text, font, width):
    words = list(text) if any("\uac00" <= ch <= "\ud7a3" for ch in text) else text.split(" ")
    lines, cur = [], ""
    joiner = "" if words and len(words[0]) == 1 else " "
    for w in words:
        trial = (cur + joiner + w).strip() if cur else w
        if draw.textlength(trial, font=font) <= width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def make_card(dest: Path, title: str, sub: str, cat: str, kicker_en: str, kicker_ko: str, footer: str):
    """타이포 카드 480×360 — 한국어 이름 중심의 편집 디자인. 사진이 아님을 크레딧에 명시한다."""
    bg, accent = CARD_TONES.get(cat, CARD_TONES["default"])
    W, H = 480, 360
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    # left accent bar + hairline frame
    d.rectangle([0, 0, 10, H], fill=accent)
    d.rectangle([26, 26, W - 26, H - 26], outline=accent, width=1)
    fk = ImageFont.truetype(FONT_B, 15)
    d.text((42, 44), kicker_en, font=fk, fill=accent)
    try:
        d.text((42 + d.textlength(kicker_en, font=fk) + 10, 44), "· " + kicker_ko, font=ImageFont.truetype(FONT_R, 14), fill=accent)
    except Exception:  # noqa: BLE001
        pass
    d.line([(42, 72), (W - 42, 72)], fill=accent, width=2)
    # title — 긴 이름은 폰트 크기를 줄여 2~3줄
    tsize = 44 if len(title) <= 10 else (36 if len(title) <= 16 else 30)
    ft = ImageFont.truetype(FONT_B, tsize)
    lines = wrap(d, title, ft, W - 96)[:3]
    y = 98 if len(lines) <= 2 else 92
    for ln in lines:
        d.text((42, y), ln, font=ft, fill="#16181B")
        y += int(tsize * 1.2)
    if sub:
        fs = ImageFont.truetype(FONT_R, 18)
        yy = min(y + 6, H - 112)
        for ln in wrap(d, sub, fs, W - 96)[:2]:
            d.text((42, yy), ln, font=fs, fill="#3A362E")
            yy += 24
    # footer
    d.line([(42, H - 72), (W - 42, H - 72)], fill=accent, width=1)
    d.text((42, H - 60), (footer or "")[:46], font=ImageFont.truetype(FONT_R, 14), fill=accent)
    d.text((42, H - 42), "Representative photo · typographic card (not a photo of this place)",
           font=ImageFont.truetype(FONT_R, 11), fill="#5B564B")
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, "WEBP", quality=86, method=4)


def card_record(slug: str, cat: str, title: str, sub: str, kicker_en: str, kicker_ko: str, footer: str,
                extra: dict | None = None) -> dict:
    dest = OUT_IMG / f"{slug}.webp"
    make_card(dest, title, sub, cat, kicker_en, kicker_ko, footer)
    rec = {"src": f"assets/places/{slug}.webp", "kind": "card", "cat": cat, "license": "Typographic card (Ten Flavors)",
           "author": "Ten Flavors", "source_url": "", "credit": "Representative photo · typographic card (not a photo of this place)"}
    if extra:
        rec.update(extra)
    return rec


def photo_record(slug: str, info: dict, match: str, place: dict) -> dict | None:
    dest = OUT_IMG / f"{slug}.webp"
    if not download_webp(info["thumb"], dest):
        return None
    return {"src": f"assets/places/{slug}.webp", "kind": "photo", "license": info["license"], "author": info["author"],
            "source_url": info.get("page", ""), "file": info.get("file", ""), "match": match, "verified_korea": True,
            "place": place["name"], "lat": place.get("lat"), "lon": place.get("lon"),
            "credit": f"{info['author']} · {info['license']} · Wikimedia Commons"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-commons", action="store_true")
    args = ap.parse_args(argv)
    OUT_IMG.mkdir(parents=True, exist_ok=True)
    for f in OUT_IMG.glob("_rep-*.webp"):
        f.unlink()
    old = json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {"places": {}, "villages": {}}
    old_places = old.get("places", {})
    snap = sorted((ROOT / "data" / "snapshot").iterdir())[-1]
    places = json.loads((snap / "places.json").read_text(encoding="utf-8"))
    local = json.loads((snap / "local_places.json").read_text(encoding="utf-8")) if (snap / "local_places.json").exists() else []
    villages = json.loads((snap / "villages.json").read_text(encoding="utf-8"))
    import yaml
    place_meta = yaml.safe_load((ROOT / "config" / "place_meta.yml").read_text(encoding="utf-8"))["places"]

    out_places: dict[str, dict] = {}
    stats = {"kept_audited": 0, "new_photo_wiki": 0, "new_photo_near": 0, "new_photo_osm": 0, "card_genrank": 0, "card_local": 0}

    # 1) GenRank 장소
    for p in places:
        slug = p["slug"]
        if p.get("zone_none") or p.get("kind") == "hub":
            pass
        if slug in AUDITED_OK and old_places.get(slug, {}).get("kind") != "photo" and slug in AUDITED_FILES and not args.no_commons:
            info = commons_info(AUDITED_FILES[slug])
            rec = photo_record(slug, info, "audit-2026-12-31", p) if info else None
            if rec:
                out_places[slug] = rec
                stats["kept_audited"] += 1
                continue
        if slug in AUDITED_OK and old_places.get(slug, {}).get("kind") == "photo":
            rec = dict(old_places[slug])
            rec.update({"kind": "photo", "verified_korea": True, "match": "audit-2026-12-31", "place": p["name"]})
            rec["credit"] = f"{rec.get('author') or 'Wikimedia Commons'} · {rec.get('license','')} · Wikimedia Commons"
            out_places[slug] = rec
            stats["kept_audited"] += 1
            continue
        info = None
        match = ""
        if not args.no_commons and slug not in REJECT:
            info = wiki_photo(p["name"], p.get("lat"), p.get("lon"))
            match = "wiki"
            if info and "K-EMU" in (info.get("file") or ""):
                info = None
            if not info:
                info = commons_near(p["name"], p.get("lat"), p.get("lon"))
                match = "near"
        rec = photo_record(slug, info, match, p) if info else None
        if rec:
            out_places[slug] = rec
            stats["new_photo_wiki" if match == "wiki" else "new_photo_near"] += 1
            continue
        cat = p.get("kind") or place_meta.get(slug, {}).get("kind") or "attraction"
        if cat == "stay":
            cat = "stay"
        ke, kk = CARD_LABEL.get(cat, CARD_LABEL["attraction"])
        rec = card_record(slug, cat, p["name"], p.get("name_en") or "", ke, kk, p.get("sido_ko", "") + ((" · " + p["name_en"]) if p.get("name_en") else ""))
        rec.update({"place": p["name"], "place_match": "none"})
        out_places[slug] = rec
        stats["card_genrank"] += 1

    # 2) Local (OpenStreetMap) 장소
    for p in local:
        slug = p["slug"]
        info = None
        match = ""
        if not args.no_commons and slug not in REJECT:
            wc = (p.get("wikimedia_commons") or "").replace("Category:", "").strip()
            if wc and ":" not in wc:
                info = commons_info(wc); match = "osm-tag"
            if not info and p.get("category") in ("museum", "gallery", "heritage", "attraction", "park", "mall", "zoo", "aquarium", "theme_park"):
                info = commons_near(p["name"], p.get("lat"), p.get("lon"))
                match = "near"
        rec = photo_record(slug, info, match, p) if info else None
        if rec:
            out_places[slug] = rec
            stats["new_photo_osm"] += 1
            continue
        cat = p.get("kind") if p.get("kind") != "food" or p.get("category") != "bar" else "bar"
        if p.get("category") == "bar" or p.get("category") == "pub":
            cat = "bar"
        ke, kk = CARD_LABEL.get(cat, CARD_LABEL["attraction"])
        rec = card_record(slug, cat, p["name"], p.get("name_en") or "", ke, kk,
                          (p.get("district") or p.get("zone_name") or "") + " · OpenStreetMap")
        rec.update({"place": p["name"], "place_match": "none"})
        out_places[slug] = rec
        stats["card_local"] += 1

    # 3) 농어촌 마을 — 한국어 타이포 카드
    out_villages: dict[str, dict] = {}
    for v in villages:
        sub = f"{v.get('sido','')} {v.get('sigungu','')}".strip()
        rec = card_record("v-" + v["id"], "village", v["name"], sub, CARD_LABEL["village"][0], CARD_LABEL["village"][1],
                          (v.get("sido", "") + " " + v.get("sigungu", "")).strip() + " · 공공데이터포털")
        rec["village"] = v["name"]
        out_villages[v["id"]] = rec

    # 4) 다른 장소에 붙은 파일 정리
    keep_files = {Path(r["src"]).name for r in out_places.values()} | {Path(r["src"]).name for r in out_villages.values()}
    for f in OUT_IMG.glob("*.webp"):
        if f.name not in keep_files:
            f.unlink()

    data = {
        "generated": time.strftime("%Y-%m-%d"), "policy": "real Korean place photo or Korean typographic card; no foreign stand-ins",
        "places": out_places, "villages": out_villages, "stats": stats,
    }
    OUT_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False), "total place images", len(out_places), "village cards", len(out_villages))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
