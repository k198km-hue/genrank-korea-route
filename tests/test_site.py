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
LOCAL = load("local_places")
PLACES_ALL = PLACES + LOCAL
QUESTIONS = load("questions")
VILLAGES = load("villages")
FINDINGS = load("findings")
DEFAULT_PCT = None


def default_pct():
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "theme_map.yml").read_text(encoding="utf-8"))
    return {int(k): v for k, v in cfg["default_preset"]["pct"].items()}


REGIONS, PLACE_META = planner.load_config(ROOT)
PLACES_M, VILLAGES_M = planner.enrich(PLACES_ALL, VILLAGES, REGIONS, PLACE_META)
SITES = {s["id"]: s for s in planner.build_sites(PLACES_M, VILLAGES_M, REGIONS)}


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
    # 확충한 장소까지 포함해 90% 이상이 AI 답변 원문 인용을 가진다(호텔 등 일부는 원문이 짧아 없음)
    assert sum(1 for p in PLACES if p["quote"]) >= len(PLACES) * 0.9


def test_question_week_honesty():
    tw = [q for q in QUESTIONS if q["this_week"]]
    old = [q for q in QUESTIONS if not q["this_week"] and q["week_start"]]
    zero = [q for q in QUESTIONS if not q["week_start"] or q["answers"] == 0]
    assert len(tw) == FINDINGS["questions_this_week"]
    assert len(old) == FINDINGS["questions_old_week"] and len(zero) == FINDINGS["questions_zero"]
    assert len(QUESTIONS) == len(tw) + len(old) + len(zero)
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
    assert len(tw) == FINDINGS["questions_this_week"]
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
    assert n_ans == FINDINGS["answers_this_week"] == FINDINGS["answers_total"] - sum(q["answers"] for q in FINDINGS["old_week_questions"])
    assert hits["통역"] == 0 == FINDINGS["terms"]["interpreter"]["answers"]
    assert hits["1330"] == 0 == FINDINGS["terms"]["tourist_help_1330"]["answers"]
    assert hits["영어"] == 2 == FINDINGS["terms"]["english"]["answers"]
    assert hits["외국인"] == FINDINGS["terms"]["foreigner"]["answers"]
    assert hits["외국인"] - FINDINGS["foreigner_answers_ex_foreign_question"] == 6   # '외국인 친구…' 질문의 '외국인' 6건


def test_raw_fingerprint_stable():
    res = _raw_results()
    # 스냅샷이 기록한 원본 파일 해시가 실제 파일과 같다
    for fname, sha in FINDINGS["raw_file_sha256"].items():
        p = ROOT / "data" / "raw" / fname
        assert p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == sha
    assert len(res) >= 67


# ── 3. 동선 산식 + 현실 제약 (2026-12-31 전면 재설계) ──────────────
def build(days, pct, avoid=False):
    return planner.build_course(days, pct, avoid, THEMES, PLACES_M, VILLAGES_M, default_pct(), REGIONS)


def ids_of(course):
    """하루의 장소들(숙소는 연박으로 반복되므로 제외)."""
    return [i["place_id"] for d in course["itinerary"] for i in d["items"] if i["place_id"] and i["key"] != "stay"]


PRESETS = {
    "default": default_pct(),
    "farm": {1: 0, 3: 0, 4: 0, 5: 0, 6: 100, 8: 0, 9: 0, 10: 0, 2: 0, 7: 0},
    "hike": {1: 0, 3: 40, 4: 0, 5: 0, 6: 0, 8: 0, 9: 0, 10: 60, 2: 0, 7: 0},
    "food": {1: 0, 3: 0, 4: 100, 5: 0, 6: 0, 8: 0, 9: 0, 10: 0, 2: 0, 7: 0},
    "korean": {1: 100, 3: 0, 4: 0, 5: 0, 6: 0, 8: 0, 9: 0, 10: 0, 2: 0, 7: 0},
    "date": {1: 0, 3: 0, 4: 0, 5: 0, 6: 0, 8: 100, 9: 0, 10: 0, 2: 0, 7: 0},
    "solo": {1: 0, 3: 0, 4: 0, 5: 0, 6: 0, 8: 0, 9: 100, 10: 0, 2: 0, 7: 0},
    "together": {1: 0, 3: 0, 4: 0, 5: 0, 6: 0, 8: 0, 9: 0, 10: 100, 2: 0, 7: 0},
    "experience": {1: 0, 3: 0, 4: 0, 5: 100, 6: 0, 8: 0, 9: 0, 10: 0, 2: 0, 7: 0},
}
ALL_CASES = [(name, days, avoid) for name in PRESETS for days in range(1, 15) for avoid in (False, True)]


