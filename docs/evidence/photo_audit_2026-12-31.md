# 사진 검수 기록 — 2026-12-31 (Ten Flavors 재구축)

원칙: **실제 한국 장소 사진(검수 통과) 아니면 타이포 카드.** 해외 사진·엉뚱한 음식/장소 사진으로 대신 채우지 않는다.

## 결과
- 장소 이미지 합계 536: 실제 사진 **62** (기존 검수 37 + 신규 25) · 타이포 카드 **474**. 농어촌 마을 250곳은 모두 타이포 카드.
- 2026-12-31 최종 감사(교체 제출 직전): 신규 사진 중 2장을 카드로 교체 — `남산`(CCTV·자물쇠 사진 → MOUNTAIN 카드), `건국대학교 박물관`(옆 병원 건물 사진 → MUSEUM·EXPERIENCE 카드). 둘 다 `scripts/build_place_images.py` `REJECT` 에 추가.
- 폐기한 기존 '대표 사진' 9장(해외): `_rep-food`(Hansik·중국?), `_rep-fishing`(Ha Long Bay, 베트남), `_rep-rural`(Ötlingen, 독일), `_rep-beach`(Wada beach, 일본), `_rep-themepark`(Disney Magic Kingdom, 미국) 등 → 전부 삭제, 한국어 타이포 카드로 대체.
- 기존 사진 38장 눈 검수: 37장 통과(장소 일치·한국), 1장 폐기(국립과천과학관 ← K-EMU 기차 사진).
- 신규 후보 35장 눈 검수: 27장 통과, 8장 폐기 → 카드 대체:
  - 국립과천과학관(K-EMU 기차, 위키 요약), DDP(인파 — 식별 불분명), Songdo Central Park Hotel(공원 사진), Busan Business Hotel(부산역 간판), 풍남문×2(어두운 사진), 창경궁(버스정류장 사진), 마로니에공원(거리 전경).
- 신규 사진 규칙: ① 한국어 위키백과 문서 좌표 ≤3km ② Commons 지오서치 이름 일치 + 파일 GPS ≤0.8km ③ OSM `wikimedia_commons` 태그. 라이선스는 CC BY/BY-SA/CC0/PD/KOGL 1유형만.

## 검수 이미지
- 신규 사진 27장: `docs/evidence/photo_audit_new_2026-12-31.jpg`
- 기존 사진 37장: `docs/evidence/photo_audit_existing_2026-12-31.jpg`
- 타이포 카드 예시: `docs/evidence/photo_audit_cards_2026-12-31.jpg`

자동 시험: `tests/test_site.py::test_photo_policy_no_foreign_or_wrong_standins` — `photo` 는 `verified_korea=true`·Wikimedia Commons 출처 필수, `card` 는 `Representative photo · typographic card (not a photo of this place)` 문구 필수, `_rep-*.webp` 0장.
