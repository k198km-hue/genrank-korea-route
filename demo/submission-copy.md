# GenRank 0993 최종 제출본 — 「Ten Flavors — Korea Route Planner」 (2026-12-31)

- **참가 번호**: 0993 (김남진 · 개발 트랙)
- **제출명(실제 제출값, 76자·폼 제한 80자)**: `Ten Flavors — Korea Route Planner (786 Real Places · Live Map · Rural Guide)`
- **제출 시각**: 2026-12-31 13:56 KST · **다음 재심사: 2027-01-01 00:00 KST**
- **라이브**: https://k198km-hue.github.io/genrank-korea-route/
- **저장소**: https://github.com/k198km-hue/genrank-korea-route
- **시연 영상(YouTube 공개)**: https://youtu.be/EjiPoxwje8E
  - 제목: `Ten Flavors — Korea Route Planner (786 Real Places · Live Map) | 열 가지 한국 [GenRank 2027]`
  - 영상 파일: `demo/ten-flavors-final-60s.mp4` (1920×1080 · 25fps · **58.56초** · H.264+AAC · 9.96MB)
  - 썸네일: `demo/ten-flavors-final-thumb.jpg` (1280×720)
- 제출 기간: 2027-01-11 23:59 KST 마감 · 재심사: 고친 작품은 하루 1회, 같은 날 두 번째 제출은 다음 날 0시(KST)부터.

## 1. 제출 설명 (GenRank 폼 · 2,000자 이내)

> Ten Flavors — AI 6곳이 꼽은 한국을 날짜별 코스로 짜 주는 무료 웹앱
> 라이브 https://k198km-hue.github.io/genrank-korea-route/ · 저장소 https://github.com/k198km-hue/genrank-korea-route
>
> ■ 독창성 — 열 가지 취향 % 슬라이더(음식 0%·농어촌 100% → 실제 체험마을 코스+Free meal break)로 코스가 즉시 다시 짜입니다. 이번 주 GenRank.com AI 답변 522건을 전수 낱말 집계해 '통역' 0건·'1330' 0건·'영어' 2건을 폭로하고(/finding/), AI가 한 번도 알려 주지 않은 전화·통역을 농어촌체험휴양마을 250곳의 공공데이터 실제 전화번호·1330·큰 글씨 한국어 통화 카드(듣기·복사)로 채웠습니다.
>
> ■ 데이터의 새 쓰임 — GenRank.com API v2(질문 87개·답변 522건, 측정 주 2026-12-27)로 AI 추천 160곳 + OpenStreetMap 로컬 검증 376곳(상호·주소·전화·영업시간 태그) + 공공데이터 마을 250곳 = 786곳. 기간 1~14일·10테마 배분·하루 3곳·권역/구역·영업시간·체크인 15시/아웃 11시·막차 22:30 하드룰 252케이스를 Python·JS 동일 산식으로 검증. 모든 장소에 GenRank.com 원문 링크·언급 수·인용문·측정 주 표기.
>
> ■ 실사용 완성도 — 홈·코스 페이지에 Leaflet+OpenStreetMap 동선 지도(DAY별 핀·이동 선·DAY 필터·핀 클릭→타임라인), 실제 한국 사진 62장(눈 검수)+정직한 타이포 카드 474장('not a photo of this place' 명시), 영업시간 확인 16곳, English 기본(/)·한국어(/ko/), 전화·1330·통역 카드, 좋아요(localStorage)·공유 링크·일정 PNG. /guide/에 교통카드(T-money·WOWPASS·기후동행카드)와 외국인 택시(k.ride·Kakao T·Uber) 비교표, 기사님께 보여 주는 한국어 카드.
>
> ■ 정직 — 출처: GenRank.com. 이 서비스는 전화를 걸거나 통역하지 않고 tel:/1330 연결만 합니다. 히어로 배경영상·내레이션은 AI 생성, 화면·코드는 AI 어시스턴트로 작성하고 실데이터로 검증. 데이터 © OpenStreetMap contributors (ODbL), 공공데이터포털 한국농어촌공사, 사진 Wikimedia Commons 자유 라이선스.
> 시연 영상 https://youtu.be/EjiPoxwje8E (59초)

## 2. AI 도구·남의 자료 (제출 폼)

한국어 AI 코딩 어시스턴트(아이비·Claude 기반)로 코드·화면 작성, AI 음성(ko-kr-podcaster-4) 내레이션, AI 생성 배경영상(hero 4클립), 사람(김남진) 기획·검수·제출. 데이터: GenRank.com API v2(출처 표기), 공공데이터포털 전국농어촌체험휴양마을표준데이터(한국농어촌공사), © OpenStreetMap contributors (ODbL·Nominatim·Overpass), Wikimedia Commons 자유 라이선스 사진(작가·라이선스별 표기), 1330 한국관광공사 공개 안내, Leaflet 1.9.4(BSD-2), 글꼴 맑은 고딕.

## 3. 시연 영상 장면표 (58.6초 · 1920×1080)

| 시간 | 장면 |
|---|---|
| 0:00–0:06 | 홈 히어로 — English 기본 · 황금비 61.8:38.2 · 기본 3일 코스 |
| 0:06–0:11 | 배너 — 522 AI 답변 · 0 통역 · 0 1330 · 2 영어 |
| 0:11–0:20 | Leaflet+OSM 지도 — 핀·선 · DAY 1 → DAY 2 → All days 필터 클릭 |
| 0:20–0:26 | 타임라인 — 실제 한국 사진 + 정직한 타이포 카드 |
| 0:26–0:33 | 슬라이더 드래그: Food 25→0%, Rural 10→100% → 체험마을 코스 즉시 전환 |
| 0:33–0:44 | 농어촌 코스 — 마을 카드·`Free meal break`·실제 전화번호 |
| 0:44–0:58 | `/guide/` T-money·WOWPASS·기후동행카드 → 택시 비교표(k.ride·Kakao T·Uber) → 한국어 카드 |

## 4. 최종 확인 체크

- [x] 라이브 200 · English 기본(`/`) · 한국어(`/ko/`)
- [x] 화면에 `출처: GenRank.com` 표기(푸터·about·장소 카드)
- [x] API 키 노출 0 (`grk_` grep 0)
- [x] pytest 43 passed (하드룰 252케이스·사진 정책·Leaflet·8테마 100%)
- [x] 사진: 실제 한국 사진 62(남산·건국대학교 박물관 → 타이포 카드 교체) + 카드 474 · 해외 대표 사진 0
- [x] YouTube 공개 https://youtu.be/EjiPoxwje8E · 커스텀 썸네일 적용
- [x] GenRank 0993 교체 제출 · 다음 재심사 시각 확인(제출 완료 화면)
