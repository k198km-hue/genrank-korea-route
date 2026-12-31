"""pytest — 스냅샷 무결성·발견 숫자 재계산·산식·정적 SEO 검사.

실행: python -m pytest -q      (dist/ 가 있어야 함: python build.py 먼저)
"""
from __future__ import annotations

import glob
import hashlib
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SNAP_DIR = sorted((ROOT / "data" / "snapshot").iterdir())[-1]

import sys
sys.path.insert(0, str(ROOT))
from pipeline import planner  # noqa: E402


def load(name):
    return json.loads((SNAP_DIR / f"{name}.json").read_text(encoding="utf-8"))


META = load("meta")
THEMES = load("themes")
PLACES = load("places")
QUESTIONS = load("questions")
VILLAGES = load("villages")
FINDINGS = load("findings")
DEFAULT_PCT = None


def default_pct():
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "theme_map.yml").read_text(encoding="utf-8"))
    return {int(k): v for k, v in cfg["default_preset"]["pct"].items()}


# ── 1. 스냅샷 무결성 ─────────────────────────────────────────────
def test_meta_counts_consistent():
    c = META["counts"]
    assert c["themes"] == 10 and c["themes_placeable"] == 8
    assert c["questions"] == len(QUESTIONS)
    assert c["questions"] == c["questions_this_week"] + c["questions_old_week"] + c["questions_zero"]
    assert c["places"] == len(PLACES)
    assert c["villages_featured"] == len(VILLAGES)
    assert META["week_start"] == "2026-12-27" and META["week_label"] == "2026-53"


def test_themes_reference_valid_places():
    ids = {p["id"] for p in PLACES}
    for t in THEMES:
        assert set(t["places"]) <= ids
        assert t["placeable"] == (len(t["places"]) > 0)
        if t["status"] in ("none", "products"):
            assert t["places"] == []
        for q in t["questions"]:
            assert any(x["slug"] == q for x in QUESTIONS)


def test_place_weights_valid():
    for p in PLACES:
        for tid, w in p["w"].items():
            assert 0 < w <= 1.0
            assert int(tid) in p["theme_ids"]
        assert p["genrank_url"].startswith("https://www.genrank.com/ko-kr/e/")
        th = p["theme_hits"]
        for tid in p["theme_ids"]:
            assert th[str(tid)]["answers"] > 0 and th[str(tid)]["of"] > 0


def test_quotes_present_for_almost_all():
    assert sum(1 for p in PLACES if p["quote"]) >= len(PLACES) - 2


def test_question_week_honesty():
    tw = [q for q in QUESTIONS if q["this_week"]]
    old = [q for q in QUESTIONS if not q["this_week"] and q["week_start"]]
    zero = [q for q in QUESTIONS if not q["week_start"] or q["answers"] == 0]
    assert len(tw) == 58 and len(old) == 6 and len(zero) == 3
    assert sum(q["answers"] for q in tw) == FINDINGS["answers_this_week"]
    assert sum(q["answers"] for q in QUESTIONS) == FINDINGS["answers_total"]


# ── 2. 발견 숫자 독립 재계산 (원본 응답에서 직접) ─────────────────
FIG_RE = re.compile(r"\[\d+(?:,\s*\d+)*\]")


def _raw_results():
    res = {}
    for f in glob.glob(str(ROOT / "data" / "raw" / "*.meta.json")):
        m = json.loads(Path(f).read_text(encoding="utf-8"))
        if m["path"] == "/questions/results":
            d = json.loads(Path(f.replace(".meta.json", ".json")).read_text(encoding="utf-8"))
            for r in d["results"]:
                res[r["question"]["slug"]] = r
    return res


def _count(text):
    # URL·도메인을 지운다 (snapshot.py 와 같은 규칙을 독립적으로 다시 쓴 것)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)
    t = re.sub(r"\b(?:[A-Za-z0-9-]+\.)+(?:or\.kr|go\.kr|co\.kr|ac\.kr|kr|com|net|org|io)(?:/\S*)?\b", " ", t)
    t = t.replace("운탄고도 1330", "운탄고도 ")
    return {
        "외국인": len(re.findall("외국인", t)),
        "통역": len(re.findall("통역", t)),
        "영어": len(re.findall("영어", t, re.I)) + len(re.findall("english", t, re.I)),
        "1330": len(re.findall(r"(?<![\d/])1330(?![\d])", t)),
    }