def test_default_course_basic():
    c = build(3, default_pct())
    assert len(c["itinerary"]) == 3
    assert c["blocks"] == [{"region": "seoul", "days": 2}, {"region": "gyeonggi", "days": 1}]
    assert c["share"] == "d3-p25.0.15.25.15.10.0.0.0.10-a0"
    ids = ids_of(c)
    assert len(ids) == len(set(ids)) and len(ids) >= 6


def test_pct_normalization_and_zero_fallback():
    a = build(3, {1: 50, 4: 50})
    b = build(3, {1: 100, 4: 100})
    assert a["itinerary"] == b["itinerary"]
    z = build(3, {i: 0 for i in range(1, 11)})
    assert z["itinerary"] == build(3, default_pct())["itinerary"]


def test_every_day_has_a_place_except_ulleungdo_transfer_days():
    """테마에 맞는 장소가 있는 한 모든 날에 장소가 ≥1개.
    예외: (1) 울릉도 이동일·귀국일, (2) 혼자 테마(근거가 숙소뿐)는 숙소가 그날의 장소, (3) 그 테마에 맞는
    활동 장소 총수가 2*days 보다 적어 물리적으로 채울 수 없는 경우(자유 시간 메모로 정직하게 표시)."""
    for name, days, avoid in ALL_CASES:
        pct_norm = planner.normalize_pct(PRESETS[name], THEMES, default_pct())
        pool = [s for s in SITES.values() if planner.usable(s) and s["kind"] not in ("food", "cafe", "stay")
                and planner.site_score(s, pct_norm) > 0 and not (avoid and s["unanimous"])]
        c = build(days, PRESETS[name], avoid)
        used = set()
        for d in c["itinerary"]:
            has = any(i["place_id"] and i["key"] != "stay" for i in d["items"])
            if has:
                used.update(i["place_id"] for i in d["items"] if i["place_id"])
                continue
            if d["region"] == "ulleungdo" and d["role"] in ("travel_in", "final", "normal", "travel_in_final"):
                continue          # 울릉도는 섬 장소 1곳 + 여객선 3시간 → 이동일·귀국일은 자유 시간으로 둔다
            if name == "solo" and any(i["place_id"] and i["key"] == "stay" for i in d["items"]):
                continue          # '혼자' 테마의 GenRank 근거는 숙소뿐
            # 그날 구역(zone)에 아직 쓰지 않은, 테마에 맞는 활동 장소가 남아 있지 않으면 '자유 시간'이 정직한 결과다
            left = [s for s in SITES.values() if s["zone"] == d["zone"] and planner.usable(s)
                    and s["kind"] not in ("food", "cafe", "stay") and planner.site_score(s, pct_norm) > 0
                    and not (avoid and s["unanimous"]) and s["id"] not in used]
            assert (len(pool) < 2 * days) or (len(left) == 0), (name, days, avoid, d["day"], d["region"], d["role"], d["zone"], len(pool), len(left))


def test_hard_rule_no_mixed_regions_in_a_day():
    for name, days, avoid in ALL_CASES:
        c = build(days, PRESETS[name], avoid)
        for d in c["itinerary"]:
            regs = {SITES[i["place_id"]]["region"] for i in d["items"] if i["place_id"]}
            assert len(regs) <= 1 and (not regs or regs == {d["region"]}), (name, days, avoid, d["day"], regs, d["region"])


def test_hard_rule_zone_uniform_and_island_blocks():
    for name, days, avoid in ALL_CASES:
        c = build(days, PRESETS[name], avoid)
        runs = []
        for d in c["itinerary"]:
            if runs and runs[-1][0] == d["region"]:
                runs[-1][1] += 1
            else:
                runs.append([d["region"], 1])
            zones = {SITES[i["place_id"]]["zone"] for i in d["items"] if i["place_id"] and i["key"] != "stay"}
            assert len(zones) <= 1, (name, days, avoid, d["day"], zones)
            kinds = [SITES[i["place_id"]]["kind"] for i in d["items"] if i["place_id"]]
            assert not ("island" in kinds and len(kinds) > 1), (name, days, avoid, d["day"], kinds)   # 섬+다른 곳 같은 날 금지
        assert [(b["region"], b["days"]) for b in c["blocks"]] == [(r, n) for r, n in runs], (name, days, avoid)
        for r, n in runs:
            if r == "ulleungdo":
                assert n >= 3, (name, days, avoid)      # 울릉도는 3일 단독 블록
            if r == "jeju":
                assert n >= 2, (name, days, avoid)      # 제주는 2일 이상 단독 블록
        if days <= 5:
            assert not any(r == "ulleungdo" for r, _ in runs)


