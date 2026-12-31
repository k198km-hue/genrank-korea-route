#!/usr/bin/env python3
"""GenRank.com API v2 원본 캐시(data/raw) → 요약 스냅샷(data/snapshot/<week_start>).

산식 (문서·화면과 같은 말을 쓴다):
  w(p, t) = (테마 t 의 질문들 답변 중 장소 p 를 답(role=answer)으로 꼽은 답변 수) / (테마 t 최댓값)
  - '답변 수'는 6개 AI 모델의 응답 1건을 1로 센다.
  - 세부 구성: AI 답변 N건 전수 집계는 URL을 지운 본문에서 낱말을 센다.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote as urlquote

import yaml

from pipeline import geocode as geo
from pipeline import local_db

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PUB = ROOT / "data" / "public"
SNAP = ROOT / "data" / "snapshot"
CONFIG = ROOT / "config" / "theme_map.yml"
NAMES_EN_FILE = ROOT / "config" / "place_names_en.yml"
KST = timezone(timedelta(hours=9))

SIDO_EN = {
    "서울특별시": "Seoul", "부산광역시": "Busan", "대구광역시": "Daegu", "인천광역시": "Incheon",
    "광주광역시": "Gwangju", "대전광역시": "Daejeon", "울산광역시": "Ulsan", "세종특별자치시": "Sejong",
    "경기도": "Gyeonggi-do", "강원특별자치도": "Gangwon-do", "충청북도": "Chungcheongbuk-do",
    "충청남도": "Chungcheongnam-do", "전북특별자치도": "Jeollabuk-do", "전라남도": "Jeollanam-do",
    "전남광주통합특별시": "Jeonnam-Gwangju", "경상북도": "Gyeongsangbuk-do", "경상남도": "Gyeongsangnam-do",
    "제주특별자치도": "Jeju",
}

URL_RE = re.compile(
    r"\[([^\]]*)\]\((?:[^)]*)\)"          # [표시글](주소) → 표시글만 남긴다
    r"|https?://\S+"                            # 주소
    r"|www\.\S+"
    r"|\b(?:[A-Za-z0-9-]+\.)+(?:or\.kr|go\.kr|co\.kr|ac\.kr|kr|com|net|org|io)(?:/\S*)?\b"  # english.visitkorea.or.kr 같은 도메인
)
FX_RE = re.compile(r"1330")


def now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def week_label(week_start: str) -> str:
    y, m, d = map(int, week_start.split("-"))
    from datetime import date
    ws = date(y, m, d)
    jan1 = date(ws.year, 1, 1)
    first_sunday = jan1 - timedelta(days=(jan1.weekday() + 1) % 7)
    n = (ws - first_sunday).days // 7 + 1
    return f"{ws.year}-{n}"


def load_raw_index() -> dict:
    """data/raw 의 모든 응답을 (path, params) 별로 불러온다."""
    out = []
    for meta_file in sorted(RAW.glob("*.meta.json")):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        data_file = meta_file.with_name(meta_file.name.replace(".meta.json", ".json"))
        if not data_file.exists():
            continue
        out.append((meta, json.loads(data_file.read_text(encoding="utf-8"))))
    return out


def collect_results(raw: list) -> dict[str, dict]:
    res: dict[str, dict] = {}
    for meta, data in raw:
        if meta["path"] == "/questions/results":
            for r in data.get("results", []):
                res[r["question"]["slug"]] = r
    return res


def collect_rankings(raw: list) -> dict:
    """category key → rankings list (전체 팀이 받은 것만)."""
    by_cat: dict[str, dict] = {}
    for meta, data in raw:
        p = meta["path"]
        m = re.match(r"^/categories/([^/]+)/rankings$", p)
        if m and isinstance(data, dict) and "rankings" in data:
            cat = m.group(1)
            by_cat[cat] = {
                "category": data.get("category", {}),
                "week_start": data.get("week_start"),
                "total": data.get("total"),
                "rankings": data["rankings"],
            }
    return by_cat


def strip_urls(text: str) -> str:
    """URL 주소는 지우고 마크다운 링크의 표시 글자([표시글](주소))는 남긴다.
    단, 표시 글자 자체가 도메인 이름(english.visitkorea.or.kr)이면 그것도 지운다(두 번째 치환).
    """
    first = URL_RE.sub(lambda m: m.group(1) if m.group(1) is not None else " ", text or "")
    return URL_RE.sub(" ", first)


TERM_PATTERNS = {
    # 낱말이 아니라 '의미 있는 언급'만 센다 — URL 주소·지도 링크 ID 속 숫자는 지운 뒤 센다.
    "foreigner": re.compile(r"외국인"),
    "english": re.compile(r"영어|English", re.I),
    "interpreter": re.compile(r"통역"),
    "korean_lang": re.compile(r"한국어"),
    "reservation": re.compile(r"예약"),
    "foreign_language": re.compile(r"외국어"),
    "tourist_help_1330": re.compile(r"(?<![\d/])1330(?![\d])"),
}


def count_terms(text: str) -> dict:
    clean = strip_urls(text)
    # '운탄고도 1330' 은 등산로 이름이라 관광안내 1330 이 아니다
    clean_no_trail = clean.replace("운탄고도 1330", "운탄고도 ")
    out = {}
    for k, rx in TERM_PATTERNS.items():
        src = clean_no_trail if k == "tourist_help_1330" else clean
        out[k] = len(rx.findall(src))
    return out


MD_RE = re.compile(r"\*\*|__|`|^#{1,6}\s*", re.M)


def clean_md(t: str) -> str:
    return re.sub(r"\s+", " ", MD_RE.sub("", t or "")).strip()


def snippet(text: str, term_rx: re.Pattern, width: int = 90) -> str:
    clean = clean_md(strip_urls(text))
    m = term_rx.search(clean)
    if not m:
        return ""
    a = max(0, m.start() - width)
    b = min(len(clean), m.end() + width)
    return clean[a:b].strip()


SENT_END_RE = re.compile(r"[.!?](?=\s|$)")


def _quote_at(t: str, pos: int, name: str, max_len: int) -> str:
    stem = name.split("(")[0].strip()
    rest = t[pos:]
    head = len(stem)
    # 다음 번호 항목(줄바꿈 뒤 '3. ' 또는 같은 줄의 ' 3. ')에서 자른다.
    # 줄바꿈이 항목 구분이 아니면(제목 줄과 본문 줄) 공백으로 이어 붙인다.
    m = re.search(r"\n\s*(?:\d{1,2}[.)]|[•·▪◦]|[-–])\s+", rest[head:])
    if m:
        rest = rest[: head + m.start()]
    m = re.search(r"(?:^|\s)\d{1,2}[.)]\s(?=[가-힣A-Za-z\"'‘“])", rest[head:])
    if m:
        rest = rest[: head + m.start()]
    rest = re.sub(r"\s+", " ", rest).strip()
    # 문장 단위로: 첫 문장이 짧으면 다음 문장까지 붙이고 max_len 을 넘지 않는다
    out, start = "", 0
    for mm in SENT_END_RE.finditer(rest):
        seg = rest[start:mm.end()].strip()
        if not seg:
            start = mm.end()
            continue
        cand = (out + " " + seg).strip() if out else seg
        if len(cand) > max_len and out:
            break
        out = cand
        start = mm.end()
        if len(out) >= 45:
            break
    if not out:
        out = rest
    if len(out) > max_len:
        cut = out[:max_len]
        cut = cut[: cut.rfind(" ")] if " " in cut else cut
        out = cut.rstrip(" ,;·") + "…"
    return out.strip()


def quote_aliases(name: str) -> list:
    """답변 글이 장소 이름을 살짝 다르게 쓸 때(도미인 서울 강남 → 도미인 서울강남)의 보조 검색어.
    반환 [(검색어, 함께 있어야 할 나머지 낱말)] — 나머지 낱말이 인용문 안에 없으면 다른 지점(예: 아쿠아플라넷 고양)으로 본다."""
    words = [w for w in name.replace("(", " ").replace(")", " ").split() if w]
    out = []
    if words and all("\uac00" <= ch <= "\ud7a3" for ch in words[0]) and len(words[0]) >= 3 and len(words) > 1:
        out.append((words[0], words[1:]))
    if len(words) >= 2 and all(ord(w[0]) < 128 for w in words[:2]):
        out.append((" ".join(words[:2]), words[2:]))
    return out


def extract_quote(raw_text: str, name: str, max_len: int = 140, aliases=None) -> str:
    """장소 인용문 — **그 장소 이름이 나온 자리부터** 앞 순위·다른 장소 문장을 물고 오지 않게 자른다.

    이전 구현은 이름 위치에서 앞으로 70글자까지 잘라, '1. 다른 집 설명 … 2. 이 장소' 처럼
    앞 순위(예: 몽탄 위의 돈카츠집) 문장이 섞였다. 이제 이름 위치에서 시작해 그 문장(부족하면
    다음 문장까지)만 담고, 다음 번호 항목(3. …)·줄바꿈을 넘지 않는다. 이름이 여러 번
    나오면 25자가 넘는 첫 인용을 고르고, 없으면 가장 긴 것을 쓴다.
    """
    t = URL_RE.sub(lambda m: m.group(1) if m.group(1) is not None else " ", raw_text or "")
    t = re.sub(r"\*\*|__|`", "", t).replace("\r", "")
    t = re.sub(r"^[ \t]*#{1,6}[ \t]*", "", t, flags=re.M)
    name = (name or "").strip()
    if not name:
        return ""
    stem = name.split("(")[0].strip()
    best = ""
    cands = [(name, []), (stem, [])]
    for a in (aliases or []):
        cands.append((a[0], a[1]) if isinstance(a, (tuple, list)) else (a, []))
    seen = set()
    for cand, req in cands:
        if not cand or cand in seen:
            continue
        seen.add(cand)
        for m in re.finditer(re.escape(cand), t):
            q = _quote_at(t, m.start(), cand, max_len)
            if req:
                flat = q.replace(" ", "")
                if not all((tok in q or tok in flat) for tok in req):
                    continue      # 다른 동네·다른 지점의 동명 장소
            if len(q) > len(best):
                best = q
            if len(q) >= 25:
                return q
        if best:
            break
    return best


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def sido_from_display(display: str) -> str:
    for k in SIDO_EN:
        if k in display:
            return k
    return ""


def main() -> int:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    names_en = {}
    if NAMES_EN_FILE.exists():
        names_en = yaml.safe_load(NAMES_EN_FILE.read_text(encoding="utf-8")) or {}
    raw = load_raw_index()
    results = collect_results(raw)
    rankings = collect_rankings(raw)

    # 주 확인 — 응답에는 질문마다 week_start 가 있다. 이번 주(가장 최근 주)는 그중 최댓값.
    # (일부 질문은 이번 주에 측정되지 않아 오래된 주 값이 오거나 None·답변 0 으로 온다)
    weeks = {r.get("week_start") for r in results.values() if r.get("week_start")}
    week_start = max(weeks)
    assert week_start == cfg["measurement"]["week_start_expected"], (week_start, weeks)
    tw_count = sum(1 for r in results.values() if r.get("week_start") == week_start)
    assert tw_count >= len(results) * 0.7, tw_count
    week = week_label(week_start)
    method_version = next(r for r in results.values() if r.get("week_start") == week_start).get("methodology_version", cfg["measurement"]["methodology_version"])

    themes_cfg = cfg["themes"]
    theme_q = {t["id"]: t["questions"] for t in themes_cfg}
    all_q = sorted({q for qs in theme_q.values() for q in qs})
    missing = [q for q in all_q if q not in results]
    assert not missing, f"결과를 못 받은 질문: {missing}"

    # ── 1. 질문 요약 ────────────────────────────────────────────────
    questions = []
    for q in all_q:
        r = results[q]
        resp = r["responses"]
        ok = [x for x in resp if x.get("status") == "ok" and (x.get("response_text") or "").strip()]
        ent_count: dict[str, int] = defaultdict(int)
        ent_name: dict[str, str] = {}
        for x in ok:
            seen = set()
            for e in x.get("entities") or []:
                if e.get("role") != "answer":
                    continue
                if e["id"] in seen:
                    continue
                seen.add(e["id"])
                ent_count[e["id"]] += 1
                ent_name[e["id"]] = e["name"]
        top = sorted(ent_count.items(), key=lambda kv: (-kv[1], ent_name[kv[0]]))[:12]
        questions.append({
            "slug": q,
            "text": r["question"]["text"],
            "themes": [t["id"] for t in themes_cfg if q in t["questions"]],
            "answers": len(ok),
            "week_start": r.get("week_start"),
            "this_week": r.get("week_start") == week_start,
            "models": [x["model_id"] for x in ok],
            "top_entities": [{"id": i, "name": ent_name[i], "answers": c} for i, c in top],
            "genrank_url": f"https://www.genrank.com/ko-kr/q/{q}",
        })
    q_by_slug = {x["slug"]: x for x in questions}

    # ── 2. 발견 숫자: AI 답변 전수 낱말 집계 ─────────────────────────
    # 주(week) 정직성: API 응답에는 질문마다 week_start 가 있다. 어떤 질문은 이번 주(2026-12-27)에
    # 돌지 않아 GenRank 가 가장 최근 측정값(2026-09-27·2026-10-25)을 돌려주거나, 답변 0(None)을 준다.
    # → 대표 발견 숫자는 '이번 주 측정된 질문'만으로 센다. 전체(모든 주 포함)도 함께 기록한다.
    foreign_q = "korean-dining-foreign-guests"

    def scan(qs):
        out = {
            "answers": 0, "terms": defaultdict(int), "hit_answers": defaultdict(int),
            "examples": defaultdict(list), "foreigner_answers_ex_foreign_question": 0,
            "any_foreign_help": 0, "any_foreign_help_ex": 0,
        }
        for q in qs:
            r = results[q]
            for x in r["responses"]:
                text = x.get("response_text") or ""
                if x.get("status") != "ok" or not text.strip():
                    continue
                out["answers"] += 1
                c = count_terms(text)
                for k, v in c.items():
                    out["terms"][k] += v
                    if v > 0:
                        out["hit_answers"][k] += 1
                        if len(out["examples"][k]) < 12:
                            out["examples"][k].append({
                                "question": q,
                                "question_text": r["question"]["text"],
                                "model": x["model_id"],
                                "snippet": snippet(text, TERM_PATTERNS[k]),
                            })
                if q != foreign_q and c["foreigner"] > 0:
                    out["foreigner_answers_ex_foreign_question"] += 1
                if c["foreigner"] or c["english"] or c["interpreter"] or c["korean_lang"] or c["tourist_help_1330"]:
                    out["any_foreign_help"] += 1
                    if q != foreign_q:
                        out["any_foreign_help_ex"] += 1
        return out

    all_scan = scan(all_q)
    tw_qs = [q for q in all_q if results[q].get("week_start") == week_start]
    old_qs = [q for q in all_q if results[q].get("week_start") not in (None, week_start)]
    zero_qs = [q for q in all_q if results[q].get("week_start") is None or not results[q].get("responses")]
    tw_scan = scan(tw_qs)

    def pack(s, qs):
        return {
            "questions": len(qs),
            "answers_total": s["answers"],
            "terms": {k: {"answers": s["hit_answers"][k], "occurrences": s["terms"][k]} for k in TERM_PATTERNS},
            "foreigner_answers": s["hit_answers"]["foreigner"],
            "foreigner_answers_ex_foreign_question": s["foreigner_answers_ex_foreign_question"],
            "any_foreign_help_answers": s["any_foreign_help"],
            "any_foreign_help_answers_ex_foreign_question": s["any_foreign_help_ex"],
            "reservation_answers": s["hit_answers"]["reservation"],
            "reservation_occurrences": s["terms"]["reservation"],
            "examples": {k: s["examples"][k][:8] for k in ("foreigner", "english", "interpreter", "tourist_help_1330")},
        }

    this_week = pack(tw_scan, tw_qs)
    overall = pack(all_scan, all_q)
    answers_total = overall["answers_total"]
    answers_with_answers = overall["answers_total"]
    # 원본 지문(재현 확인용)
    h = hashlib.sha256()
    for meta, data in raw:
        if meta["path"] == "/questions/results":
            h.update(json.dumps(data, ensure_ascii=False, sort_keys=True).encode("utf-8"))
    raw_fingerprint = h.hexdigest()

    # ── 3. 테마별 장소 가중치 ─────────────────────────────────────────
    exclude = {n.strip() for n in cfg.get("exclude_names", [])}
    cand_n = int(cfg.get("candidate_top_n", 16))
    per_theme = int(cfg.get("places_per_theme", 9))

    theme_entities: dict[int, dict[str, int]] = {}
    ent_names: dict[str, str] = {}
    ent_slugs: dict[str, str] = {}
    # 랭킹 응답의 (id → slug, name)을 우선 정본으로 쓴다
    for cat, d in rankings.items():
        for row in d["rankings"]:
            ent_names.setdefault(row["id"], row["name"])
            ent_slugs.setdefault(row["id"], row.get("slug", row["name"]))
    for t in themes_cfg:
        cnt: dict[str, int] = defaultdict(int)
        for q in t["questions"]:
            for x in results[q]["responses"]:
                if x.get("status") != "ok":
                    continue
                seen = set()
                for e in x.get("entities") or []:
                    if e.get("role") != "answer" or e["id"] in seen:
                        continue
                    seen.add(e["id"])
                    cnt[e["id"]] += 1
                    ent_names.setdefault(e["id"], e["name"])
                    ent_slugs.setdefault(e["id"], e.get("slug", e["name"]))
        theme_entities[t["id"]] = dict(cnt)

    # 후보: 테마별 상위 cand_n (제외 목록 제거)
    candidates: dict[str, set] = defaultdict(set)
    for t in themes_cfg:
        ranked = sorted(theme_entities[t["id"]].items(), key=lambda kv: (-kv[1], ent_names[kv[0]]))
        n = 0
        for eid, c in ranked:
            if ent_names[eid].strip() in exclude:
                continue
            candidates[eid].add(t["id"])
            n += 1
            if n >= cand_n:
                break

    # 좌표 조회(대한민국만) → 국내 아닌 곳 제외
    cache = geo.load_cache()
    session = geo.new_session()
    geo_info = {}
    for n_i, eid in enumerate(sorted(candidates, key=lambda e: ent_names[e])):
        name = ent_names[eid]
        rec = geo.geocode(name, cache, session)
        if rec is None:
            continue
        geo_info[eid] = rec
        if n_i % 5 == 4:
            geo.save_cache(cache)
    geo.save_cache(cache)

    # 수동 좌표 보정(config/coords_manual.yml) — 우연히 같은 이름의 행정구역이 잡힌 경우 등
    manual_file = ROOT / "config" / "coords_manual.yml"
    manual = yaml.safe_load(manual_file.read_text(encoding="utf-8")) if manual_file.exists() else {}
    manual = manual or {}
    for eid, rec in list(geo_info.items()):
        name = ent_names[eid]
        if name in manual and isinstance(manual[name], dict):
            m = manual[name]
            if m.get("drop"):
                geo_info.pop(eid)
                continue
            rec2 = dict(rec)
            for k in ("lat", "lon", "display_name", "sido"):
                if k in m:
                    rec2[k] = m[k]
            if "lat" in m:
                rec2["weak_match"] = False
                rec2["manual"] = True
            geo_info[eid] = rec2

    # 약한 매칭(행정구역 이름과 겹침)은 좌표를 쓰지 않는다
    for eid, rec in geo_info.items():
        if rec.get("weak_match") and not rec.get("manual"):
            rec["lat_weak"] = True

    # 랭킹 맵: entity id → [{category, rank, score}]
    rank_map: dict[str, list] = defaultdict(list)
    for cat, d in rankings.items():
        for row in d["rankings"]:
            rank_map[row["id"]].append({"category": cat, "rank": row["rank"], "score": row.get("score"), "previous_rank": row.get("previous_rank")})

    # 테마별 채택 장소: w 정규화 후 상위 per_theme
    theme_places: dict[int, list] = {}
    place_w: dict[str, dict[int, float]] = defaultdict(dict)
    for t in themes_cfg:
        tid = t["id"]
        ent = {eid: c for eid, c in theme_entities[tid].items() if eid in geo_info}
        if not ent:
            theme_places[tid] = []
            continue
        mx = max(ent.values())
        ordered = sorted(ent.items(), key=lambda kv: (-kv[1], ent_names[kv[0]]))
        chosen = []
        for eid, c in ordered:
            if ent_names[eid].strip() in exclude:
                continue
            w = round(c / mx, 4)
            place_w[eid][tid] = w
            chosen.append(eid)
            if len(chosen) >= per_theme:
                break
        theme_places[tid] = chosen

    # 채택 장소 상세
    used_ids = sorted({eid for ids in theme_places.values() for eid in ids})
    places = []
    for eid in used_ids:
        name = ent_names[eid]
        rec = geo_info[eid]
        # 이 장소가 나온 질문·답변·모델
        hits = []
        for q in all_q:
            r = results[q]
            n = 0
            models = []
            quote = ""
            quote_model = ""
            for x in r["responses"]:
                for e in x.get("entities") or []:
                    if e["id"] == eid and e.get("role") == "answer":
                        n += 1
                        models.append(x["model_id"])
                        if not quote:
                            qt = extract_quote(x.get("response_text") or "", name, aliases=quote_aliases(name))
                            if qt:
                                quote = qt
                                quote_model = x["model_id"]
                        break
            if n:
                hits.append({"q": q, "answers": n, "models": models, "of": sum(1 for x in r["responses"] if x.get("status") == "ok"), "quote": quote, "quote_model": quote_model})
        hits.sort(key=lambda h: (-h["answers"], 0 if h["quote"] else 1, h["q"]))
        substantive = [h for h in hits if h["quote"] and len(h["quote"]) >= 25]
        pick = substantive[0] if substantive else next((h for h in hits if h["quote"]), None)
        quote = pick["quote"] if pick else ""
        quote_model = pick["quote_model"] if pick else ""
        unanimous_qs = [h["q"] for h in hits if h["of"] >= 5 and h["answers"] >= 5]
        ranks = sorted(rank_map.get(eid, []), key=lambda x: x["rank"])
        primary = ranks[0] if ranks else None
        display = rec.get("display_name", "")
        sido = rec.get("sido") or sido_from_display(display)
        slug = None
        # ascii slug: 영어 이름이 있으면 그것으로, 없으면 해시
        en = (names_en or {}).get(name, "")
        if en:
            s = re.sub(r"[^a-z0-9]+", "-", en.lower()).strip("-")
            slug = s or None
        if not slug:
            slug = "p-" + eid.replace("-", "")[:8]
        lat = None if rec.get("lat_weak") else rec["lat"]
        lon = None if rec.get("lat_weak") else rec["lon"]
        # 테마별 언급: 그 테마 질문들의 답변(6개 AI) 중 몇 개 답변이 이 장소를 답으로 꼽았나
        theme_hits = {}
        for tid in place_w[eid]:
            tcfg = next(t for t in themes_cfg if t["id"] == tid)
            ans_hit = 0
            ans_of = 0
            q_hit = 0
            for q in tcfg["questions"]:
                r = results[q]
                n = 0
                for x in r["responses"]:
                    if x.get("status") != "ok":
                        continue
                    ans_of += 1
                    if any(e["id"] == eid and e.get("role") == "answer" for e in (x.get("entities") or [])):
                        n += 1
                if n:
                    q_hit += 1
                    ans_hit += n
            theme_hits[str(tid)] = {"answers": ans_hit, "of": ans_of, "questions": q_hit, "questions_of": len(tcfg["questions"]),
                                     "pct": round(100.0 * ans_hit / ans_of, 1) if ans_of else 0.0}
        places.append({
            "id": eid,
            "slug": slug,
            "name": name,
            "name_en": en,
            "theme_ids": sorted(place_w[eid].keys()),
            "w": {str(k): v for k, v in place_w[eid].items()},
            "mention_answers": sum(h["answers"] for h in hits),
            "theme_hits": theme_hits,
            "hits": hits[:8],
            "unanimous": bool(unanimous_qs),
            "unanimous_q": unanimous_qs[0] if unanimous_qs else "",
            "rank": primary["rank"] if primary else None,
            "rank_category": primary["category"] if primary else "",
            "ranks": ranks[:6],
            "genrank_url": "https://www.genrank.com/ko-kr/e/" + urlquote(ent_slugs.get(eid, name), safe=""),
            "lat": lat,
            "lon": lon,
            "geo_weak": bool(rec.get("lat_weak")),
            "display_name": display,
            "sido_ko": sido,
            "sido_en": SIDO_EN.get(sido, ""),
            "quote": quote,
            "quote_model": quote_model,
        })

    # ── 3b. OpenStreetMap 한국 실제 장소(확충) ─────────────────────────
    regions_cfg = yaml.safe_load((ROOT / "config" / "regions.yml").read_text(encoding="utf-8"))
    local_places = local_db.build(regions_cfg["zones"], {p["name"] for p in places})

    # slug 중복 제거
    seen = {}
    for p in places:
        s = p["slug"]
        if s in seen:
            p["slug"] = f"{s}-{p['id'][:4]}"
        seen[p["slug"]] = p

    # ── 4. 농어촌 마을(공공데이터) ────────────────────────────────────
    villages_raw = json.loads((PUB / "villages_raw.json").read_text(encoding="utf-8"))
    anchors_t = 6
    anchor_ids = [eid for eid in theme_places.get(anchors_t, []) if geo_info[eid].get("lat") and not geo_info[eid].get("lat_weak")]
    anchor_places = [p for p in places if p["id"] in anchor_ids and p["lat"] is not None]
    radius = float(cfg.get("village_radius_km", 30))
    per_anchor = int(cfg.get("villages_per_anchor", 3))

    def norm_phone(s: str) -> str:
        return re.sub(r"[^0-9+]", "", s or "")

    villages = []
    v_seen = set()

    def add_village(i, v, phone, anchor_p, d):
        vid = f"v{i:04d}"
        if vid in v_seen:
            return False
        v_seen.add(vid)
        villages.append({
            "id": vid,
            "name": (v.get("EXPRN_VILAGE_NM") or "").strip(),
            "sido": (v.get("CTPRVN_NM") or "").strip(),
            "sigungu": (v.get("SIGNGU_NM") or "").strip(),
            "address": (v.get("RDNMADR") or v.get("LNMADR") or "").strip(),
            "phone": phone,
            "phone_tel": norm_phone(phone),
            "homepage": (v.get("HOMEPAGE_URL") or "").strip(),
            "program": (v.get("EXPRN_CN") or "").strip(),
            "program_type": (v.get("EXPRN_SE") or "").strip(),
            "facility": (v.get("HOLD_FCLTY") or "").strip(),
            "lat": float(v["LATITUDE"]),
            "lon": float(v["LONGITUDE"]),
            "reference_date": (v.get("REFERENCE_DATE") or "").strip(),
            "institution": (v.get("INSTITUTION_NM") or "").strip(),
            "anchor": anchor_p["id"],
            "anchor_name": anchor_p["name"],
            "distance_km": round(d, 1),
        })
        return True

    for a in anchor_places:
        near = []
        for i, v in enumerate(villages_raw):
            try:
                lat, lon = float(v["LATITUDE"]), float(v["LONGITUDE"])
            except Exception:
                continue
            d = haversine(a["lat"], a["lon"], lat, lon)
            if d <= radius:
                near.append((d, i, v))
        near.sort(key=lambda x: x[0])
        picked = 0
        for d, i, v in near:
            if picked >= per_anchor:
                break
            phone = (v.get("PHONE_NUMBER") or "").strip()
            if not phone:
                continue  # 전화할 수 있는 마을만 카드에 올린다(전화 카드가 핵심 기능)
            if add_village(i, v, phone, a, d):
                picked += 1

    # 구역(zone)별 마을 보강 — 테마 6 앵커 주변(제주·통영·부산)만으로는 '농어촌 100%' 코스가
    # 경기·강원·충청 같은 다른 권역에서 만들어지지 않는다. 구역 대표 장소 반경 35km 안의
    # 전화번호 있는 실제 농어촌체험휴양마을을 구역마다 최소 3곳까지 채운다(같은 공공데이터).
    place_meta = yaml.safe_load((ROOT / "config" / "place_meta.yml").read_text(encoding="utf-8"))["places"]
    pid_zone = {p["id"]: place_meta.get(p["slug"], {}).get("zone") for p in places}
    zone_places: dict[str, list] = defaultdict(list)
    for p in places:
        z = pid_zone.get(p["id"])
        if z and p.get("lat") is not None and not z.startswith("seoul-"):
            zone_places[z].append(p)
    zone_radius = float(cfg.get("village_radius_zone_km", 35))
    zone_per = int(cfg.get("villages_per_zone", 3))
    zone_have: dict[str, int] = defaultdict(int)
    for v in villages:
        z = pid_zone.get(v["anchor"])
        if z:
            zone_have[z] += 1
    for z in [z for z in zone_places if not z.startswith("seoul-")]:
        need = zone_per - zone_have.get(z, 0)
        if need <= 0:
            continue
        near = []
        for i, v in enumerate(villages_raw):
            if f"v{i:04d}" in v_seen:
                continue
            phone = (v.get("PHONE_NUMBER") or "").strip()
            if not phone or not (v.get("EXPRN_VILAGE_NM") or "").strip():
                continue
            try:
                lat, lon = float(v["LATITUDE"]), float(v["LONGITUDE"])
            except Exception:
                continue
            best = min(((haversine(p["lat"], p["lon"], lat, lon), p) for p in zone_places[z]), key=lambda x: x[0])
            if best[0] <= zone_radius:
                near.append((best[0], i, v, best[1]))
        near.sort(key=lambda x: (x[0], x[1]))
        added = 0
        for d, i, v, ap in near:
            if added >= need:
                break
            if add_village(i, v, (v.get("PHONE_NUMBER") or "").strip(), ap, d):
                added += 1

    # 테마 6 장소에 마을 붙이기: anchor 별 대표 마을 1곳을 그 장소의 '농어촌 체험 예약처'로
    anchor_to_village = {}
    for v in villages:
        anchor_to_village.setdefault(v["anchor"], v["id"])

    # ── 5. 테마 요약 ─────────────────────────────────────────────────
    themes_out = []
    for t in themes_cfg:
        tid = t["id"]
        qs = t["questions"]
        ans = sum(q_by_slug[q]["answers"] for q in qs)
        themes_out.append({
            "id": tid, "key": t["key"], "name_ko": t["name_ko"], "name_en": t["name_en"],
            "desc_ko": t["desc_ko"], "desc_en": t["desc_en"], "status": t["status"],
            "placeable": bool(t.get("placeable")),
            "note_ko": t.get("note_ko", ""), "note_en": t.get("note_en", ""),
            "categories": t.get("categories", []), "questions": qs,
            "answers": ans,
            "places": theme_places.get(tid, []),
        })

    # ── 6. toplist for theme 7 (제품) ─────────────────────────────────
    products = {}
    t7 = next(t for t in themes_cfg if t["id"] == 7)
    pc: dict[str, int] = defaultdict(int)
    pn: dict[str, str] = {}
    for q in t7["questions"]:
        for x in results[q]["responses"]:
            for e in x.get("entities") or []:
                if e.get("role") == "answer":
                    pc[e["id"]] += 1
                    pn[e["id"]] = e["name"]
    prods = sorted(pc.items(), key=lambda kv: (-kv[1], pn[kv[0]]))[:15]
    products["makgeolli"] = [{"id": i, "name": pn[i], "answers": c} for i, c in prods]

    # ── 7. findings ───────────────────────────────────────────────────
    findings = {
        "week_start": week_start, "week_label": week, "methodology_version": method_version,
        "generated_at": now_kst(),
        "questions_total": len(all_q),
        "questions_this_week": len(tw_qs),
        "questions_with_answers": sum(1 for q in all_q if q_by_slug[q]["answers"] > 0),
        "questions_old_week": len(old_qs),
        "questions_zero": len(zero_qs),
        "old_week_questions": [{"slug": q, "week_start": results[q].get("week_start"), "answers": q_by_slug[q]["answers"]} for q in old_qs],
        "zero_questions": [{"slug": q, "text": q_by_slug[q]["text"]} for q in zero_qs],
        "answers_total": answers_total,
        "answers_this_week": this_week["answers_total"],
        "models_per_question": 6,
        # 대표 숫자 = 이번 주(2026-12-27) 측정된 질문만
        "this_week": this_week,
        "overall": overall,
        "terms": this_week["terms"],
        "foreigner_answers": this_week["foreigner_answers"],
        "foreigner_answers_ex_foreign_question": this_week["foreigner_answers_ex_foreign_question"],
        "foreign_question_slug": foreign_q,
        "any_foreign_help_answers": this_week["any_foreign_help_answers"],
        "any_foreign_help_answers_ex_foreign_question": this_week["any_foreign_help_answers_ex_foreign_question"],
        "reservation_answers": this_week["reservation_answers"],
        "reservation_occurrences": this_week["reservation_occurrences"],
        "examples": this_week["examples"],
        "raw_fingerprint_sha256": raw_fingerprint,
        "raw_files": len([1 for meta, _ in raw if meta["path"] == "/questions/results"]),
        "reproduce": "python -m pipeline.fetch --rebuild && python -m pipeline.snapshot",
    }
    # 원본 응답 파일 해시 목록(재현 확인)
    files_hash = {}
    for meta_file in sorted(RAW.glob("*.meta.json")):
        meta = json.loads(meta_file.read_text(encoding="utf-8"))
        if meta["path"] == "/questions/results":
            data_file = meta_file.with_name(meta_file.name.replace(".meta.json", ".json"))
            files_hash[data_file.name] = hashlib.sha256(data_file.read_bytes()).hexdigest()
    findings["raw_file_sha256"] = files_hash

    # ── 8. 저장 ───────────────────────────────────────────────────────
    out_dir = SNAP / week_start
    out_dir.mkdir(parents=True, exist_ok=True)

    def dump(name, data):
        (out_dir / name).write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    meta_out = {
        "source": "GenRank.com API v2", "language": "ko", "scope": "national",
        "week_start": week_start, "week_label": week, "methodology_version": method_version,
        "generated_at": now_kst(),
        "counts": {
            "themes": len(themes_out), "themes_placeable": sum(1 for t in themes_out if t["placeable"]),
            "questions": len(all_q), "questions_this_week": len(tw_qs),
            "questions_old_week": len(old_qs), "questions_zero": len(zero_qs),
            "questions_with_answers": findings["questions_with_answers"],
            "answers": answers_total, "answers_this_week": this_week["answers_total"],
            "places": len(places),
            "places_unanimous": sum(1 for p in places if p["unanimous"]),
            "local_places": len(local_places),
            "places_all": len(places) + len(local_places),
            "villages_public_total": len(villages_raw),
            "villages_public_with_phone": sum(1 for v in villages_raw if (v.get("PHONE_NUMBER") or "").strip()),
            "villages_featured": len(villages),
            "categories_ranked": len(rankings),
        },
        "api_routes": [
            "GET /api/v2/runs?language=ko&weeks=3",
            "GET /api/v2/categories?language=ko&limit=1000",
            "GET /api/v2/categories/{key}/questions?language=ko&limit=200",
            "GET /api/v2/categories/{key}/rankings?language=ko&limit=60",
            "GET /api/v2/questions/results?language=ko&slugs=…",
        ],
        "public_data": {
            "villages": {
                "name": "전국농어촌체험휴양마을표준데이터",
                "portal": "https://www.data.go.kr/data/15013113/standard.do",
                "provider": "한국농어촌공사 · 지자체",
                "reference_date": (villages_raw[0].get("REFERENCE_DATE") if villages_raw else ""),
                "rows": len(villages_raw),
                "license": "공공데이터포털 표준데이터 (출처 표시)",
            }
        },
        "geocode": {"source": "nominatim (OpenStreetMap)", "license": "© OpenStreetMap contributors, ODbL", "cache": "data/geocode.json"},
    }
    dump("meta.json", meta_out)
    dump("themes.json", themes_out)
    dump("questions.json", questions)
    dump("places.json", places)
    dump("local_places.json", local_places)
    dump("villages.json", villages)
    dump("products.json", products)
    dump("findings.json", findings)

    print(json.dumps(meta_out["counts"], ensure_ascii=False))
    print("week", week, week_start, "fingerprint", raw_fingerprint[:16])
    print("terms", json.dumps(findings["terms"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
