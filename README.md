# 열 가지 한국 · Ten Flavors — AI가 추천한 한국, 외국인은 정말 갈 수 있나

**배포** https://k198km-hue.github.io/genrank-korea-route/ · **저장소** https://github.com/k198km-hue/genrank-korea-route · GenRank.com 개발·영상 공모전 2027 개발 트랙 (2026-12-31 · 김남진 · 아이비) · 출처: GenRank.com · 공공데이터포털(한국농어촌공사) · 좌표 © OpenStreetMap contributors (ODbL) · 글꼴 Pretendard (SIL OFL 1.1)

> **여는 순간** — 한국행 항공권을 끊고 출발 3~7일 전 저녁, 한국어를 못 해 "한국 어디 가?"를 AI에게 물으면 뻔한 곳만 나와 맘에 안 드는 외국인 여행자. 열자마자 **3일·첫 방문 기본 코스**가 나오고, 기간(1~14일)과 **10가지 취향 % 슬라이더**를 바꾸면 날짜별 코스가 바로 다시 짜입니다. 각 장소 옆에 **GenRank.com 원문 링크·AI 언급률**, 그리고 AI가 알려 주지 않은 **농어촌체험휴양마을 실제 전화번호(공공데이터)·1330 통역·큰 글씨 한국어 통화 카드**가 붙습니다.