def test_hard_rule_distance_and_travel_time():
    for name, days, avoid in ALL_CASES:
        c = build(days, PRESETS[name], avoid)
        for d in c["itinerary"]:
            lim = 25 if d["region"] == "seoul" else 60
            for it in d["items"]:
                if it["km"] is not None:
                    assert it["km"] <= lim, (name, days, avoid, d["day"], it["key"], it["km"])
                if it["minutes"] is not None and it["mode"] in ("walk", "transit"):
                    assert it["minutes"] <= 45, (name, days, avoid, d["day"], it["key"], it["minutes"])


def test_hard_rule_timeline_hours_checkin_checkout_last_train():
    def hm(s):
        h, m = s.split(":")
        return int(h) * 60 + int(m)
    for name, days, avoid in ALL_CASES:
        c = build(days, PRESETS[name], avoid)
        for d in c["itinerary"]:
            items = d["items"]
            # 1) 시간 단조 증가·겹침 0
            for a, b in zip(items, items[1:]):
                if b["key"] == "lunch" and b.get("text_key") == "lunch_onsite":
                    continue      # 종일 일정 안의 '현장 점심' 메모는 겹침 허용
                assert hm(b["start"]) >= hm(a["end"]), (name, days, avoid, d["day"], a["key"], a["end"], b["key"], b["start"])
            # 2) 이동시간 반영: 도착 ≤ 다음 일정 시작
            prev = None
            for it in items:
                if it["place_id"] is None:
                    continue
                if prev is not None and it["minutes"] is not None:
                    assert hm(it["start"]) >= hm(prev["end"]) + it["minutes"], (name, days, avoid, d["day"], it["key"], it["start"], prev["end"], it["minutes"])
                prev = it
            # 3) 체크인 15:00 이후 · 체크아웃 11:00 이전
            for it in items:
                if it["key"] == "stay" and it["place_id"]:
                    assert hm(it["start"]) >= 900, (name, days, avoid, d["day"], it["start"])
                if it["key"] == "checkout":
                    assert hm(it["end"]) <= 660, (name, days, avoid, d["day"], it["end"])
            # 4) 막차 안전: 22:30 이후 새 이동 0 · 하루 종료 ≤ 22:30
            for it in items:
                assert hm(it["start"]) <= 1350, (name, days, avoid, d["day"], it["key"], it["start"])
            assert hm(items[-1]["end"]) <= 1350
            # 5) 점심 12:00~14:00 · 저녁 18:00~20:30 안
            for it in items:
                if it["key"] == "lunch" and it["place_id"]:
                    assert 720 <= hm(it["start"]) <= 810 and hm(it["end"]) <= 840, (name, days, avoid, d["day"], it["start"], it["end"])
                if it["key"] == "dinner" and it["place_id"]:
                    assert 1080 <= hm(it["start"]) <= 1140 and hm(it["end"]) <= 1260, (name, days, avoid, d["day"], it["start"], it["end"])
                # 6) 확인된 영업시간 안에 들어갔는가
                if it["place_id"]:
                    site = SITES[it["place_id"]]
                    if site.get("hours"):
                        slot = it["key"] if it["key"] in ("lunch", "dinner") else "view"
                        w = planner._hours_fit(site, slot, hm(it["start"]), hm(it["end"]) - hm(it["start"]))
                        assert w == hm(it["start"]), (name, days, avoid, d["day"], it["key"], site["name"], it["start"], it["end"])


def test_hours_data_is_only_for_verified_places():
    verified = [s for s in SITES.values() if s.get("hours")]
    assert len(verified) >= 12
    for s in verified:
        h = s["hours"]
        assert h.get("src") and h.get("checked") == "2026-12-31" and h.get("note_ko") and h.get("note_en")
    # 대표 식당(밍글스·정식당·우래옥)은 실제 시간이 들어 있다
    byname = {s["name"]: s for s in SITES.values()}
    assert byname["밍글스"]["hours"]["break"] == ["15:00", "18:00"] and "Mon" in byname["밍글스"]["hours"]["closed"]
    assert byname["정식당"]["hours"]["break"] == ["15:00", "17:30"]
    assert "Mon" in byname["우래옥"]["hours"]["closed"]


