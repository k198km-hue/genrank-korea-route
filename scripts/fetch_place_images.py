#!/usr/bin/env python3
"""장소 썸네일 이미지 수집 — Wikimedia Commons(자유 라이선스) 실제 장소 사진 + 테마 대표 사진.

- 70개 GenRank 장소: 한국어 위키백과 문서 대표 사진이 **같은 장소**일 때만(제목 일치·좌표 ≤5km) 실제 사진으로 쓴다.
  문서가 없거나 다른 곳이면 테마별 대표 사진을 쓰고 화면에 'Representative photo' 로 정직하게 표기한다.
- 농어촌 마을 56곳: 마을 사진은 없으므로 농촌/어촌 대표 사진(무료 라이선스)을 쓴다.
- 모든 파일은 Wikimedia Commons API 의 extmetadata 로 라이선스를 확인한 무료(CC BY·CC BY-SA·CC0·PD)만 받는다.
- 출력: assets/places/*.webp (480×360, 4:3, WebP) · data/place_images.json (출처·저자·라이선스)

실행: python scripts/fetch_place_images.py [--force]
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT_IMG = ROOT / "assets" / "places"
OUT_JSON = ROOT / "data" / "place_images.json"
UA = "TenFlavorsImageFetch/1.0 (https://k198km-hue.github.io/genrank-korea-route)"
FREE_RE = re.compile(r"^(cc[ -]?by|cc0|public domain|pd|kogl\s*type\s*1)", re.I)


def api(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def wiki_summary(name: str) -> dict | None:
    try:
        return api("https://ko.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(name))
    except Exception:
        return None


def commons_file_from_url(url: str) -> str:
    if "/wikipedia/commons/" not in url:
        return ""
    rest = url.split("/wikipedia/commons/", 1)[1].split("?", 1)[0]
    parts = rest.split("/")
    if parts[0] == "thumb":
        if len(parts) < 5:
            return ""
        return urllib.parse.unquote(parts[3])
    if len(parts) < 3:
        return ""
    return urllib.parse.unquote(parts[2])


def commons_info(file_title: str) -> dict | None:
    q = urllib.parse.urlencode({
        "action": "query", "format": "json", "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": "640",
        "titles": "File:" + file_title,
    })
    try:
        d = api("https://commons.wikimedia.org/w/api.php?" + q)
    except Exception:
        return None
    pages = (d.get("query") or {}).get("pages") or {}
    for _, pg in pages.items():
        ii = (pg.get("imageinfo") or [None])[0]
        if not ii:
            continue
        md = ii.get("extmetadata") or {}
        lic = (md.get("LicenseShortName") or {}).get("value", "")
        artist = re.sub(r"<[^>]+>", "", (md.get("Artist") or {}).get("value", ""))
        artist = html.unescape(re.sub(r"\s+", " ", artist)).strip()
        return {
            "license": lic.strip(),
            "artist": artist[:80],
            "thumburl": ii.get("thumburl") or ii.get("url", ""),
            "page": ii.get("descriptionurl", ""),
            "width": ii.get("width"), "height": ii.get("height"),
        }
    return None


def license_ok(lic: str) -> bool:
    if not lic:
        return False
    if re.search(r"\b(nc|nd)\b|-NC|-ND", lic):
        return False
    return bool(FREE_RE.search(lic))


def download_webp(url: str, out: Path) -> bool:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            data = r.read()
    except Exception as e:  # noqa: BLE001
        print("  download fail", e)
        return False
    tmp = out.with_suffix(".tmp.jpg")
    tmp.write_bytes(data)
    try:
        im = Image.open(tmp).convert("RGB")
    except Exception as e:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        print("  image open fail", e)
        return False
    w, h = im.size
    # 가운데 4:3 크롭 → 480×360
    tw = w
    th = int(round(w * 3 / 4))
    if th > h:
        th = h
        tw = int(round(h * 4 / 3))
    left = (w - tw) // 2
    top = (h - th) // 2
    im = im.crop((left, top, left + tw, top + th)).resize((480, 360), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "WEBP", quality=76, method=6)
    tmp.unlink(missing_ok=True)
    return True


def compact(s: str) -> str:
    return re.sub(r"[\s()·\-]+", "", s or "")


def title_matches(name: str, title: str) -> bool:
    a, b = compact(name), compact(title)
    if not a or not b:
        return False
    if a == b:
        return True
    if a.startswith(b) or b.startswith(a):
        return True
    return False


def haversine(lat1, lon1, lat2, lon2):
    import math
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


# 테마 대표 사진 — 위키백과 문서 대표 사진(무료 라이선스 확인 후)
REPS = {
    "food": "비빔밥",
    "stay": "호텔",
    "themepark": "놀이공원",
    "mountain": "등산",
    "heritage": "한옥",
    "experience": "한복",
    "beach": "해수욕장",
    "attraction": "한강",
    "rural": "농촌",
    "fishing": "어촌",
}
KIND_TO_REP = {
    "food": "food", "cafe": "food", "stay": "stay", "themepark": "themepark", "mountain": "mountain",
    "heritage": "heritage", "experience": "experience", "beach": "beach", "island": "beach",
    "attraction": "attraction",
}
# 다른 동명 장소·해외 본사 문서가 잡히는 이름은 실제 사진으로 쓰지 않는다
BLOCK = {"토요코인", "신라스테이", "N서울타워"}


def fetch_photo(name: str, allow_title: str | None = None, coord=None):
    """위키백과 문서 → Commons 파일 정보. 같은 장소일 때만 dict 반환."""
    summary = wiki_summary(allow_title or name)
    if not summary or summary.get("type") != "standard":
        return None
    title = summary.get("title", "")
    if not title_matches(name, title):
        return None
    co = summary.get("coordinates") or {}
    if co.get("lat") is not None and coord and coord[0] is not None:
        if haversine(coord[0], coord[1], co["lat"], co["lon"]) > 8:
            return None
    src = (summary.get("originalimage") or {}).get("source", "")
    if not src:
        return None
    file_title = commons_file_from_url(src)
    if not file_title:
        return None
    info = commons_info(file_title)
    if not info or not license_ok(info["license"]):
        return None
    info["file"] = file_title
    return info


def main():
    force = "--force" in sys.argv
    places = json.loads((ROOT / "data/snapshot/2026-12-27/places.json").read_text(encoding="utf-8"))
    villages = json.loads((ROOT / "data/snapshot/2026-12-27/villages.json").read_text(encoding="utf-8"))
    import yaml
    meta = yaml.safe_load((ROOT / "config" / "place_meta.yml").read_text(encoding="utf-8"))["places"]
    out = {"places": {}, "villages": {}, "reps": {}, "generated": "2026-12-31", "source": "Wikimedia Commons"}

    rep_cache = {}

    def ensure_rep(key: str):
        if key in rep_cache:
            return rep_cache[key]
        article = REPS[key]
        info = fetch_photo(article, allow_title=article, coord=None)
        if not info:
            print("REP FAIL", key, article)
            rep_cache[key] = None
            return None
        rel = f"assets/places/_rep-{key}.webp"
        path = ROOT / rel
        if force or not path.exists():
            ok = download_webp(info["thumburl"], path)
            if not ok:
                rep_cache[key] = None
                return None
        rec = {"src": rel, "kind": "representative", "rep": key, "license": info["license"], "author": info["artist"],
               "source_url": info["page"], "credit": f'{info["artist"] or "Wikimedia Commons"} · {info["license"]}'}
        rep_cache[key] = rec
        out["reps"][key] = rec
        print("REP", key, article, info["license"], info["artist"][:40])
        time.sleep(0.4)
        return rec

    # 1) 장소 70
    for p in places:
        slug = p["slug"]
        kind = meta.get(slug, {}).get("kind")
        if kind == "hub":
            continue
        path = OUT_IMG / f"{slug}.webp"
        rec = None
        if not force and path.exists():
            # 이미 받아 둔 파일은 기록만 다시 만든다
            rec = out["places"].get(slug)
        if rec is None and p["name"] not in BLOCK:
            info = fetch_photo(p["name"], coord=(p.get("lat"), p.get("lon")))
            time.sleep(0.4)
            if info:
                ok = download_webp(info["thumburl"], path) if (force or not path.exists()) else path.exists()
                if ok:
                    rec = {"src": f"assets/places/{slug}.webp", "kind": "photo", "license": info["license"],
                           "author": info["artist"], "source_url": info["page"], "file": info["file"],
                           "credit": f'{info["artist"] or "Wikimedia Commons"} · {info["license"]} · Wikimedia Commons'}
                    print("PHOTO", slug, p["name"], "→", info["file"][:50], info["license"])
        if rec is None:
            key = KIND_TO_REP.get(kind or "", "attraction")
            rep = ensure_rep(key)
            if rep:
                rec = {"src": rep["src"], "kind": "representative", "rep": key, "license": rep["license"],
                       "author": rep["author"], "source_url": rep["source_url"],
                       "credit": f'Representative photo ({key}) · {rep["credit"]}'}
                print("REP-FOR", slug, p["name"], "→", key)
        if rec:
            out["places"][slug] = rec

    # 2) 마을 56 — 어촌 마을은 어촌 대표 사진, 나머지는 농촌 대표 사진
    rural = ensure_rep("rural")
    fishing = ensure_rep("fishing")
    for v in villages:
        key = "fishing" if "어촌" in v["name"] else "rural"
        rep = fishing if key == "fishing" else rural
        if not rep:
            rep = rural or fishing
        if rep:
            out["villages"][v["id"]] = {"src": rep["src"], "kind": "representative", "rep": rep.get("rep", key),
                                        "license": rep["license"], "author": rep["author"], "source_url": rep["source_url"],
                                        "credit": rep["credit"]}

    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    n_photo = sum(1 for r in out["places"].values() if r["kind"] == "photo")
    print(f"places {len(out['places'])} (actual photo {n_photo}, representative {len(out['places']) - n_photo}); "
          f"villages {len(out['villages'])}; reps {len(out['reps'])}")


if __name__ == "__main__":
    main()