**실측 발견 하나** — 이번 주(2026-12-27) GenRank.com 한국어 질문 **58개 · AI 답변 348건**을 전수로 세면, **'통역' 0건 · '1330' 0건 · '영어' 2건**(둘 다 '외국인 친구 데려가기 좋은 한식당' 질문의 한 답변) · '외국인' 13건(그중 6건이 같은 질문). 6개 AI는 한국 여행지를 추천하면서 외국인이 실제로 예약·통화할 때 필요한 것을 하나도 말해 주지 않았습니다 → [`/finding/`](https://k198km-hue.github.io/genrank-korea-route/finding/) 에 원문 예시·재현 명령·원본 해시.

## 첫 화면 — 데스크톱 1440×900 · 휴대폰 390×844 (실화면, Playwright 캡처)

| 데스크톱 1440×900 — 왼쪽 61.8% 10번 테마 영상 · 오른쪽 38.2% 잉크 패널 (`screenshots/desktop-home.png`) | 휴대폰 390×844 — 세로 38.2% 영상 밴드 · 61.8% 패널, 첫 화면에 기본 코스 (`screenshots/mobile-home.png`) |
|---|---|
| ![데스크톱 첫 화면](screenshots/desktop-home.png) | ![휴대폰 첫 화면](screenshots/mobile-home.png) |

**390×844 휴대폰 실화면 더보기** — 날짜별 코스 `screenshots/mobile-course.png` · 농어촌 전화·1330 카드 `screenshots/mobile-call-1330.png` · 장소 상세 `screenshots/mobile-place.png` · **일정 1장 PNG 저장 결과** `screenshots/route-card.png` (브라우저에서 [일정 1장 PNG 저장] 클릭으로 실제 내려받은 파일)

| 농어촌 전화·1330 카드 (390×844) | 날짜별 코스 (390×844) | 일정 PNG 카드 (1080×1710) |
|---|---|---|
| ![전화·1330 카드](screenshots/mobile-call-1330.png) | ![모바일 코스](screenshots/mobile-course.png) | ![PNG 카드](screenshots/route-card.png) |

*(위 5줄 안에 모바일·데스크톱 실화면이 모두 들어 있습니다. 데스크톱 쪽 더보기: `desktop-course.png` · `desktop-call-1330.png` · `desktop-place.png` · `desktop-finding.png` · `desktop-theme-4.png`)*

## 0. 실측 숫자 (전부 이 저장소 안에서 다시 셀 수 있음)

| 항목 | 수치 | 어디서 |
|---|---|---|
| GenRank.com 질문 | **67개** (이번 주 58 · 지난 측정 6 · 답변 0 3) | `data/snapshot/2026-12-27/questions.json` |
| AI 답변 | **376건** (이번 주 348 · 6개 모델) | 〃 `findings.json` |
| 장소(국내 확인) | **70곳** (AI 만장일치 30곳) | 〃 `places.json` |
| 카테고리 순위 | 17개 | `data/raw/*/rankings` |
| 농어촌 공공데이터 | **1,261행** · 대표전화번호 있는 곳 **686** · 화면에 붙인 마을 **17** | `data/public/villages_raw.json` · `villages.json` |
| 발견: '통역' / '1330' / '영어' / '외국인' | **0 / 0 / 2 / 13** (이번 주 답변 348건) | `findings.json` → `/finding/` |
| 히어로 영상 | 8.0초 무음 24fps · webm 1,055KB · mp4 1,632KB · 480본 245/409KB · poster 79KB | `assets/` |
| Lighthouse식 실측(로컬) | LCP **136ms**(poster) · CLS **0.0005** · 첫 화면 HTML+CSS+JS+poster ≈ 220KB | `docs/evidence/qa_result.json` |

## 실행 — 다른 개발자가 바로 (5단계)

```bash
cd work/money-making/genrank-korea-route
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt   # ①
export GENRANK_API_KEY=grk_…            # ② 이미 받은 캐시가 있으면 없어도 build 가능 (키는 Secret·환경변수에만)
python -m pipeline.fetch                # ③ GenRank API v2 (이미 받은 응답은 data/raw 캐시 재사용)
python -m pipeline.snapshot && python build.py   # ④ 스냅샷 계산 → dist/ 정적 354쪽 + sitemap + og
python -m http.server 8000 -d dist      # ⑤ → http://localhost:8000/  · 검사: python -m pytest -q · python tests/qa_playwright.py
```

공공데이터(로그인 없이 파일): `data/public/villages_raw.json` 은 공공데이터포털 「전국농어촌체험휴양마을표준데이터」를 `https://www.data.go.kr/download/standard.json?publicDataPk=15013113…` 로 받아 둔 것(기준일 2026-09-22). 좌표는 Nominatim (대한민국만) → `data/geocode.json` 캐시.

## GenRank API v2 경로 (실제 호출)

| 경로 | 무엇 | 캐시 파일 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=3` | 이번 주 `week_start` 확인 (2026-12-27, methodology 7.3) | `data/raw/*.json` |
| `GET /api/v2/categories?language=ko&limit=1000` | 카탈로그 657개 | 〃 |
| `GET /api/v2/categories/{key}/questions?language=ko&limit=200` | 테마 카테고리 16개의 질문 목록 | 〃 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=60` | 카테고리 순위 17개 (장소 순위·점수·이전 주) | 〃 |
| `GET /api/v2/questions/results?language=ko&slugs=…` (50개씩 2회) | 67개 질문의 AI 답변 원문 376건 → 언급·낱말 집계 | 〃 |

장소·질문·카테고리 링크: `/ko-kr/e/{slug}` · `/ko-kr/q/{slug}` · `/ko-kr/c/{key}` · `/ko-kr/w/2026-53/c/{key}` — 데이터가 나오는 **그 자리마다** 앵커로 붙임(예: 장소 카드의 `GenRank.com ↗`).

## 무엇을 만들었나 (C안 — 1~3위 공통 패턴 8가지를 그대로)

1. **첫 화면 무입력 기본 결과** — SSR HTML 안에 3일 기본 코스가 이미 있음(`#hero-summary`, `#course-out`). JS는 보강만.
2. **물리적 행동 하나** — 기간 스테퍼·% 슬라이더를 움직이면 코스가 즉시 바뀜 → [좋아요] [공유 링크] [PNG 저장] → **전화 걸기(`tel:`)** → [한국어로 듣기] → **1330**. 전화·통역 카드는 큰 글씨 한국어 문장 + 로마자 + 영어 뜻 + 듣기(TTS ko-KR) + 복사.
3. **아무도 안 알려 준 사실을 숫자로** — 348건 중 '통역' 0·'1330' 0·'영어' 2 (원문 예시·재현·해시 포함).
4. **실제 GenRank 응답으로 핵심 결과** — 모든 장소 가중치는 이번 주 답변에서 계산. 지어낸 데이터 0건.
5. **외부 공공데이터와 엮기** — 농어촌체험휴양마을 표준데이터(대표전화·프로그램·위경도) + Nominatim 좌표 + 1330.
6. **SEO·연결·안정성 체크리스트** — 정적 354쪽 전부 페이지별 `title`·`description`·`canonical`·`og:image`(351장 생성), `sitemap.xml` 353 URL, `robots.txt`, `404.html`, JSON-LD, 빈·오류·느림 상태(영상 폴백 3종), README 첫 60줄 스크린샷.
7. **10테마 정직 라벨** — 근거 충분 2(#1·#4)·일부 5(#3·#5·#8·#9·#10)·공공데이터 보강 1(#6)·제품만 1(#7)·**근거 없음 1(#2 미래지향 — GenRank에 질문 없음 → 슬라이더 0% 잠금, 일정 배정 안 함)**.
8. **휴대폰 증거를 README에** — 390×844 실화면·실측 px·7개 폭 시험 결과(아래).

## 산식 (투명)

- `w(장소, 테마) = 그 테마 질문 답변 중 그 장소를 답(role=answer)으로 꼽은 답변 수 ÷ 그 테마 최댓값` (0~1).
- `pct[10]`(합계가 100%가 아니면 100%로 환산; 모두 0이면 기본 배분) → 슬롯 `days×3` 을 **최대잔여법**으로 테마에 배정 → 하루 3칸은 **라운드로빈**으로 펼침(같은 테마가 하루에 몰리지 않게).
- 하루 안 장소 선택: 그날 이미 고른 곳과의 직선거리 **35km 이내 ×1 · 90km 이내 ×0.35 · 밖 ×0.12**(좌표 없으면 ×0.5)를 곱해 가깝고 근거가 강한 곳 먼저.
- **AI 1등 피하기**: 6개 AI 중 5개 이상이 **한 질문에서** 똑같이 꼽은 'AI 만장일치' 장소 제외(문구: "정렬: 이 코스 기준", 품질 순위 아님).
- 같은 산식을 `pipeline/planner.py`(Python, SSR) 와 `static/planner.js`(브라우저) 가 각각 계산 → Playwright가 **두 결과가 같은지 3케이스 대조**.
- 좋아요: 서버 없음 — `localStorage` 에만. "N명 좋아요" 같은 가짜 숫자를 만들지 않음. 공유는 `#trip=d3-p25.0.15.25.15.10.0.0.0.10-a0` 해시.

## 시험 결과

| 시험 | 결과 |
|---|---|
| `python -m pytest -q` | **23 passed** — 스냅샷 무결성, 발견 숫자 **원본 응답에서 독립 재계산**(통역 0·1330 0·영어 2·외국인 13), 원본 해시 일치, 산식(기간 1·14일, 정규화, 0% 폴백, 만장일치 제외, 중복 없음), 354쪽 전부 title/description/canonical/og, 제목·설명 중복 0, `grk_` 0건, sitemap 353 URL 실파일 존재, 자산 용량 예산 |
| `python tests/qa_playwright.py` (로컬 dist) | **31 / 31** — 7개 폭(320·360·390·768·1024·1280·1440) × 11쪽: 콘솔 오류 0 · 가로 넘침 0 · 조작 요소 ≥44px · 본문 글자 ≥15px(본문 16~17px) |
| 〃 `--base` 배포 주소 | **31 / 31** (https://k198km-hue.github.io/genrank-korea-route — `docs/evidence/qa_result_live.json`) |
| 황금비 실측 | 데스크톱 1440: 왼쪽 **0.6180** · 오른쪽 **0.3820** · 모바일 390×844: 영상 **322.4px(0.3820)** · 패널 **521.6px(0.6180)**, 히어로 = 100svh(844px) |
| 대비(WCAG) | 제목 **16.18:1** · 패널 본문 **13.99:1** · 강조 버튼 **5.97:1** · 카드 본문 **16.76:1** |
| 첫 화면 | 데스크톱 900px 안에 기간·슬라이더 10개·기본 코스 요약(하단 874px) / 모바일 844px 안에 기간·기본 코스 요약(하단 805px) |
| 영상 폴백 | `prefers-reduced-motion` → `<video>` 표시 안 함·poster만 · `saveData` → 미로드 · `onerror`(webm/mp4 차단) → poster 폴백 · 모바일은 480본 |
| 상호작용 | 5일 → 5일 코스·해시 `d5` · 슬라이더 70 → 합계 145% 환산·코스 변경 · 피하기 → 만장일치 0 · 공유 복사 · 좋아요 `aria-pressed` · PNG 252KB 다운로드 · `#trip=` 재현 |

## 정직하게: 하지 않는 것 / 한계

- **전화·통역을 대신하지 않습니다.** `tel:` 링크와 1330 번호 연결만. 1330은 한국관광공사 24시간 무료 관광통역안내(영·중·일 중심, 3자 통역).
- **공식 외국어 안내·예약 페이지 유무는 '확인 안 됨'** — TourAPI 등 공식 관광 데이터는 가입·활용신청이 필요해 쓰지 않았습니다. 추측으로 배지를 달지 않았습니다.
- **이번 주 미측정 6질문**은 GenRank.com 이 가장 최근 값(2026-09-27·10-25, 23답변)을 돌려줘 그것을 쓰고 화면에 '이번 주 미측정'으로 표시. 답변 0인 질문 3개는 그대로 0으로 표시. 대표 발견 숫자는 이번 주 58질문·348답변만.
- 표본은 우리가 고른 10테마 관련 GenRank.com 질문 67개(전체의 일부). 낱말 세기는 자동 집계라 문맥 판정 없음(URL·도메인 제거, 지도 ID 속 1330·'운탄고도 1330' 제외).
- 이동 거리는 직선거리 추정. 실제 길찾기는 카카오맵·네이버지도·구글지도 링크로 넘김.
- 좋아요는 이 브라우저에만 저장(서버 없음) — 다음 여행자 순위 집계 없음.
- 좌표 2곳(몽탄·이성당)은 Nominatim 첫 결과가 다른 곳이라 수동 보정(`config/coords_manual.yml`), 지리산·덕유산은 시도만 보정.

## AI 도구·제작 기재

- **히어로 배경영상**: 10번 테마(함께 다니기 좋은 여행지 — 한옥 골목을 함께 걷는 3대 가족, 얼굴 클로즈업·로고·텍스트 없음). `images` 도구로 1280×791 그림 생성 → `videos` 도구로 8초 영상 생성(자사 제작, 저작권 0건·외부 스톡 없음) → ffmpeg 로 1.618:1 크롭(1280×792)·1.14배 슬로우·앞뒤 27프레임 루프 크로스페이드 → VP9/H.264 무음 인코딩. `scripts/make_hero_loop.py`·`assets/hero_src.png` 가 원본(소스는 저장소에 올림).
- 화면·문장·코드·시험은 AI 어시스턴트(아이비) 작성, 숫자·링크는 GenRank.com API v2 실제 응답과 공공데이터로 검증.
- 시연 영상: `demo/` (60초, 실제 라이브 사이트 조작 화면 녹화 + 한국어 내레이션[AI 음성] · `demo/submission-copy.md` 제출 초안).

## 파일 지도

```
genrank-korea-route/
  build.py                    정적 생성기(354쪽 + sitemap + og 351장 + page-meta.tsv + 폰트 서브셋)
  pipeline/{genrank,fetch,geocode,snapshot,planner}.py
  config/{theme_map.yml,place_names_en.yml,coords_manual.yml}
  templates/{base,home,_course_days,theme,place,question,category,course,call,finding,about,404}.html
  static/{style.css,planner.js,app.js,favicon.svg}
  assets/{hero.webm,hero.mp4,hero-480.webm,hero-480.mp4,hero-poster.webp,hero-poster-480.webp,og-hero.jpg,fonts_src/}
  data/{raw, snapshot/2026-12-27/, public/villages_raw.json, geocode.json}
  tests/{test_site.py,qa_playwright.py} · scripts/make_hero_loop.py · docs/{page-meta.tsv,evidence/qa_result*.json} · screenshots/ · demo/ · .github/workflows/{pages,weekly}.yml
```

주소: `/` · `/en/` · `/theme/{1..10}/`(+en) · `/place/{slug}/` 70(+en 70) · `/question/{slug}/` 67 · `/category/{key}/` 17 · `/course/{8 presets}/`(+en) · `/call/{village 17 + place 70}/` · `/finding/`(+en) · `/about/`(+en) · `404.html` — 총 354쪽, `sitemap.xml` 353 URL, `docs/page-meta.tsv` 353행.