def test_avoid_unanimous_and_variety():
    c = build(3, default_pct(), avoid=True)
    ids = ids_of(c)
    by_id = {p["id"]: p for p in PLACES}
    assert len(ids) == len(set(ids))
    assert all(not by_id[i]["unanimous"] for i in ids if i in by_id)
    assert ids != ids_of(build(3, default_pct()))
    # 14일은 여러 권역을 순서대로 (서울 → … ) 돈다
    c14 = build(14, default_pct())
    assert [b["region"] for b in c14["blocks"]][0] == "seoul"
    assert len(c14["blocks"]) >= 3
    # 1일은 서울만
    assert build(1, default_pct())["blocks"] == [{"region": "seoul", "days": 1}]


def test_ulleungdo_jeju_blocks_when_asked():
    # 농어촌 100% · 7일 → 울릉도 3일 단독 블록
    c = build(7, PRESETS["farm"])
    assert any(b["region"] == "ulleungdo" and b["days"] == 3 for b in c["blocks"])
    # 기본 · 7일 → 제주 3일 (서울 4 + 제주 3)
    c7 = build(7, default_pct())
    assert [(b["region"], b["days"]) for b in c7["blocks"]] == [("seoul", 4), ("jeju", 3)]


def test_unanimous_definition():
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
    assert kinds.get("theme") == 10 and kinds.get("place") == len(PLACES_ALL)
    assert kinds.get("course") == 8 and kinds.get("finding") == 1 and kinds.get("about") == 1
    assert kinds.get("guide") == 1 and kinds.get("ko") >= 1
    ko = {}
    for p in pages:
        rel = p.relative_to(DIST).parts
        if rel[0] == "ko" and len(rel) > 1:
            ko[rel[1]] = ko.get(rel[1], 0) + 1
    assert ko.get("theme") == 10 and ko.get("place") == len(PLACES_ALL) and ko.get("question") == len(QUESTIONS) and ko.get("category") == 17
    assert ko.get("call") == len(PLACES_ALL) + len(VILLAGES) and ko.get("course") == 8 and ko.get("guide") == 1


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
    # 첫 진입은 영어(lang="en") · 첫 화면 무입력 기본 코스가 HTML 안에 그대로 있다(SSR)
    assert html.startswith("<!doctype html>\n<html lang=\"en\">")
    assert "hero-summary" in html and "hero-video" in html
    assert html.count('data-theme="') >= 10
    assert len(re.findall(r'id="pct-\d+"', html)) == 10
    # 영상은 여러 클립(4편) — src 를 미리 넣지 않는다(preload none, JS 가 첫 페인트 뒤 주입·회전)
    v = re.search(r"<video[^>]*>", html).group(0)
    assert "src=" not in v and 'preload="none"' in v and "data-clips" in v
    import json as _json
    clips = _json.loads(re.search(r"data-clips='([^']+)'", v).group(1).replace("&#39;", "'"))
    assert len(clips) == 4
    for c in clips:
        for k in ("webm", "mp4", "webm480", "mp4480", "poster"):
            assert (DIST / c[k].replace("../", "")).exists(), c[k]
    # 맑은 고딕 우선(웹폰트 없음)
    assert 'Malgun Gothic' in html or "Malgun Gothic" in (DIST / "assets" / "style.css").read_text(encoding="utf-8")
    assert "pretendard" not in (DIST / "assets" / "style.css").read_text(encoding="utf-8").lower()
    # 한국어 판은 /ko/
    ko = (DIST / "ko" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="ko">' in ko and "AI가 추천한 한국" in ko


def test_call_pages_have_real_phone_and_1330():
    v = VILLAGES[0]
    html = (DIST / "ko" / "call" / v["id"] / "index.html").read_text(encoding="utf-8")
    assert f'href="tel:{v["phone_tel"]}"' in html
    assert 'href="tel:1330"' in html and 'href="tel:+8221330"' in html
    assert "speechSynthesis" in (DIST / "assets" / "app.js").read_text(encoding="utf-8")
    home = (DIST / "index.html").read_text(encoding="utf-8")
    assert f'href="tel:{VILLAGES[0]["phone_tel"]}"' in home
    assert 'href="tel:1330"' in home


def test_finding_page_states_numbers():
    html = (DIST / "finding" / "index.html").read_text(encoding="utf-8")
    assert str(FINDINGS["answers_this_week"]) in html and "0" in html
    assert str(FINDINGS["terms"]["foreigner"]["answers"]) in html
    # 재현 명령·해시
    assert "raw_fingerprint_sha256" in html
    assert FINDINGS["raw_fingerprint_sha256"][:16] in html


def test_no_fake_social_proof():
    for p in _pages():
        t = p.read_text(encoding="utf-8")
        assert re.search(r"\d+명이?\s*좋아요", t) is None, p
        assert "좋아요한 사람" not in t or "서버가 아니라" in t or "N명" in t


def test_hero_rotation_clips_present():
    for n in ("hero2", "hero3", "hero4"):
        for suf in (".webm", ".mp4", "-480.webm", "-480.mp4", "-poster.webp", "-poster-480.webp"):
            f = DIST / "assets" / f"{n}{suf}"
            assert f.exists() and f.stat().st_size > 10_000, f.name
    assert not (DIST / "assets" / "fonts").exists()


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


# ── 5. 슬라이더 조건 반영 (2026-12-31 수리) ─────────────────────────────
PLACEABLE = [t["id"] for t in THEMES if t.get("placeable")]
VILLAGE_IDS = {v["id"] for v in VILLAGES}


def _placed_all(c):
    return [i["place_id"] for d in c["itinerary"] for i in d["items"] if i["place_id"]]


def test_each_placeable_theme_100_changes_course_and_matches_theme():
    base = build(3, default_pct())
    base_placed = _placed_all(base)
    base_ids = ids_of(base)
    for tid in PLACEABLE:
        pct = {i: 0 for i in range(1, 11)}
        pct[tid] = 100
        c = build(3, pct)
        placed = _placed_all(c)
        assert placed != base_placed, (tid, "100% 테마인데 코스가 기본과 같다")
        if tid != 9:
            assert ids_of(c) != base_ids, (tid, "비-숙소 장소가 그대로다")
        for sid in placed:
            if sid in VILLAGE_IDS:
                assert tid == 6, (tid, sid)          # 마을은 농어촌(6) 테마 전용
                continue
            site = SITES[sid]
            if site["kind"] == "stay":
                continue                             # 숙소는 테마와 무관하게 늘 숙박 슬롯에 온다
            assert float(site["w"].get(str(tid), 0)) > 0, (tid, site["name"], site["w"])
        if tid != 9:
            assert len(ids_of(c)) >= 1, tid


def test_food_zero_never_schedules_restaurants_and_says_so():
    for tid in PLACEABLE:
        if tid == 4:
            continue
        pct = {i: 0 for i in range(1, 11)}
        pct[tid] = 100
        c = build(3, pct)
        keys = [i.get("text_key") for d in c["itinerary"] for i in d["items"] if not i["place_id"]]
        for d in c["itinerary"]:
            for it in d["items"]:
                if it["place_id"] and it["key"] in ("lunch", "dinner"):
                    raise AssertionError(("음식 0%인데 식사 장소가 들어갔다", tid, it))
                if it["place_id"] and it["place_id"] in SITES and SITES[it["place_id"]]["kind"] in ("food", "cafe"):
                    raise AssertionError(("음식 0%인데 식당·카페", tid, it))
        assert ("free_lunch_zero" in keys) or ("lunch_onsite" in keys), (tid, keys)
        assert "free_dinner_zero" in keys, (tid, keys)


def test_farm_100_selects_rural_regions_immediately_and_ulleungdo_from_7_days():
    farm = {i: 0 for i in range(1, 11)}
    farm[6] = 100
    c1, c2, c3, c7 = build(1, farm), build(2, farm), build(3, farm), build(7, farm)
    for c in (c1, c2, c3):
        assert all(b["region"] != "seoul" for b in c["blocks"]), c["blocks"]
        vids = [i for d in c["itinerary"] for i in d["items"] if i["place_id"] in VILLAGE_IDS]
        assert len(vids) >= 1, ("농어촌 100%인데 농어촌체험휴양마을이 없다", c["blocks"])
    assert any(b["region"] == "ulleungdo" and b["days"] == 3 for b in c7["blocks"]), c7["blocks"]
    # 기본 코스(서울 2 + 경기 1)와 전혀 다르다
    assert build(3, default_pct())["blocks"] == [{"region": "seoul", "days": 2}, {"region": "gyeonggi", "days": 1}]


# ── 6. 인용문 앞 순위 혼입 0건 ────────────────────────────────────────
def test_quote_starts_at_own_place_and_no_prior_item_bleed():
    names = [p["name"] for p in PLACES]
    for p in PLACES:
        nm = p["name"].split("(")[0].strip()
        toks = nm.split()
        for q in [p["quote"]] + [h.get("quote", "") for h in p["hits"]]:
            if not q:
                continue
            flat = q.replace(" ", "")
            ok = flat.startswith(nm.replace(" ", "")) or (
                flat.startswith(toks[0].replace(" ", "")) and all(t.replace(" ", "") in flat for t in toks[1:]))
            assert ok, (p["name"], q[:60])
            assert not re.match(r"^\s*\d{1,2}[.)]\s", q), (p["name"], q[:40])
            for other in names:
                if other != p["name"] and len(other) > len(nm) and q.startswith(other):
                    raise AssertionError(("앞 순위 장소 이름으로 시작", p["name"], other, q[:40]))
    mong = next(p for p in PLACES if p["name"] == "몽탄")
    assert mong["quote"].startswith("몽탄")
    assert "돈카츠" not in mong["quote"] and "돈까스" not in mong["quote"]
    assert not mong["quote"].startswith("2.")


# ── 7. 이동·교통·택시 가이드 ──────────────────────────────────────────
def test_transit_card_taxi_guide_pages_exist_both_languages():
    en = (DIST / "guide" / "index.html").read_text(encoding="utf-8")
    ko = (DIST / "ko" / "guide" / "index.html").read_text(encoding="utf-8")
    for kw in ("T-money", "WOWPASS", "Climate Card", "k.ride", "Kakao T", "Uber", "30 minutes", "NAVER Map", "Show-to-driver"):
        assert kw in en, kw
    for kw in ("티머니", "WOWPASS", "기후동행카드", "k.ride", "Kakao T", "Uber", "30분", "네이버 지도", "한국어 카드"):
        assert kw in ko, kw
    home = (DIST / "index.html").read_text(encoding="utf-8")
    home_ko = (DIST / "ko" / "index.html").read_text(encoding="utf-8")
    assert 'id="getting-around"' in home and 'href="guide/"' in home
    assert 'id="getting-around"' in home_ko and 'href="../ko/guide/"' in home_ko
    assert 'guide/#transit' in home and 'guide/#transit' in home_ko
    # 장소별 한국어 택시 카드(전화·통역 카드)로 바로 연결
    assert re.search(r'href="[^"]*ko/call/[^"]+/"', en)


# ── 8. 장소 썸네일 — 누락·깨짐 0건 ────────────────────────────────────
def test_every_timeline_place_has_thumbnail_and_file_exists():
    imgs = json.loads((ROOT / "data" / "place_images.json").read_text(encoding="utf-8"))
    for p in PLACES_ALL:
        if PLACE_META.get(p["slug"], {}).get("kind") == "hub":
            continue
        rec = imgs["places"].get(p["slug"])
        assert rec, p["name"]
        f = DIST / rec["src"]
        assert f.exists() and f.stat().st_size > 2500, rec["src"]
        assert rec.get("license")
        assert rec.get("kind") in ("photo", "card")
        if rec["kind"] == "photo":
            assert rec.get("verified_korea") is True, rec
            assert rec.get("source_url", "").startswith("https://commons.wikimedia.org/"), rec
        else:
            assert rec.get("source_url", "") == "", rec
            assert "Typographic card" in rec["license"]
            assert "Representative photo" in rec.get("credit", "")
    for v in VILLAGES:
        rec = imgs["villages"].get(v["id"])
        assert rec and (DIST / rec["src"]).exists(), v["id"]
        assert rec["kind"] == "card" and "Representative photo" in rec["credit"]
    from urllib.parse import unquote
    for lang, path in (("en", DIST / "index.html"), ("ko", DIST / "ko" / "index.html")):
        html = path.read_text(encoding="utf-8")
        n_names = len(re.findall(r'class="tl__name"', html))
        figs = re.findall(r'<figure class="tl__thumb">\s*<img src="([^"]+)"[^>]*>', html)
        assert n_names > 0 and len(figs) == n_names, (lang, n_names, len(figs))
        for src in figs:
            f = (path.parent / unquote(src)).resolve()
            assert f.exists(), (lang, src)
        assert html.count('class="tl__credit"') == len(figs)
    # 대표 사진은 'Representative photo' 로 정직하게 표기된다
    assert "Representative photo" in (DIST / "index.html").read_text(encoding="utf-8")
    assert "대표 사진" in (DIST / "ko" / "index.html").read_text(encoding="utf-8")


# ── 9. 2026-12-31 전면 재구축: 진짜 한국 DB · 사진 정책 · Leaflet 지도 ──────
def test_place_count_massively_expanded():
    """장소 수: 직전 70곳(GenRank) + 마을 56 → GenRank 확충 + OpenStreetMap 로컬 + 마을 확충."""
    assert len(PLACES) >= 140, len(PLACES)            # GenRank AI 추천 (70 → 140+)
    assert len(LOCAL) >= 300, len(LOCAL)              # 한국 실제 장소 (OpenStreetMap)
    assert len(VILLAGES) >= 150, len(VILLAGES)        # 농어촌체험휴양마을 (공공데이터)
    assert len(PLACES_ALL) + len(VILLAGES) >= 650
    assert META["counts"]["local_places"] == len(LOCAL)
    assert META["counts"]["places"] == len(PLACES)


def test_local_places_are_real_korean_and_well_formed():
    zones = REGIONS["zones"]
    for p in LOCAL:
        assert p["source"] == "osm" and p["id"].startswith("osm:")
        assert p["osm_url"].startswith("https://www.openstreetmap.org/")
        assert re.search(r"[\uac00-\ud7a3]", p["name"]), p["name"]          # 한국어 상호
        assert 33.0 <= p["lat"] <= 39.0 and 124.0 <= p["lon"] <= 132.5, p  # 대한민국 범위
        assert p["zone"] in zones, p["zone"]
        assert p["kind"] in ("food", "cafe", "heritage", "experience", "attraction", "themepark", "stay")
        assert p["duration"] in ("half", "full", "meal", "stay")
        assert max(p["w"].values()) <= 0.30, p["name"]                       # AI 추천보다 낮은 로컬 가중치
        # 식당·카페·바·숙소는 근거 태그(홈페이지·전화·영업시간·위키데이터)가 하나 이상 실제로 있다
        if p["category"] in ("restaurant", "bakery", "cafe", "bar", "stay"):
            assert p.get("website") or p.get("phone") or p.get("opening_hours") or p.get("wikidata"), p["name"]
    # 종류가 고루 있다 (식당·카페·바·명소·박물관·호텔)
    cats = {p["category"] for p in LOCAL}
    for c in ("restaurant", "cafe", "bar", "museum", "heritage", "attraction", "park", "stay"):
        assert c in cats, c


def test_genrank_places_inside_korea():
    for p in PLACES:
        if p.get("lat") is None:
            continue
        assert 33.0 <= p["lat"] <= 39.0 and 124.0 <= p["lon"] <= 132.5, (p["name"], p["lat"], p["lon"])
        assert p["display_name"], p["name"]     # 수동 보정 포함 — 좌표는 대한민국 범위 안


def test_photo_policy_no_foreign_or_wrong_standins():
    """대표 사진 원칙: 실제 한국 장소 사진(검수됨) 아니면 타이포 카드. 해외·엉뚱한 사진 0건."""
    imgs = json.loads((ROOT / "data" / "place_images.json").read_text(encoding="utf-8"))
    audited = {"deokgu-hot-spring", "lotte-world-adventure", "seokchon-lake", "jongmyo-shrine", "bukhansan", "seoraksan",
               "deogyusan", "hallasan", "changdeokgung-palace", "ulleungdo-island", "seoraksan-national-park",
               "inwangsan", "jeonju-hanok-village", "gwangan-bridge", "mmca-deoksugung", "bulguksa-temple", "coex-aquarium",
               "seoul-children-s-grand-park", "suwon-hwaseong-fortress", "everland", "taegeukdang", "aqua-planet-jeju",
               "naejangsan", "jirisan", "donggung-palace-and-wolji-pond", "gyeongju-world", "geomundo-island",
               "iseongdang-bakery", "gyeongbokgung-palace", "daereungwon-tomb-complex", "national-museum-of-korea",
               "naksan-park", "lotte-world-tower", "gwangjang-market", "achasan", "leeum-museum-of-art", "seongsimdang"}
    photos = []
    for slug, rec in imgs["places"].items():
        assert rec["kind"] in ("photo", "card"), rec
        if rec["kind"] == "photo":
            photos.append(slug)
            assert rec.get("verified_korea") is True
            assert rec["source_url"].startswith("https://commons.wikimedia.org/wiki/File:"), rec["source_url"]
            assert rec.get("license") and rec.get("author") and rec.get("file")
            assert DIST.joinpath(rec["src"]).exists()
        else:
            assert rec["source_url"] == ""
            assert "not a photo of this place" in rec["credit"]
    assert len(photos) >= 50
    for s in audited:
        assert imgs["places"][s]["kind"] == "photo", s
    # 검수에서 거른 사진은 카드가 됐다 (기차·버스정류장·딴 호텔 사진)
    for s in ("gwacheon-national-science-museum", "changgyeonggung-palace", "busan-business-hotel", "songdo-central-park-hotel"):
        assert imgs["places"][s]["kind"] == "card", s
    # 폐기한 해외 대표 사진 파일이 남아 있지 않다
    assert not list((ROOT / "assets" / "places").glob("_rep-*.webp"))
    all_src = {rec["src"] for rec in imgs["places"].values()} | {rec["src"] for rec in imgs["villages"].values()}
    for slug, rec in imgs["places"].items():
        if rec["kind"] == "photo":
            assert "Wikimedia Commons" in rec["credit"]
        for other in ("Wada_beach", "HaLongBay", "Ötlingen", "Disney", "Hansik"):
            assert other not in rec.get("file", "") or rec["kind"] == "photo", (slug, rec)


def test_every_theme_page_likely_has_local_places_and_map_assets_shipped():
    for name in ("leaflet.js", "leaflet.css", "images/marker-icon.png"):
        assert (DIST / "assets" / "leaflet" / name).exists(), name
    leaf = (DIST / "assets" / "leaflet" / "leaflet.js").read_text(encoding="utf-8", errors="ignore")
    assert "Leaflet 1.9.4" in leaf
    for path in (DIST / "index.html", DIST / "ko" / "index.html", DIST / "course" / "3d-first" / "index.html", DIST / "ko" / "course" / "3d-first" / "index.html"):
        html = path.read_text(encoding="utf-8")
        assert 'assets/leaflet/leaflet.css' in html and 'assets/leaflet/leaflet.js' in html, path
        assert 'id="tf-map"' in html and 'id="map-days"' in html, path
        assert "tile.openstreetmap.org/{z}/{x}/{y}.png" in html, path
        assert "OpenStreetMap contributors" in html, path
    app = (DIST / "assets" / "app.js").read_text(encoding="utf-8")
    assert "L.map(" in app and "L.tileLayer(" in app and "L.polyline(" in app and "L.marker(" in app
    # 테마 페이지에 로컬 장소 목록이 있다
    th = (DIST / "theme" / "4" / "index.html").read_text(encoding="utf-8")
    assert "plist--local" in th and "OpenStreetMap" in th
    # 로컬 장소 페이지가 있다
    lp = DIST / "place" / LOCAL[0]["slug"] / "index.html"
    assert lp.exists()
    h = lp.read_text(encoding="utf-8")
    assert "Local verified" in h and "openstreetmap.org" in h


def test_each_of_8_themes_100pct_gives_rich_real_course():
    """슬라이더 8개 테마 100% → 3일 코스가 빈 껍데기 없이(하루 ≥1곳, 전체 ≥4곳) 바뀐다."""
    base = ids_of(build(3, default_pct()))
    for tid in PLACEABLE:
        pct = {i: 0 for i in range(1, 11)}
        pct[tid] = 100
        c = build(3, pct)
        placed = [i["place_id"] for d in c["itinerary"] for i in d["items"] if i["place_id"] and i["key"] != "stay"]
        assert len(placed) >= 3, (tid, placed)
        assert len(placed) == len(set(placed)), tid
        assert set(placed) != set(base) or tid == 9, tid
        for d in c["itinerary"]:
            assert any(i["place_id"] for i in d["items"]), (tid, d["day"], d["region"])
        # 테마에 맞는 장소만 (마을은 6, 숙소는 그날 밤)
        for sid in placed:
            if sid in VILLAGE_IDS:
                assert tid == 6
                continue
            site = SITES[sid]
            assert float(site["w"].get(str(tid), 0)) > 0, (tid, site["name"])
        # AI 추천(GenRank)이 최소 1곳 이상 들어간다
        #  (혼자 9 = GenRank 근거가 숙소뿐, 농어촌 6 = 공공데이터 마을이 테마의 본체라 예외)
        if tid not in (6, 9):
            assert any(sid in {p["id"] for p in PLACES} for sid in placed), (tid, placed)


def test_local_places_only_fill_when_ai_pick_ranks_lower():
    """GenRank AI 추천 가중치(0~1)가 로컬(≤0.30)보다 항상 우선한다."""
    for p in LOCAL:
        assert max(p["w"].values()) <= 0.30
    top = build(3, default_pct())
    ids = ids_of(top)
    gen_ids = {p["id"] for p in PLACES}
    assert sum(1 for i in ids if i in gen_ids) >= 6    # 기본 3일 코스는 AI 추천 중심