def test_finding_numbers_recomputed_from_raw():
    res = _raw_results()
    week = META["week_start"]
    tw = [q["slug"] for q in QUESTIONS if q["this_week"]]
    assert len(tw) == 58
    n_ans = 0
    hits = {"외국인": 0, "통역": 0, "영어": 0, "1330": 0}
    for s in tw:
        for x in res[s]["responses"]:
            if x.get("status") != "ok" or not (x.get("response_text") or "").strip():
                continue
            n_ans += 1
            c = _count(x["response_text"])
            for k, v in c.items():
                if v > 0:
                    hits[k] += 1
    assert n_ans == 348 == FINDINGS["answers_this_week"]
    assert hits["통역"] == 0 == FINDINGS["terms"]["interpreter"]["answers"]
    assert hits["1330"] == 0 == FINDINGS["terms"]["tourist_help_1330"]["answers"]
    assert hits["영어"] == 2 == FINDINGS["terms"]["english"]["answers"]
    assert hits["외국인"] == 13 == FINDINGS["terms"]["foreigner"]["answers"]
    # '외국인' 13건 중 6건이 '외국인 친구…' 질문
    assert FINDINGS["foreigner_answers_ex_foreign_question"] == 7


def test_raw_fingerprint_stable():
    res = _raw_results()
    # 스냅샷이 기록한 원본 파일 해시가 실제 파일과 같다
    for fname, sha in FINDINGS["raw_file_sha256"].items():
        p = ROOT / "data" / "raw" / fname
        assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == sha
    assert len(res) >= 67


# ── 3. 산식 ────────────────────────────────────────────────────
def build(days, pct, avoid=False):
    return planner.build_course(days, pct, avoid, THEMES, PLACES, default_pct())


def test_default_course():
    c = build(3, default_pct())
    assert sum(c["alloc"].values()) == 9
    assert len(c["itinerary"]) == 3 and all(len(d) == 3 for d in c["itinerary"])
    ids = [x["place_id"] for d in c["itinerary"] for x in d]
    assert len(ids) == len(set(ids)) == 9
    assert c["share"] == "d3-p25.0.15.25.15.10.0.0.0.10-a0"
    # 기본 배분： 7·8·9 테마(0%)는 나오지 않는다
    tids = {x["theme_id"] for d in c["itinerary"] for x in d}
    assert tids <= {1, 3, 4, 5, 6, 10}


def test_theme_only_and_round_robin():
    pct = {4: 100}
    c = build(2, pct)
    assert all(x["theme_id"] == 4 for d in c["itinerary"] for x in d)
    assert c["alloc"]["4"] == 6


def test_pct_normalization_when_sum_not_100():
    a = build(3, {1: 50, 4: 50})
    b = build(3, {1: 100, 4: 100})
    assert a["itinerary"] == b["itinerary"]


def test_zero_pct_falls_back_to_default():
    z = build(3, {i: 0 for i in range(1, 11)})
    d = build(3, default_pct())
    assert z["itinerary"] == d["itinerary"]


def test_days_limits_and_no_duplicates():
    c = build(14, default_pct())
    stops = [x["place_id"] for d in c["itinerary"] for x in d]
    assert len(stops) == 42 == len(set(stops))
    assert len(c["itinerary"]) == 14
    c1 = build(1, default_pct())
    assert len(c1["itinerary"]) == 1 and len(c1["itinerary"][0]) == 3


def test_avoid_unanimous():
    c = build(3, default_pct(), avoid=True)
    ids = [x["place_id"] for d in c["itinerary"] for x in d]
    by_id = {p["id"]: p for p in PLACES}
    assert len(ids) == 9 and len(set(ids)) == 9
    assert all(not by_id[i]["unanimous"] for i in ids)
    plain = [x["place_id"] for d in build(3, default_pct())["itinerary"] for x in d]
    assert ids != plain  # 만장일치를 뺐으므로 다른 코스가 나와야 한다


