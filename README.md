# 열 가지 한국 · Ten Flavors — AI가 추천한 한국, 외국인은 정말 갈 수 있나

**배포** https://k198km-hue.github.io/genrank-korea-route/ (기본 **English** · 한국어는 우상단 `KO` → `/ko/`) · **저장소** https://github.com/k198km-hue/genrank-korea-route · GenRank.com 개발·영상 공모전 2027 개발 트랙 (2026-12-31 · 김남진 · 아이비) · 출처: GenRank.com · 공공데이터포털(한국농어촌공사) · 로컬 장소·좌표 © OpenStreetMap contributors (ODbL) · 지도 Leaflet 1.9.4 + OpenStreetMap 타일 · 글꼴 **맑은 고딕(Malgun Gothic) 우선** (웹폰트 없음)

> **여는 순간(기본 English)** — 한국행 항공권을 끊고 출발 전 저녁, 한국어를 못 해 "한국 어디 가?"를 AI에게 물으면 뻔한 곳만 나와 맘에 안 드는 외국인 여행자. 열자마자 **3일 기본 코스**가 나오고, 기간(1~14일)과 **10가지 취향 % 슬라이더**를 바꾸면 **현실 동선**(권역·구역·영업시간·이동시간·체크인/아웃·막차)이 바로 다시 짜입니다. 각 장소 옆에 GenRank.com 원문·AI 언급률·**확인한 영업시간**(또는 "Hours & closed days: check map")이 붙고, 농어촌 마을은 **공공데이터 실제 전화번호·1330·큰 글씨 한국어 통화 카드**(Show-to-staff)를 병기합니다.

