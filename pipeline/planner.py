"""코스 짜기 산식 — Python 판. static/planner.js 와 같은 규칙(테스트가 둘의 결과를 대조한다).

입력: days(1~14), pct({테마id: 0~100}), avoid(bool, 'AI 1등 피하기')
1) 배정 가능한 테마(placeable)만으로 pct 를 정규화(모두 0이면 기본 배분).
2) 슬롯 = days × 3. 최대잔여법으로 테마별 슬롯 수를 배정(동률이면 테마 번호 작은 쪽).
3) 슬롯 순서를 하루 3칸에 라운드로빈으로 펼침: 하루 d 의 s번째 칸 = 슬롯[s*days + d].
4) 하루 안에서 장소를 고를 때: 같은 날 이미 고른 곳과 35km 이내면 가중치 그대로,
   90km 이내 0.35배, 그 밖 0.12배(좌표 없는 곳 0.5배). avoid 면 만장일치(unanimous) 장소 제외.
   그 테마 장소가 떨어지면 남은 슬롯이 있는 다음 테마(배정 많은 순)에서 채운다.
"""
from __future__ import annotations

import hashlib
import math

SLOTS_PER_DAY = 3


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def normalize_pct(pct: dict, themes: list, default_pct: dict) -> dict:
    placeable = [t["id"] for t in themes if t.get("placeable")]
    vals = {tid: max(0, int(round(float(pct.get(tid, pct.get(str(tid), 0)) or 0)))) for tid in placeable}
    total = sum(vals.values())
    if total <= 0:
        vals = {tid: int(default_pct.get(tid, 0)) for tid in placeable}
        total = sum(vals.values())
    return {tid: vals[tid] / total for tid in placeable}  # 0..1


def allocate_slots(slots: int, pct_norm: dict) -> dict:
    """최대잔여법. 반환: {tid: 슬롯 수} (합 = slots)."""
    raw = {tid: slots * v for tid, v in pct_norm.items()}
    base = {tid: int(math.floor(x + 1e-9)) for tid, x in raw.items()}
    rem = slots - sum(base.values())
    order = sorted(raw.keys(), key=lambda t: (-(raw[t] - base[t]), t))
    for i in range(rem):
        base[order[i % len(order)]] += 1
    return base


def slot_theme_sequence(alloc: dict) -> list:
    seq = []
    for tid in sorted(alloc.keys()):
        seq.extend([tid] * alloc[tid])
    return seq


def check_sig(days: int, pct: dict, avoid: bool) -> str:
    p = ".".join(str(int(pct.get(t, 0))) for t in range(1, 11))
    return f"d{days}-p{p}-a{1 if avoid else 0}"


def build_course(days: int, pct: dict, avoid: bool, themes: list, places: list, default_pct: dict) -> dict:
    days = max(1, min(14, int(days)))
    pct_norm = normalize_pct(pct, themes, default_pct)
    placeable = [t["id"] for t in themes if t.get("placeable")]
    slots = days * SLOTS_PER_DAY
    alloc = allocate_slots(slots, pct_norm)
    seq = slot_theme_sequence(alloc)

    by_theme = {}
    for t in themes:
        tid = t["id"]
        ps = [p for p in places if tid in p.get("theme_ids", [])]
        ps.sort(key=lambda p: (-float(p["w"].get(str(tid), 0)), -int(p.get("mention_answers", 0)), p["name"]))
        by_theme[tid] = ps

    used = set()
    day_lists = [[] for _ in range(days)]
    grid = [[None] * SLOTS_PER_DAY for _ in range(days)]
    # 라운드로빈으로 칸 채우기
    for d in range(days):
        for s in range(SLOTS_PER_DAY):
            idx = s * days + d
            tid = seq[idx] if idx < len(seq) else None
            grid[d][s] = tid

    for d in range(days):
        chosen = []
        for s in range(SLOTS_PER_DAY):
            tid = grid[d][s]
            if tid is None:
                continue
            place = pick_place(tid, chosen, by_theme, used, avoid)
            if place is None:
                # 이 테마는 남은 곳이 없다 → 배정이 많은 순서의 다른 테마에서
                for alt in sorted(alloc.keys(), key=lambda t: (-alloc[t], t)):
                    place = pick_place(alt, chosen, by_theme, used, avoid)
                    if place is not None:
                        tid = alt
                        break
            if place is None:
                continue
            used.add(place["id"])
            chosen.append(place)
            day_lists[d].append({"place_id": place["id"], "theme_id": tid})

    sig_src = "|".join(
        f"{d}:" + ",".join(f"{x['theme_id']}/{x['place_id']}" for x in day) for d, day in enumerate(day_lists)
    )
    sig = hashlib.sha1(f"{check_sig(days, {t: int(round(pct_norm.get(t, 0) * 100)) for t in placeable}, avoid)}|{sig_src}".encode()).hexdigest()[:10]
    return {
        "days": days,
        "pct_norm": {str(k): round(v * 100, 1) for k, v in pct_norm.items()},
        "alloc": {str(k): v for k, v in alloc.items()},
        "itinerary": day_lists,
        "sig": sig,
        "share": check_sig(days, {t: int(round(pct.get(t, pct.get(str(t), 0)) or 0)) for t in range(1, 11)}, avoid),
    }


def pick_place(tid, chosen, by_theme, used, avoid):
    best = None
    best_score = -1.0
    for p in by_theme.get(tid, []):
        if p["id"] in used:
            continue
        if avoid and p.get("unanimous"):
            continue
        w = float(p["w"].get(str(tid), 0))
        factor = 1.0
        if chosen:
            dists = []
            for c in chosen:
                if c.get("lat") is None or p.get("lat") is None:
                    continue
                dists.append(haversine(c["lat"], c["lon"], p["lat"], p["lon"]))
            if dists:
                dmin = min(dists)
                factor = 1.0 if dmin <= 35 else (0.35 if dmin <= 90 else 0.12)
            else:
                factor = 0.5
        score = (w + 0.001) * factor
        if score > best_score:
            best_score = score
            best = p
    return best