def test_unanimous_definition():
    # 만장일치 = 한 질문에서 6개 중 5개 이상이 답으로 꼽음
    for p in PLACES:
        if p["unanimous"]:
            top = max(p["hits"], key=lambda h: h["answers"])
            assert top["answers"] >= 5 and top["of"] >= 5


# ── 4. 정적 사이트 SEO·보안 ────────────────────────────────────
def _pages():
    return sorted(DIST.rglob("*.html"))


def test_dist_exists_and_page_kinds():
    pages = _pages()
    assert len(pages) >= 300
    kinds = {}
    for p in pages:
        rel = p.relative_to(DIST).parts
        k = rel[0] if len(rel) > 1 else "root"
        if k == "en":
            k = "en/" + (rel[1] if len(rel) > 2 else "home")
        kinds[k] = kinds.get(k, 0) + 1
    assert kinds.get("theme") == 10 and kinds.get("place") == 70
    assert kinds.get("question") == 67 and kinds.get("category") == 17
    assert kinds.get("course") == 8 and kinds.get("call") == 87 and kinds.get("finding") == 1
    assert kinds.get("en/place") == 70 and kinds.get("en/theme") == 10


def test_every_page_has_meta_and_unique_titles():
    titles, descs = [], []
    for p in _pages():
        html = p.read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        d = re.search(r'<meta name="description" content="(.*?)">', html)
        assert m and m.group(1).strip(), p
        assert d and d.group(1).strip(), p
        assert '<link rel="canonical" href="https://k198km-hue.github.io/genrank-korea-route/' in html, p
        assert 'property="og:image" content="https://k198km-hue.github.io/genrank-korea-route/' in html, p
        if p.name != "404.html":
            assert 'name="robots" content="index, follow"' in html, p
        titles.append(m.group(1).strip())
        descs.append(d.group(1).strip())
    dup_t = len(titles) - len(set(titles))
    dup_d = len(descs) - len(set(descs))
    assert dup_t == 0, f"중복 title {dup_t}건"
    assert dup_d == 0, f"중복 description {dup_d}건"


def test_no_api_key_or_placeholder_in_dist():
    for p in DIST.rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css", ".json", ".xml", ".txt"):
            t = p.read_text(encoding="utf-8", errors="ignore")
            assert "grk_" not in t, p
            assert "{{" not in t and "{%" not in t, p
            assert "built-in method" not in t, p
            assert "GENRANK_API_KEY" not in t, p


def test_sitemap_robots_and_meta_tsv():
    sm = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>(.*?)</loc>", sm)
    rows = (ROOT / "docs" / "page-meta.tsv").read_text(encoding="utf-8").strip().split("\n")
    assert len(rows) - 1 == len(locs) >= 300
    # 모든 sitemap URL 이 실제 파일로 있다
    for loc in locs:
        path = loc.replace("https://k198km-hue.github.io/genrank-korea-route", "").strip("/")
        f = DIST / path / "index.html" if path else DIST / "index.html"
        assert f.exists(), loc
    rb = (DIST / "robots.txt").read_text(encoding="utf-8")
    assert "Allow: /" in rb and "Sitemap:" in rb
    assert (DIST / "404.html").exists()


def test_assets_budget():
    a = DIST / "assets"
    assert (a / "hero.webm").stat().st_size <= 1_200_000
    assert (a / "hero.mp4").stat().st_size <= 1_800_000
    assert (a / "hero-480.webm").stat().st_size <= 350_000
    assert (a / "hero-480.mp4").stat().st_size <= 500_000
    assert (a / "hero-poster.webp").stat().st_size <= 110_000
    assert (a / "hero-poster-480.webp").stat().st_size <= 40_000
    assert (a / "og-hero.jpg").stat().st_size <= 150_000
    # JS 예산: 앱+산식 합쳐 gzip 60KB 이내
    import gzip
    js = (a / "app.js").read_bytes() + (a / "planner.js").read_bytes()
    assert len(gzip.compress(js)) <= 60_000


