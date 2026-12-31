"""코스 짜기 산식 — Python 판. static/planner.js 와 **같은 규칙·같은 결과**(테스트가 대조한다).

2026-12-31 전면 재설계: 현실 동선(권역·구역·섬 단독 블록·영업시간·이동시간·체크인/아웃·막차).

입력  days(1~14), pct({테마id:0~100}), avoid(bool), themes, places(메타 병합), villages, default_pct, regions

1) 정규화: 배정 가능한 테마(placeable)로 pct 를 합 1 로. 모두 0이면 기본 배분.
2) 장소 점수 s(p) = Σ_t pct[t] × w(p,t)  (농어촌 마을은 테마6 가중 0.55 고정)
3) 권역 배분(plan_blocks):
   - 1~2일: 서울만
   - 3~4일: 서울 (days-1) + 당일권역 1일(경기·인천 또는 강원, 점수 높은 쪽)
   - 5~7일: 서울 + 최대 1개 권역 (남은 일수만큼: 제주 2~3일 · 부산 2일 · 경기 1일 …)
   - 8~14일: 서울 + 최대 3개 권역(8~10일 3, 11~14일 4개 권역)
   - 섬(제주 min 2, 울릉도 min 3, 남해안 1)은 통째 블록으로만, 육지와 같은 날 섞지 않는다. 울릉도는 7일 이상만.
4) 구역(zone): 한 날은 반드시 한 구역 안에서만. 구역 안에서도 연속 장소 간 이동 ≤ 45분(대략 도보/대중교통 추정).
5) 하루 타임라인(분 단위):
   오전 09:30–11:30 · 점심 12:00–13:30 · 오후 14:00–17:00 · 체크인 15:00 이후 · 저녁 18:00–20:30 · 21:30 전 복귀
   - 첫날: 짐 맡기기 09:30, 오전 10:00~12:00
   - 권역 이동일: 08:30 체크아웃 → 전이(비행·KTX·버스·여객선) → 도착 후 점심·오후·저녁
   - 마지막 날: 09:00 오전 → 10:30~11:00 체크아웃 → 점심 → 오후 → 공항/역 이동(국내선 60분·KTX 20분 여유)
   - 종일 장소(설악산·한라산·에버랜드…)는 오전~오후를 통째로 채운다.
6) 영업시간: 확인된 곳(hours)만 시간표에 맞춘다(열기 전이면 늦춰 시작, 닫기 전이면 그 슬롯 후보에서 제외).
   확인 안 된 곳은 시간 제약 없이 넣되 화면에 'Hours & closed days: check map' 로 표시한다.
"""
from __future__ import annotations

import hashlib
import math

SLOT_KEYS = ["morning", "lunch", "afternoon", "dinner", "stay"]
FULL_KINDS = {"heritage", "attraction", "experience", "mountain", "themepark", "beach", "island", "village"}
MEAL_KINDS = {"food", "cafe"}
DINNER_KINDS = {"food"}
MAX_LEG_MIN = 45
VILLAGE_W6 = 0.75