**실측 발견** — 이번 주(2026-12-27) GenRank.com 한국어 질문 **87개 · AI 답변 522건**: **'통역' 0 · '1330' 0 · '영어' 2 · '외국인' 17**(11건은 질문 자체가 외국인) → [`/finding/`](https://k198km-hue.github.io/genrank-korea-route/finding/).

## 첫 화면 — 데스크톱 1440×900 · 휴대폰 390×844 (실화면, Playwright 캡처)

| 데스크톱 1440×900 — 왼쪽 61.8% 회전 영상(4클립) · 오른쪽 38.2% 잉크 패널 (`screenshots/desktop-home.png`) | 휴대폰 390×844 — 세로 38.2% 영상 밴드 · 61.8% 패널, 첫 화면에 기본 코스 (`screenshots/mobile-home.png`) |
|---|---|
| ![데스크톱 첫 화면](screenshots/desktop-home.png) | ![휴대폰 첫 화면](screenshots/mobile-home.png) |

| 1일차 타임라인 — 영업시간·이동거리·시각 (`screenshots/desktop-day1.png`) | 휴대폰 코스 스크롤 (`screenshots/mobile-result.png`) | 일정 1장 PNG (`screenshots/route-card.png`) |
|---|---|---|
| ![1일차 타임라인](screenshots/desktop-day1.png) | ![모바일 코스](screenshots/mobile-result.png) | ![PNG 카드](screenshots/route-card.png) |

*(그 밖: `desktop-result.png` · `desktop-call-1330.png` · `mobile-day1.png` · `mobile-call-1330.png` · `mobile-home-ko.png` · `desktop-day1-with-photos.png` · `mobile-day1-with-photos.png` · `qa-rural-100.png` · `qa-hiking-100.png` · `desktop-transit-taxi-guide.png` · `desktop-home-getting-around.png`)*

## 🔴 수정 전 → 수정 후 (남진님 라이브 검수 지적 → 전면 재설계)

| | 수정 전 (지적) | 수정 후 (2026-12-31 재설계) |
|---|---|---|
| 1일차(기본 3일) | 몽탄(서울 삼각지) → **울릉도** → 토요코인(부평) | **DAY 1 서울(종로·중구·용산)**: 09:50 National Museum of Korea → 12:00 Mongtan → 14:00 Jongmyo → 18:00 Uraeok → 16:09 숙소(같은 권역, 체크인 15:00 이후) |
| 2일차 | 밍글스(압구정) → **제주도** | **DAY 2 서울(강남·송파)**: 09:30 Achasan → 12:00 Jungsik → 14:00 Coex Aquarium → 18:00 Mingles |
| 3일차 | — | **DAY 3 경기·인천(과천·수원)**: 08:30 체크아웃 → 08:40~09:40 전철 이동 → 09:40 Suwon Hwaseong → 14:00 Gwacheon Nat'l Science Museum → 16:00 공항·역 출발(국내선 60분 여유) |
| 권역 | 35km·90km 가중치뿐 → 섬·타 도시 섞임 | **한 날은 한 구역(zone) 안에서만**. 서울 15km 내외(실측 최대 15.0km) · 지방 60km 이하 · 연속 장소 이동 ≤45분(6분+2분/km 추정) |
| 울릉도 | 1일차에 섞임 | **3일 단독 블록(travel_in → 종일 울릉도 → 귀국)** · 7일 이상 + 농어촌 취향 30%↑ 일 때만 · 1~5일 여정에는 없음 |
| 제주 | 하루에 섞임 | **2일 이상 단독 블록** (예: 7일 기본 = 서울 4일 + 제주 3일: 도착→아쿠아플라넷 / 한라산 종일 / 협재·저지마을→공항) |
| 체험·장거리 산 | 따로 처리 없음 | 체험마을·설악산·한라산·지리산·에버랜드 등은 **반나절·종일 슬롯**(종일은 오전~오후 7시간) · 그날은 그 구역 안에서만 식사·숙박 |
| 숙소 | 압구정 먹고 부평 토요코인 | **그날 일정과 같은 권역(서울 블록이면 서울 호텔, 부산이면 부산 호텔)** · 그 권역에 숙소 근거가 없으면 "No GenRank hotel — book locally" 정직 표시 |
| 영업시간 | 없음 | 대표 16곳 **실제 확인값**(출처·확인일 2026-12-31): 밍글스(화~토 12–15/18–22 · 월·일 휴무), 정식당(12–15/17:30–22 · LO 13:15/19:15), 우래옥(화~일 11:30–21 · 월 휴무 · 2층 14–17 브레이크), 몽탄(매일 12–22), 금돼지식당(11:30–23), 성심당(08–22), 태극당(08–21), 이성당, 경복궁(화 휴궁 09–17), 창덕궁(월 휴관 09–17:30), 종묘(화 휴관), 국립중앙박물관(09:30–17:30·수·토 21시), N서울타워(10–22:30), 롯데월드(10–21), 에버랜드(10–19). **나머지는 지어내지 않고 "Hours & closed days: check map"** · 남영돈은 자료가 서로 달라 "확인 필요"로 표시 |
| 이동 | 직선 km만 | 구간마다 **→ 1.7 km · 9 min · transit**(도보 ≤1.2km, 그 밖 6분+2분/km) + 권역 이동일은 **KTX 2h10m·항공 1h10m·여객선 3h 등 전이 문장** |
| 호텔 | 없음 | **체크인 15:00 이후 · 체크아웃 11:00 이전**(마지막 날 09:00 오전 → 10:30–11:00 체크아웃 → 점심 → 오후 → 출발). 첫날 09:30 "짐 맡기기" 안내 |
| 막차 | 없음 | 하루 일정은 **22:30 전 종료**(실측 최대 20:00 전후) · "서울 지하철 05:30~23:30(일부 24:00)" 권역별 안내 문구 |
| 노선 | — | 1~2일 서울만 · 3~4일 서울+경기/강원 1일 · 5~7일 서울+제주/부산 등 1권역(이동일 명시) · 8~14일 서울→경기·전라·경북→부산→제주 순서(최대 4권역, 지그재그 없음) |

## 언어·디자인·영상 (2차 지시)

- **기본 English**: `/` = English(`<html lang="en">`), `/ko/` = 한국어. 히어로 카피·버튼·슬라이더·폭로 배너·타임라인·푸터 모두 영문 기본. Show-to-staff 카드(`/ko/call/…`)와 TTS 통화 스크립트는 의도적으로 **English 안내 + 큰 글씨 Korean**(듣기 ko-KR).
- **히어로 영상 4클립 회전**: ① 한옥 골목 3대 가족(AI 영상 8초) ② 서울 야경·남산 ③ 설악산 일출 ④ 야시장 음식 — 8초마다 1.1초 크로스페이드, 두 `<video>` 레이어로 교체. `prefers-reduced-motion`·`saveData`·`onerror` → 포스터 폴백. ②③④는 AI 이미지에 Ken-Burns 왕복 줌(8초 무한루프) — 영상 생성 도구 레이트리밋 시절 코드로 제작(`scripts/make_hero_stills.py`, S3 스틸은 `assets/hero_src_2..4.png`).
- **에디토리얼 리디자인**: 종이(#F7F5EF)·잉크(#14161A)·벽돌(#B4472A) 1포인트, 넉넉한 여백(섹션 36~76px), 라운드 태그·구분선 타임라인, 유리·보라 그라데이션·이모지 없음.
- **맑은 고딕 우선**: `font-family:"Malgun Gothic","맑은 고딕","Apple SD Gothic Neo","Segoe UI","Noto Sans KR","Noto Sans CJK KR",system-ui,sans-serif` · 제목 자간 -.03em·행간 1.12, 본문 1.58, 숫자 `tabular-nums`. Pretendard woff2 제거(요청 0).

## 실측 숫자 (2026-12-31 전면 재구축 후)

| 항목 | 수치 |
|---|---|
| GenRank 질문 / AI 답변 | **109개(이번 주 87) / 598건(이번 주 522, 6개 모델)** — 질문 67→109, 답변 376→598 |
| 장소 총 수 | **Before 70 → After 786곳**: GenRank AI 추천 **160곳**(70→) · OpenStreetMap 로컬 검증 **376곳**(신규) · 농어촌체험휴양마을 **250곳**(56→, 공공데이터 1,261행·전화번호 686) |
| 만장일치 | 38곳 (AI 추천 160곳 중) |
| 발견 | 이번 주 522건 중 ‘통역’ 0 · ‘1330’ 0 · ‘영어’ 2 · ‘외국인’ 17 |
| 동선 데이터 | 구역 34개 · 권역 12개(대구·광주 신설) · 영업시간 확인 16곳 |
| 사진 | 장소 536장 = 실제 한국 사진 **62**(검수) + 한국어 타이포 카드 **474**(‘Representative photo · typographic card’) · 마을 카드 250장 · 해외 대표 사진 **0장** |
| 지도 | Leaflet 1.9.4 + OSM 타일 (자체 호스팅 JS/CSS) · DAY별 색 핀·이동 선·DAY 필터·핀 클릭→타임라인 이동 |
| 정적 쪽 | **2,029쪽** · og 2,022장 · sitemap 2,028 URL |
| 시험 | **pytest 43 passed** (하드룰 252케이스 + 확충·사진 정책·Leaflet·8테마 100% 시험) · **Playwright QA 56/56** (지도·슬라이더 8테마·모바일 포함) |
| 영상 | 클립1 webm 1,055KB / mp4 1,632KB · 클립2~4 webm 171~248KB · 480본 47~56KB · poster 78~110KB |
| 실측 | 제목 대비 17.19:1 · 본문 13.87:1 · 강조 5.42:1 · CLS 0.0 · 첫 화면(900px)에 기간·슬라이더·3일 요약 (하단 885px) · 히어로 0.6180/0.3820 |

## 🔥 2026-12-31 전면 재구축 (남진님 라이브 검수 반영)

1. **엉뚱한 대표 사진 0건** — 해외 대표 사진 9장(독일 마을·베트남 수상가옥·일본 해변·미국 성 등) 삭제. 실제 한국 장소 사진은 **눈으로 검수**한 62장만(`data/place_images.json` `verified_korea=true`, 출처 Wikimedia Commons). 사진이 없으면 **한국어 이름+지역 타이포 카드**로 만들고 `Representative photo · typographic card (not a photo of this place)`라고 명시. 검수에서 거른 사진(국립과천과학관 기차 사진, 부산역 간판, 버스정류장 등)은 카드로 대체. 기록: `docs/evidence/photo_audit_2026-12-31.md`.
2. **한국 실제 데이터 대폭 확충 (70 → 786곳)**
   - GenRank 추가 질문 42개를 더 받아(67→109 질문, 376→598 답변) AI 추천 장소 70→**160곳** (체인·프랜차이즈·해외 오매칭은 제외 목록으로 걸러냄).
   - **OpenStreetMap 로컬 검증 376곳** (`pipeline/fetch_local_osm.py` → `data/local_osm/raw`, `pipeline/local_db.py`): 식당 93 · 카페 39 · 바 18 · 박물관 62 · 미술관 18 · 유적 33 · 명소 30 · 공원 14 · 쇼핑몰 12 · 테마파크·동물원·아쿠아리움 26 · 호텔 31. 상호·주소·전화·홈페이지·영업시간 태그가 실제로 있는 곳만, 구역별 상한 안에서 선별. 배지 **한국 공식 데이터 / Local verified** 로 AI 추천과 구분하고, 테마 점수는 업종 적합도(≤0.30)로 낮춰 AI 추천이 우선하게 함.
   - 농어촌 마을 56→**250곳** (공공데이터 실제 전화번호).
3. **Leaflet + OpenStreetMap 실제 인터랙티브 동선 지도** — 홈·코스 페이지의 코스 위에 지도. DAY별 색 핀(번호), 이동 선, DAY 필터 단추, 핀 클릭 → 타임라인 카드로 스크롤·강조, 모바일 320px 높이. 타일 © OpenStreetMap contributors.
4. **슬라이더 8개 테마 100% 실제 조작 검증** — Playwright 가 키보드로 슬라이더를 움직여 8테마 각각 빈 껍데기 없는 코스(하루 ≥1곳·전체 ≥3곳·테마 맞는 곳만)로 바뀌는 것을 확인. `음식 0%`면 식당·카페·바를 넣지 않음(로컬 포함). 숙소 선택 버그(가장 낮은 점수 숙소를 고르던 것)를 Python·JS 동시에 수정(최고 점수 숙소 우선).
5. 교통카드·택시 가이드 유지. **2026-12-31 GenRank 0993 교체 제출 완료 · YouTube 공개 업로드 완료** — 시연 영상 https://youtu.be/EjiPoxwje8E (1920×1080 · 58.6초 · `demo/ten-flavors-final-60s.mp4`) · 썸네일 `demo/ten-flavors-final-thumb.jpg`

## 실행 (5단계)

```bash
cd work/money-making/genrank-korea-route
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
export GENRANK_API_KEY=grk_…            # 캐시가 있으면 없어도 build 가능(키는 환경변수에만)
python -m pipeline.fetch && python -m pipeline.snapshot   # GenRank API v2 (캐시 재사용) → data/snapshot
python build.py                          # dist/ 354쪽 + sitemap + og (config/regions.yml · place_meta.yml 사용)
python -m http.server 8000 -d dist       # 검사: python -m pytest -q · python tests/qa_playwright.py
```

**동선 규칙은 `config/regions.yml`(권역·구역·전이 시간·대중교통 안내)과 `config/place_meta.yml`(장소별 zone·kind·duration·검증된 hours)에 데이터로 있다.**
알고리즘은 `pipeline/planner.py`(SSR) 와 `static/planner.js`(브라우저) — **같은 결과**(QA가 6케이스 sig·일정 전수 대조).

## 🔧 2차 수리 5가지 (2026-12-31 라이브 검수 반영)

1. **슬라이더 → 코스 반영 수리** — 점수 0인(테마가 맞지 않는) 장소를 후보에서 제외하고, 권역을 '취향 점수 + 맞는 장소 수'로 고릅니다. `음식 0%`면 GenRank 식당을 넣지 않고 `Free meal break (food theme set to 0%)` 메모, `농어촌 100%`면 1일도 통영·제주 등 농어촌체험휴양마을 코스로 즉시 바뀌고 7일↑이면 울릉도 3일 블록 포함. 활성 테마 8개 각각 100%를 Playwright가 **실제 슬라이더 키보드 조작**으로 확인.
2. **AI 인용문 앞줄 혼입 수정** — 인용문을 장소 이름이 나온 자리부터 문장 단위로 자름(다음 번호 항목·줄바꿈을 넘지 않음). `몽탄` 인용문은 `몽탄 (서울 용산) …`으로 시작하며 앞 순위 돈까스집 문장이 섞이지 않음. 전체 70곳·hits 인용문 전수 시험.
3. **Getting Around Korea (교통카드·대중교통) 가이드** — `/guide/` · `/ko/guide/` + 홈 섹션(`#getting-around`), 각 날짜 대중교통 줄에서 `#transit` 링크. T-money(구입·현금 충전·탭 인/아웃·30분 환승·환불), WOWPASS(발급 6,000원·T-money 이중 잔액), 기후동행카드 단기권(1일 5,000원~7일 20,000원·카드 3,000원·2026-10-01 범위 축소), 네이버지도·카카오맵 영문.
4. **택시 가이드(외국인 전용)** — k.ride · Kakao T · Uber · 길에서 잡기 비교표, 주의점, **기사님께 보여 주는 한국어 카드 4종**(복사·듣기)과 장소별 한국어 택시 카드 바로가기.
5. **장소마다 썸네일** — 타임라인 카드 옆 4:3 WebP(480×360, `loading="lazy"`). Wikimedia Commons 자유 라이선스 실제 사진 38곳, 없으면 `Representative photo`(테마 대표 사진 31곳·마을 56곳)로 정직하게 표기하고 출처·저자·라이선스를 캡션과 `/about/` 에 적음. Playwright `naturalWidth===0` 0건.

## 테스트 (`python -m pytest -q` → 43 passed)

- 동선 하드룰(9취향×1~14일×avoid 2 = **252 케이스**): ① 권역 혼재 0 ② 한 날 한 구역 ③ 섬+육지 같은 날 0 ④ 울릉도 ≥3일 단독·제주 ≥2일 단독·5일 이하 울릉도 없음 ⑤ 직선거리 서울 25km·지방 60km 이하, 연속 이동 ≤45분 ⑥ 시간 단조·겹침 0 ⑦ 도착 ≤ 다음 시작(이동시간 반영) ⑧ 체크인 ≥15:00·체크아웃 ≤11:00 ⑨ 22:30 이후 이동 0·하루 종료 ≤22:30 ⑩ 점심 12:00~14:00·저녁 18:00~21:00 ⑪ 확인된 영업시간 안에 슬롯이 들어감
- 데이터: 발견 숫자 원본 재계산·해시, 만장일치 정의, 영업시간 출처·확인일.
- 정적: 354쪽 title/description/canonical/og 고유, 내부 링크 전수 존재, sitemap, `grk_` 0, 자산 예산, EN 기본(`lang="en"`)·KO `/ko/`, 4클립 존재, 맑은 고딕.
- QA(Playwright): 7폭×13쪽 콘솔 0·넘침 0·터치 44px·글자 ≥15px, 대비, 첫 화면, 영상 로드+회전, 폴백 3종, 상호작용(기간·%·피하기·공유·좋아요·PNG·해시 재현), JS==Python, 슬라이더 8테마 실제 조작, 가이드, 썸네일 naturalWidth 전수.

## 정직하게

- 전화·통역을 대신하지 않습니다(`tel:`·1330 연결만). 공식 외국어 안내·예약 페이지 유무는 '확인 안 됨'(TourAPI 미사용).
- 영업시간은 2026-12-31 확인값이며 바뀔 수 있습니다 — 확인 못 한 곳은 지어내지 않고 "check map"으로 둡니다. 휴무 요일은 여행 시작 요일을 모르므로 제외하지 않고 표시만 합니다.
- 이동 시간은 도보/대중교통 **추정식**(도보 4.5km/h, 대중교통 6분+2분/km)이며 실제 길찾기 링크로 넘깁니다. 권역 간 전이 시간은 공개 자료 기반 대략 참고치.
- 울릉도는 GenRank 근거가 섬 1곳뿐이라 도착일·출발일은 이동만 있고 "자유 시간" 노트로 표시합니다.
- 좋아요는 이 브라우저(localStorage)에만 · 가짜 소셜 숫자 없음 · 공유는 `#trip=`.

## 파일 지도

```
build.py · pipeline/{genrank,fetch,geocode,snapshot,planner}.py
config/{theme_map.yml,regions.yml,place_meta.yml,place_names_en.yml,coords_manual.yml}
templates/{base,home,_course_days,theme,place,question,category,course,call,finding,about,404}.html
static/{style.css,planner.js,app.js,favicon.svg}
assets/{hero.webm,hero.mp4,…,hero2..4.*,hero-poster*.webp,og-hero.jpg,fonts_src/}
data/{raw,snapshot/2026-12-27,public,geocode.json} · tests/{test_site.py,qa_playwright.py}
scripts/{make_hero_loop.py,make_hero_stills.py} · docs/{page-meta.tsv,evidence/qa_result*.json}
screenshots/ · demo/{ten-flavors-demo-60s.mp4,ten-flavors-thumbnail-1280x720.jpg,submission-copy.md,README.md}
.github/workflows/{pages.yml,weekly.yml} (GitHub Pages = Actions 배포, gh-pages 브랜치 백업)
```

주소: `/` `/ko/` · `/theme/{1..10}/`(+ko) · `/place/{slug}/` 70 ×2 · `/ko/question/{slug}/` 67 · `/ko/category/{key}/` 17 · `/course/{8 presets}/`(+ko) · `/ko/call/{17+70}/` · `/finding/` `/ko/finding/` · `/about/` `/ko/about/` · `404.html`.