def test_home_contains_first_screen_default_course():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    # 첫 화면(무입력) 기본 코스가 HTML 안에 그대로 있다(SSR)
    assert "hero-summary" in html and "국립중앙박물관" in html
    assert 'id="hero-video"' in html and 'poster="assets/hero-poster.webp"' in html
    assert html.count('data-theme="') >= 10
    # 10개 테마 슬라이더
    assert len(re.findall(r'id="pct-\d+"', html)) == 10
    # 영상에 src 를 미리 넣지 않는다(preload none, JS 가 첫 페인트 뒤 주입)
    v = re.search(r"<video[^>]*>", html).group(0)
    assert "src=" not in v and 'preload="none"' in v
    # 폰트 프리로드
    assert "pretendard-400.woff2" in html


def test_call_pages_have_real_phone_and_1330():
    v = VILLAGES[0]
    html = (DIST / "call" / v["id"] / "index.html").read_text(encoding="utf-8")
    assert f'href="tel:{v["phone_tel"]}"' in html
    assert 'href="tel:1330"' in html and 'href="tel:+8221330"' in html
    assert "speechSynthesis" in (DIST / "assets" / "app.js").read_text(encoding="utf-8")
    home = (DIST / "index.html").read_text(encoding="utf-8")
    assert f'href="tel:{VILLAGES[0]["phone_tel"]}"' in home
    assert 'href="tel:1330"' in home


def test_finding_page_states_numbers():
    html = (DIST / "finding" / "index.html").read_text(encoding="utf-8")
    assert "348" in html and "0" in html and "13" in html
    # 재현 명령·해시
    assert "raw_fingerprint_sha256" in html
    assert FINDINGS["raw_fingerprint_sha256"][:16] in html


def test_no_fake_social_proof():
    for p in _pages():
        t = p.read_text(encoding="utf-8")
        assert re.search(r"\d+명이?\s*좋아요", t) is None, p
        assert "좋아요한 사람" not in t or "서버가 아니라" in t or "N명" in t


def test_fonts_present_in_dist():
    f = DIST / "assets" / "fonts"
    for n in ("pretendard-400.woff2", "pretendard-700.woff2"):
        assert (f / n).stat().st_size > 20_000, n


def test_internal_links_and_assets_exist():
    """dist 안 모든 상대 링크(쪽·자산)가 실제 파일을 가리킨다."""
    from urllib.parse import unquote
    missing = []
    for p in _pages():
        html = p.read_text(encoding="utf-8")
        for m in re.finditer(r'(?:href|src)="([^"]+)"', html):
            href = m.group(1)
            if href.startswith(("http", "tel:", "mailto:", "#", "data:")):
                continue
            target = href.split("#")[0].split("?")[0]
            if not target:
                continue
            if target.startswith("/genrank-korea-route/"):  # 404.html 의 사이트 루트 절대경로
                f = DIST / unquote(target[len("/genrank-korea-route/"):])
                if f.is_dir() or str(f).endswith("/"):
                    f = f / "index.html"
                if not f.exists():
                    missing.append(f"{p.relative_to(DIST)} -> {href}")
                continue
            if target.startswith("/"):
                missing.append(f"{p.relative_to(DIST)} -> ABS {href}")
                continue
            f = (p.parent / unquote(target)).resolve()
            if f.is_dir():
                f = f / "index.html"
            if not f.exists():
                missing.append(f"{p.relative_to(DIST)} -> {href}")
    assert not missing, missing[:6]


def test_video_poster_and_og_present():
    for n in ("hero.webm", "hero.mp4", "hero-480.webm", "hero-480.mp4", "hero-poster.webp", "hero-poster-480.webp", "og-hero.jpg", "app.js", "planner.js", "style.css"):
        assert (DIST / "assets" / n).exists(), n
    assert len(list((DIST / "og").glob("*.jpg"))) >= 340