def haversine(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def hhmm(s: str) -> int:
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def fmt(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def transit(km: float):
    """(mode, minutes) — 도보 1.2km 이하, 그 밖은 대중교통 추정(6분 대기 + 2분/km)."""
    if km <= 1.2:
        return "walk", max(3, int(round(km / 4.5 * 60)))
    return "transit", int(round(6 + 2.0 * km))


# ── 준비 ────────────────────────────────────────────────────────────────
def normalize_pct(pct: dict, themes: list, default_pct: dict) -> dict:
    placeable = [t["id"] for t in themes if t.get("placeable")]
    vals = {tid: max(0, int(round(float(pct.get(tid, pct.get(str(tid), 0)) or 0)))) for tid in placeable}
    total = sum(vals.values())
    if total <= 0:
        vals = {tid: int(default_pct.get(tid, 0)) for tid in placeable}
        total = sum(vals.values()) or 1
    return {tid: vals[tid] / total for tid in placeable}


def check_sig(days: int, pct: dict, avoid: bool) -> str:
    p = ".".join(str(int(pct.get(t, 0))) for t in range(1, 11))
    return f"d{days}-p{p}-a{1 if avoid else 0}"


def site_score(site: dict, pct_norm: dict) -> float:
    w = site.get("w", {})
    return sum(pct_norm.get(tid, 0.0) * float(w.get(str(tid), 0.0)) for tid in pct_norm)


def _wc(s: dict) -> int:
    return 9 if s["kind"] == "village" else 0


def usable(site: dict) -> bool:
    return site.get("duration") in ("half", "full", "meal", "stay") and site["kind"] not in ("hub", "stay")


def build_sites(places: list, villages: list, regions: dict) -> list:
    """places(메타 병합) + villages → 동선 후보 site 목록."""
    sites = []
    for p in places:
        if not p.get("zone"):
            continue
        sites.append({
            "id": p["id"], "slug": p["slug"], "name": p["name"], "name_en": p.get("name_en") or "",
            "zone": p["zone"], "region": regions["zones"][p["zone"]]["region"],
            "kind": p["kind"], "duration": p["duration"], "lat": p.get("lat"), "lon": p.get("lon"),
            "theme_ids": p.get("theme_ids", []), "w": p.get("w", {}),
            "unanimous": bool(p.get("unanimous")), "mention": int(p.get("mention_answers", 0)),
            "hours": p.get("hours"), "source": p.get("source") or "genrank", "village": None,
        })
    for v in villages:
        zone = v.get("zone")
        if not zone:
            continue
        sites.append({
            "id": v["id"], "slug": v["id"], "name": v["name"], "name_en": v.get("name_en") or "",
            "zone": zone, "region": regions["zones"][zone]["region"], "kind": "village", "duration": "half",
            "lat": v.get("lat"), "lon": v.get("lon"), "theme_ids": [6], "w": {"6": VILLAGE_W6},
            "unanimous": False, "mention": 0, "hours": None, "source": "public", "village": v,
        })
    return sites


# ── 권역 배분 ──────────────────────────────────────────────────────────
def region_affinity(pct_norm: dict, sites: list, regions: dict) -> dict:
    out = {}
    for rid in regions["regions"]:
        best = {}
        for s in sites:
            if s["region"] != rid or not usable(s):
                continue
            for tid in pct_norm:
                w = float(s["w"].get(str(tid), 0)) if s["kind"] != "village" else (VILLAGE_W6 if tid == 6 else 0)
                if w > best.get(tid, 0):
                    best[tid] = w
        out[rid] = round(sum(pct_norm[t] * best.get(t, 0) for t in pct_norm) + 0.03 * min(1.0, len(best) / 5), 6)
    return out


def _zone_active_days(zs, scores) -> int:
    """구역 하나에서 테마가 맞는(점수>0) 활동 장소로 채울 수 있는 날 수. 종일=1일, 반나절=2곳/일."""
    half = full = 0
    for s in zs:
        if scores.get(s["id"], 0.0) <= 0:
            continue
        if s["kind"] in MEAL_KINDS or s["kind"] == "stay":
            continue
        if s["duration"] == "half":
            half += 1
        elif s["duration"] == "full":
            full += 1
    return full + (half + 1) // 2


def region_caps(sites, scores, regions) -> dict:
    """권역별로 '테마가 맞는 장소'로 채울 수 있는 날 수(활동 > 식사만 > 숙소만 순)."""
    R = regions["regions"]
    zones = regions["zones"]
    by_zone = {}
    for s in sites:
        if usable(s):
            by_zone.setdefault(s["zone"], []).append(s)
    caps = {r: 0 for r in R}
    for z, zs in by_zone.items():
        r = zones[z]["region"]
        caps[r] = caps.get(r, 0) + _zone_active_days(zs, scores)
    for r in caps:
        if caps[r] > 0 or r not in R:
            continue
        meals = sum(1 for s in sites if s["region"] == r and usable(s) and s["kind"] in MEAL_KINDS and scores.get(s["id"], 0.0) > 0)
        stays = sum(1 for s in sites if s["region"] == r and s["kind"] == "stay" and scores.get(s["id"], 0.0) > 0)
        caps[r] = max((meals + 1) // 2, stays)
    return caps


def plan_blocks(days: int, pct_norm: dict, sites: list, regions: dict, scores: dict) -> list:
    """[(region_id, n_days)] — 선택한 테마 점수(affinity)와 '맞는 장소 수'로 권역을 고른다.

    - 1~2일: 가장 취향에 맞는 권역 하나 (섬은 최소 숙박일수를 채울 수 있을 때만).
    - 3~4일: 서울이 첫 권역이면 가까운 경기·강원 1일을 먼저 채운다(기존 동선 관례 유지).
    - 5~7일: 첫 권역은 절반, 남은 날이 섬(제주 2~3일) 범위에 딱 맞으면 섬 통째 블록.
    - 8일↑: 최대 4개 권역. 섬은 min~max 통째 블록. 울릉도는 7일 이상이고 취향 점수가 있을 때만.
    """
    R = regions["regions"]
    aff0 = region_affinity(pct_norm, sites, regions)
    aff = {r: round(aff0[r] + (0.12 if R[r].get("island") else 0), 6) for r in R}
    caps = region_caps(sites, scores, regions)

    def is_island(r):
        return bool(R[r].get("island"))

    def mn(r):
        return int(R[r].get("min_days", 1)) if is_island(r) else 1

    def mx(r):
        return int(R[r].get("max_days", caps[r])) if is_island(r) else caps[r]

    def max_alloc(r):
        # 섬은 max_days 까지. 단 울릉도는 장소 1곳이어도 3일(이동·귀국일 포함) 블록으로 잡는다.
        return mx(r) if r == "ulleungdo" else min(mx(r), caps[r])

    def eligible(r):
        c = caps.get(r, 0)
        if c <= 0:
            return False
        if r == "ulleungdo":
            return days >= 7 and aff0[r] >= 0.3
        if is_island(r) and (days < mn(r) or c < mn(r)):
            return False
        return True

    order = sorted([r for r in R if eligible(r)], key=lambda r: (aff[r], -R[r]["order"]), reverse=True)
    if not order:
        return [("seoul", days)]

    alloc = {}
    rem = days

    def give(r, n):
        nonlocal rem
        n = max(0, min(rem, int(n)))
        if n <= 0:
            return 0
        alloc[r] = alloc.get(r, 0) + n
        rem -= n
        return n

    p0 = order[0]
    want = days if days <= 2 else (days + 1) // 2
    if is_island(p0):
        give(p0, min(max_alloc(p0), max(mn(p0), want)))
    else:
        give(p0, min(caps[p0], want))

    max_regions = 2 if days <= 7 else (3 if days <= 10 else 4)
    # 3~4일 · 서울 출발이면 가까운 경기·강원 1일
    if days <= 4 and p0 == "seoul" and rem > 0:
        for r in order[1:]:
            if r in ("gyeonggi", "gangwon"):
                give(r, min(rem, int(R[r].get("typical", 1)), caps[r]))
                break
    # 5~7일: 남은 날이 딱 맞는 섬(제주 2~3일)이 있으면 통째 블록
    if 5 <= days <= 7 and rem > 0:
        for r in order[1:]:
            if is_island(r) and mn(r) <= rem <= max_alloc(r) and r not in alloc:
                give(r, rem)
                break
    # 다른 권역 하나씩 (육지 typical 일 · 섬 max일)
    for r in order[1:]:
        if rem <= 0 or len(alloc) >= max_regions:
            break
        if r in alloc:
            continue
        if is_island(r):
            blk = min(max_alloc(r), rem)
            if blk < mn(r):
                continue
            give(r, blk)
        else:
            give(r, min(int(R[r].get("typical", 1)), caps[r]))
    # 남은 날: 고른 권역 여유 → 새 권역 → 그래도 남으면 첫 권역
    guard = 0
    while rem > 0 and guard < 20:
        guard += 1
        progressed = False
        for r in list(alloc.keys()):
            room = max_alloc(r) - alloc.get(r, 0)
            if room > 0:
                give(r, room)
                progressed = True
                if rem <= 0:
                    break
        if rem <= 0:
            break
        for r in order:
            if r in alloc:
                continue
            if is_island(r):
                blk = min(max_alloc(r), rem)
                if blk < mn(r):
                    continue
                give(r, blk)
            else:
                give(r, min(caps[r], rem))
            progressed = True
            if rem <= 0:
                break
        if not progressed:
            break
    if rem > 0:
        alloc[p0] = alloc.get(p0, 0) + rem
    blocks = [(r, n) for r, n in alloc.items() if n > 0]
    blocks.sort(key=lambda x: R[x[0]]["order"])
    return blocks


# ── 슬롯·시간 ───────────────────────────────────────────────────────────
def _hours_fit(site: dict, slot: str, earliest: int, dur: int):
    """영업시간에 맞춘 시작 시각(분) 또는 None(그 슬롯에 못 넣음). hours 없으면 earliest 그대로."""
    h = site.get("hours")
    if not h:
        return earliest
    o, c = hhmm(h["open"]), hhmm(h["close"])
    br = h.get("break")
    if slot == "lunch":
        w0, w1 = o, (hhmm(br[0]) if br else c)
    elif slot == "dinner":
        w0, w1 = (hhmm(br[1]) if br else o), c
    else:
        w0, w1 = o, c
    s = max(earliest, w0)
    if s + dur > w1:
        return None
    return s


def _leg(prev, site):
    """prev → site 이동. 반환 (km(1자리), mode, minutes). prev 없으면 None."""
    if prev is None:
        return None
    if prev.get("lat") is None or site.get("lat") is None:
        return (None, "transit", 20)
    km = haversine(prev["lat"], prev["lon"], site["lat"], site["lon"])
    mode, mins = transit(km)
    return (round(km, 1), mode, mins)


def _candidate_pick(avail, slot, earliest, dur, prev, used, scores):
    """슬롯 하나에 넣을 최선의 후보 → (site, start, leg) 또는 None."""
    best = None
    for s in avail:
        if s["id"] in used:
            continue
        if scores.get(s["id"], 0.0) <= 0:
            continue          # 선택한 테마와 맞지 않는 곳(점수 0)은 코스에 넣지 않는다
        leg = _leg(prev, s) if prev is not None else None
        t0 = earliest
        if leg is not None:
            if leg[2] > MAX_LEG_MIN:
                continue
            t0 = max(earliest, prev["_end"] + leg[2])
        st = _hours_fit(s, slot, t0, dur)
        if st is None:
            continue
        sc = scores.get(s["id"], 0.0)
        key = (round(sc, 6), -s["mention"], -_wc(s), -len(s["name"]), s["name"])
        if best is None or key > best[0]:
            best = (key, s, st, leg)
    if best is None:
        return None
    return best[1], best[2], best[3]


def build_day_items(zone_sites, role, used, block_stay, scores, avoid, transfer, max_places=9, has_prev_stay=True, food_off=False, days_left=1):
    """하루 타임라인. 반환 (items, new_block_stay)."""
    avail = [s for s in zone_sites if not (avoid and s["unanimous"])]
    items = []
    prev = None
    cur = 570
    stay_note_needed = False

    def add_note(key, start, end, text_key):
        items.append({"key": key, "start": fmt(start), "end": fmt(end), "place_id": None, "text_key": text_key,
                      "km": None, "mode": None, "minutes": None, "dur_min": end - start, "full": False})

    placed_n = [0]

    def add_place(site, key, start, end, leg, full=False):
        nonlocal prev
        if key != "stay":
            placed_n[0] += 1
        site = dict(site)
        site["_end"] = end
        items.append({"key": key, "start": fmt(start), "end": fmt(end), "place_id": site["id"], "text_key": None,
                      "km": leg[0] if leg else None, "mode": leg[1] if leg else None, "minutes": leg[2] if leg else None,
                      "dur_min": end - start, "full": full})
        prev = site
        used.add(site["id"])

    if role == "arrival":
        add_note("arrive", 570, 590, "arrive")
        cur = 590
    elif role in ("travel_in", "travel_in_final"):
        add_note("checkout", 510, 520, "checkout")
        arr = 520 + int(transfer["minutes"])
        items.append({"key": "transfer", "start": fmt(520), "end": fmt(arr), "place_id": None, "text_key": "transfer",
                      "km": None, "mode": transfer["mode"], "minutes": int(transfer["minutes"]), "dur_min": int(transfer["minutes"]), "full": False})
        cur = arr
    elif role == "final":
        cur = 540 if has_prev_stay else 570
    # else normal: 09:30

    is_final = role in ("final", "travel_in_final")
    is_travel_in = role in ("travel_in", "travel_in_final")

    # ── 오전 / 종일
    morning_dur = 90 if (role == "final" and has_prev_stay) else 120
    if (not is_travel_in) or cur <= 600:   # 이동일도 10:00 전에 도착하면 오전 일정 가능
        halfs = [s for s in avail if s["duration"] == "half" and s["kind"] in FULL_KINDS]
        fulls = [s for s in avail if s["duration"] == "full" and s["kind"] in FULL_KINDS] if role not in ("final",) else []
        best_half = _candidate_pick(halfs, "morning", max(cur, 570) if role != "final" else 540, morning_dur, None, used, scores) if placed_n[0] < max_places else None
        best_full = _candidate_pick(fulls, "morning", max(cur, 570), 420, None, used, scores) if (role != "final" and placed_n[0] < max_places) else None
        if best_full and (not best_half or scores.get(best_full[0]["id"], 0) >= scores.get(best_half[0]["id"], 0)):
            site, st, _ = best_full
            add_place(site, "morning", st, st + 420, None, full=True)
            cur = st + 420
        elif best_half:
            site, st, _ = best_half
            add_place(site, "morning", st, st + morning_dur, None)
            cur = st + morning_dur
        elif role == "final" and placed_n[0] < max_places:
            # 귀국일: 반나절 장소가 없으면 종일 장소를 오전만(짧게) 보고 나온다
            fulls_f = [s for s in avail if s["duration"] == "full" and s["kind"] in FULL_KINDS]
            bf = _candidate_pick(fulls_f, "morning", max(cur, 540), morning_dur, None, used, scores)
            if bf:
                site, st, _ = bf
                add_place(site, "morning", st, st + morning_dur, None)
                cur = st + morning_dur

    if role == "final" and has_prev_stay:
        # 체크아웃 10:30~11:00 (그 이후 일정은 짐을 맡기거나 가지고 이동)
        co_start = max(cur, 630)
        add_note("checkout", co_start, co_start + 30, "checkout")
        cur = co_start + 30

    # ── 점심 (종일 장소가 오전~오후를 채운 날은 현장 점심 메모로 대신한다)
    full_selected = any(i["full"] for i in items)
    if not full_selected:
        meals = [s for s in avail if s["kind"] in MEAL_KINDS and s["duration"] == "meal"]
        lunch_earliest = max(720, cur)
        r = _candidate_pick(meals, "lunch", lunch_earliest, 90, prev, used, scores) if placed_n[0] < max_places else None
        if r:
            site, st, leg = r
            add_place(site, "lunch", st, st + 90, leg)
            cur = st + 90

    # ── 오후 (종일 장소가 오전을 채웠으면 건너뜀)
    if not full_selected:
        after_dur = 90 if role == "final" else 120
        afternoon_earliest = max(840, cur)
        halfs = [s for s in avail if s["duration"] == "half" and s["kind"] in FULL_KINDS]
        r = _candidate_pick(halfs, "afternoon", afternoon_earliest, after_dur, prev, used, scores) if placed_n[0] < max_places else None
        if r is None and placed_n[0] < max_places and ((not is_travel_in) or days_left <= 1):
            # 반나절 장소가 없으면 종일 장소를 3시간만(오후) — 단, 이 권역에 남은 날이 더 있으면
            # 그 종일 장소를 다음 날로 아껴 둔다(울릉도 3일 블록의 첫날 등).
            fulls2 = [s for s in avail if s["duration"] == "full" and s["kind"] in FULL_KINDS]
            r = _candidate_pick(fulls2, "afternoon", afternoon_earliest, 180, prev, used, scores)
            if r is not None:
                after_dur = 180
        if r:
            site, st, leg = r
            add_place(site, "afternoon", st, st + after_dur, leg)
            cur = st + after_dur
        if role in ("normal", "arrival") and prev is None:
            # 오전·오후가 모두 비었으면 이 구역에 쓸 근거가 적은 것
            pass

    # ── 숙박 (마지막 날·마지막 밤이 아닌 날만)
    stay_site = None
    if not is_final:
        stay_cands = [s for s in avail if s["kind"] == "stay"]
        need_start = max(900, cur)
        if block_stay is not None and block_stay["zone"] != zone_sites[0]["zone"] if zone_sites else False:
            pass
        stay_cands = sorted(stay_cands, key=lambda s: (-scores.get(s["id"], 0.0), -s["mention"], len(s["name"]), s["name"]))
        cand_sites = []
        if block_stay is not None:
            cand_sites.append(block_stay)
        for s in stay_cands:
            if block_stay is not None and s["id"] == block_stay["id"]:
                continue
            cand_sites.append(s)
        # 가장 먼저(check-in 가능한) 조건을 만족하는 숙소: 기존 블록 숙소 우선, 이동 45분 넘으면 그 구역 숙소
        pick = None
        for s in cand_sites:
            leg = _leg(prev, s)
            if leg is not None and leg[2] > MAX_LEG_MIN:
                continue
            st = max(need_start, 900 + (leg[2] if leg else 0))
            # 체크인은 15:00 이후
            st = max(st, 900)
            if prev is not None and leg is not None:
                st = max(st, prev["_end"] + leg[2])
            pick = (s, st, leg)
            break   # 후보는 점수 내림차순 — 조건(45분·체크인 15:00)을 만족하는 첫 숙소가 가장 좋은 숙소다
        if pick:
            s, st, leg = pick
            en = st + 20
            items.append({"key": "stay", "start": fmt(st), "end": fmt(en), "place_id": s["id"], "text_key": None,
                          "km": leg[0] if leg else None, "mode": leg[1] if leg else None, "minutes": leg[2] if leg else None,
                          "dur_min": 20, "full": False})
            stay_site = s
            site_copy = dict(s)
            site_copy["_end"] = en
            prev = site_copy
            cur = en

    # ── 저녁
    if not is_final:
        dinner_cands = [s for s in avail if s["kind"] in DINNER_KINDS and s["duration"] == "meal"]
        r = _candidate_pick(dinner_cands, "dinner", max(1080, cur), 90, prev, used, scores) if placed_n[0] < max_places else None
        if r:
            site, st, leg = r
            add_place(site, "dinner", st, st + 90, leg)
            cur = st + 90

    # ── 복귀(숙소까지)
    if stay_site is not None and not is_final:
        leg = _leg(prev, stay_site)
        if leg is not None and leg[0] is not None and prev is not None and prev["id"] != stay_site["id"]:
            ret = prev["_end"] + leg[2]
            add_note("return", ret, ret, "return")
            items.append(items.pop())  # keep dict with same fields
            items[-1].update({"km": leg[0], "mode": leg[1], "minutes": leg[2]})
            cur = ret
    if is_final:
        add_note("depart", max(cur, 900), max(cur, 900) + 30, "depart")

    # ── 빈 슬롯에는 '자유 시간 / 근거 없음' 노트를 남긴다(타임라인이 비지 않게, 정직하게)
    filled = {i["key"] for i in items}
    full_sel = any(i["full"] for i in items)
    notes = []
    if role != "final" and not is_travel_in and "morning" not in filled and not full_sel:
        notes.append(("morning", 570, 690, "free_morning"))
    if role == "final" and "morning" not in filled and not full_sel:
        notes.append(("morning", 540, 630, "free_morning"))
    if "lunch" not in filled:
        if full_sel:
            notes.append(("lunch", 720, 810, "lunch_onsite"))
        elif not (role == "travel_in" and cur > 810) and not (role == "travel_in_final" and cur > 810):
            notes.append(("lunch", max(720, 0), max(720, 0) + 60, "free_lunch_zero" if food_off else "free_lunch"))
    if "afternoon" not in filled and not full_sel:
        notes.append(("afternoon", 840, 900 if is_final else 960, "free_afternoon"))
    if "dinner" not in filled and not is_final:
        notes.append(("dinner", 1080, 1170, "free_dinner_zero" if food_off else "free_dinner"))
    if "stay" not in filled and not is_final:
        notes.append(("stay", 1030, 1050, "no_stay"))
    for key, st, en, tk in notes:
        if st <= 0:
            continue
        if tk == "lunch_onsite":
            st2 = 720
        else:
            # 이미 그 시간대에 일정이 있으면(예: 이동일 도착 지연) 시작을 뒤로
            st2 = st
            for it in items:
                if hhmm(it["end"]) > st2 and hhmm(it["start"]) < en and it["key"] not in ("checkout", "stay"):
                    st2 = max(st2, hhmm(it["end"]))
            if any(it["key"] == "depart" and hhmm(it["start"]) <= st2 for it in items):
                continue      # 출발 뒤에 '자유 시간' 메모를 붙이지 않는다
        if st2 + 20 > 1350:  # 22:30 이후로는 아무것도 잡지 않는다
            continue
        items.append({"key": key, "start": fmt(st2), "end": fmt(min(st2 + 20, 1350)), "place_id": None, "text_key": tk,
                      "km": None, "mode": None, "minutes": None, "dur_min": 20, "full": False})
    items.sort(key=lambda i: (hhmm(i["start"]), 0 if i["place_id"] or i["key"] in ("transfer", "checkout", "arrive") else 1))

    new_block_stay = stay_site if stay_site is not None else block_stay
    return items, new_block_stay


# ── 본체 ────────────────────────────────────────────────────────────────
def build_course(days: int, pct: dict, avoid: bool, themes: list, places: list, villages: list,
                 default_pct: dict, regions: dict) -> dict:
    days = max(1, min(14, int(days)))
    sites = build_sites(places, villages, regions)
    pct_norm = normalize_pct(pct, themes, default_pct)
    placeable = [t["id"] for t in themes if t.get("placeable")]
    scores = {s["id"]: round(site_score(s, pct_norm), 6) for s in sites}
    sites_plan = [s for s in sites if not (avoid and s["unanimous"])]
    food_off = pct_norm.get(4, 0.0) <= 0
    blocks = plan_blocks(days, pct_norm, sites_plan, regions, scores)
    R = regions["regions"]
    zones_of = {}
    for zid, z in regions["zones"].items():
        zones_of.setdefault(z["region"], []).append(zid)

    by_zone = {}
    for s in sites:
        by_zone.setdefault(s["zone"], []).append(s)

    used = set()
    itinerary = []
    day_no = 0
    prev_region = None
    prev_had_stay = False
    for bi, (rid, nd) in enumerate(blocks):
        block_stay = None
        zone_used = {}
        # 블록 안에서 장소를 하루에 너무 몰아 쓰지 않도록 쿼터(남은 장소 ÷ 남은 날)
        M = sum(1 for s in sites_plan if s["region"] == rid and usable(s) and s["kind"] != "stay" and scores.get(s["id"], 0.0) > 0)
        quota = max(1, min(4, (M + nd - 1) // nd)) if nd > 0 else 4
        for di in range(nd):
            day_no += 1
            if day_no == days and bi == 0 and nd == 1 and days == 1:
                role = "final"
            elif day_no == 1:
                role = "arrival"
            elif day_no == days and bi > 0 and di == 0:
                role = "travel_in_final"
            elif day_no == days:
                role = "final"
            elif bi > 0 and di == 0:
                role = "travel_in"
            else:
                role = "normal"
            transfer = None
            if role in ("travel_in", "travel_in_final"):
                tr = R[rid]["transfer"]
                transfer = {"mode": tr["mode"], "minutes": int(tr["minutes"]), "from": prev_region, "to": rid}
            # 구역 고르기: 남은 후보의 최고 점수 순으로 시험해 보고, 그 날 실제로 장소가 ≥1개 잡히는 첫 구역을 쓴다
            zc = []
            for zid in zones_of.get(rid, []):
                zs = [s for s in by_zone.get(zid, []) if s["id"] not in used and not (avoid and s["unanimous"])]
                if not zs:
                    continue
                top = max(scores.get(s["id"], 0) for s in zs)
                zkey = (round(top * (1.0 if zid not in zone_used else 0.55), 6), len(zs), -zones_of[rid].index(zid))
                zc.append((zkey, zid, zs))
            zc.sort(key=lambda x: x[0], reverse=True)
            if not zc:
                zone = zones_of.get(rid, ["?"])[0]
                items, block_stay = build_day_items([], role, used, block_stay, scores, avoid, transfer, quota, prev_had_stay, food_off, nd - di)
            else:
                fallback = None
                for _, zid, zs in zc:
                    used_try = set(used)
                    items_try, stay_try = build_day_items(zs, role, used_try, block_stay, scores, avoid, transfer, quota, prev_had_stay, food_off, nd - di)
                    n_places = sum(1 for i in items_try if i["place_id"] and i["key"] != "stay")
                    n_all = sum(1 for i in items_try if i["place_id"])
                    if fallback is None:
                        fallback = (zid, items_try, stay_try, used_try)
                    if n_places > 0 or n_all > 0:
                        zone, items, block_stay, used = zid, items_try, stay_try, used_try
                        break
                else:
                    zone, items, block_stay, used = fallback
            zone_used[zone] = zone_used.get(zone, 0) + 1
            itinerary.append({
                "day": day_no, "region": rid, "zone": zone, "role": role, "transfer": transfer, "items": items,
            })
            prev_had_stay = any(i["key"] == "stay" and i["place_id"] for i in items)
        prev_region = rid

    sig_src = "|".join(
        f"{d['day']}:" + ",".join(f"{i['key']}/{i.get('place_id')}/{i['start']}" for i in d["items"]) for d in itinerary
    )
    sig = hashlib.sha1(f"{check_sig(days, {t: int(round(pct_norm.get(t, 0) * 100)) for t in placeable}, avoid)}|{sig_src}".encode()).hexdigest()[:10]
    return {
        "days": days,
        "pct_norm": {str(k): round(v * 100, 1) for k, v in pct_norm.items()},
        "blocks": [{"region": r, "days": n} for r, n in blocks],
        "itinerary": itinerary,
        "sig": sig,
        "share": check_sig(days, {t: int(round(pct.get(t, pct.get(str(t), 0)) or 0)) for t in range(1, 11)}, avoid),
    }


# ── 설정 읽기·병합 ───────────────────────────────────────────────────────
def load_config(root):
    import yaml
    from pathlib import Path
    root = Path(root)
    regions = yaml.safe_load((root / "config" / "regions.yml").read_text(encoding="utf-8"))
    meta = yaml.safe_load((root / "config" / "place_meta.yml").read_text(encoding="utf-8"))["places"]
    return regions, meta


def enrich(places: list, villages: list, regions: dict, meta: dict):
    """place 에 zone/kind/duration/hours·hours_note 병합, village 에 zone·region 부여."""
    out = []
    anchor_zone = {}
    for p in places:
        m = meta.get(p["slug"], {})
        q = dict(p)
        q["zone"] = m.get("zone") or p.get("zone")
        q["kind"] = m.get("kind") or p.get("kind")
        q["duration"] = m.get("duration") or p.get("duration")
        q["hours"] = m.get("hours")
        q["hours_note_ko"] = m.get("hours_note_ko")
        q["hours_note_en"] = m.get("hours_note_en")
        out.append(q)
        if p.get("zone") or q["zone"]:
            anchor_zone[p["id"]] = q["zone"]
    via = []
    for v in villages:
        q = dict(v)
        z = None
        if v.get("sido", "").startswith("제주"):
            z = "jeju-west" if float(v["lon"]) < 126.6 else "jeju-east"
        else:
            z = anchor_zone.get(v["anchor"])
        if z and z.startswith("seoul-"):
            z = None   # 서울 구역 앵커에 붙은 경기 마을은 '서울' 코스로 넣지 않는다(농어촌 테마는 서울 밖에서)
        q["zone"] = z
        q["region"] = regions["zones"].get(z, {}).get("region") if z else None
        via.append(q)
    return out, via
