# 「열 가지 한국 · Ten Flavors」 최종 시연 영상 (2026-12-31)

GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작 `https://k198km-hue.github.io/genrank-korea-route/` 의 최종 시연 영상입니다.
**배포된 라이브 사이트를 Playwright로 실제 조작하며 1920×1080** 으로 녹화했습니다(2026-12-31 · 김남진 · 아이비).

**YouTube 공개**: https://youtu.be/EjiPoxwje8E

| 파일 | 설명 |
|---|---|
| `ten-flavors-final-60s.mp4` | **최종 완성본** — 1920×1080, 25fps, **58.6초**, H.264 + AAC, **9.96MB** (업로드용 ≤10MB) |
| `ten-flavors-final-thumb.jpg` | 최종 썸네일 — 1280×720, 영/한 핵심 훅·522/0/0/786 숫자 |
| `_src/record_final.py` | 재현용 녹화 스크립트 (`python demo/_src/record_final.py` → `_src/raw_final/session.webm`) |
| `_src/narration_final.txt` · `_src/narration_final.mp3` | 내레이션 원문(460자) · AI 음성(ko-kr-podcaster-4, 63.1초 → 1.085배속으로 58.6초에 맞춤) |
| `ten-flavors-demo-60s.mp4` · `ten-flavors-thumbnail-1280x720.jpg` | 이전 단계(1280×720 · 53.7초 · 786곳 재구축 직전) 보관본 |

## 장면 (58.6초)

| 시간 | 화면 |
|---|---|
| 0:00–0:06 | 홈 첫 화면 — English 기본 · 황금비 61.8:38.2 · 3일 기본 코스 · 10가지 % 슬라이더 |
| 0:06–0:11 | 「Counting every AI answer」 배너 — 이번 주 **522** AI 답변 · **0** 통역 · **0** 1330 · **2** 영어 |
| 0:11–0:20 | **Leaflet + OpenStreetMap 동선 지도** — DAY별 핀·이동 선 · **DAY 1 → DAY 2 → All days 필터 클릭** |
| 0:20–0:26 | 기본 코스 타임라인 — **실제 한국 사진**(국립중앙박물관) + **정직한 타이포 카드**(몽탄·현대백화점 등) |
| 0:26–0:33 | **슬라이더 실제 조작** — Food & Dining 드래그 25%→0%, Rural Korea 드래그 10%→100% → 요약이 `학일마을 → 장촌마을 …`로 즉시 전환 |
| 0:33–0:44 | 바뀐 코스 — 농어촌 체험마을 지도·타이포 카드·**`Free meal break (food theme set to 0%)`** · 실제 전화번호 `Call now · 031-334-7991` |
| 0:44–0:58 | `/guide/` — T-money · WOWPASS · 기후동행카드 표 → **외국인 택시 비교표(k.ride · Kakao T · Uber · Street hail)** → 기사님께 보여 주는 한국어 카드 |

## 합성 명령 (재현)

```bash
ffmpeg -y -i demo/_src/raw_final/session.webm -i demo/_src/narration_final.mp3 \
  -filter_complex "[1:a]atempo=1.085,apad[a]" -map 0:v -map "[a]" \
  -c:v libx264 -preset slow -crf 25 -pix_fmt yuv420p -r 25 -c:a aac -b:a 96k \
  -movflags +faststart -shortest demo/ten-flavors-final-60s.mp4
```

- 녹화 실행: `LD_LIBRARY_PATH=<syslibs> python demo/_src/record_final.py` (Playwright Chromium headless · 1920×1080)
- 썸네일: `python scratch/make_thumb_final.py` → `demo/ten-flavors-final-thumb.jpg`
