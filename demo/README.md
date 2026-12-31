# 「열 가지 한국 · Ten Flavors」 60초 시연 영상

GenRank.com 개발·영상 공모전 2027 개발 트랙 출품작 `https://k198km-hue.github.io/genrank-korea-route/` 의 시연 영상입니다.
**배포된 라이브 사이트를 Playwright로 실제 조작하며** 1280×720 으로 녹화했습니다(2026-12-31 · 김남진 · 아이비).

| 파일 | 설명 |
|---|---|
| `ten-flavors-demo-60s.mp4` | 완성본 — 1280×720, 25fps, **53.7초**, H.264 + AAC, **8.0MB** (업로드용 경량본 ≤25MB) |
| `ten-flavors-thumbnail-1280x720.jpg` | 썸네일 (175KB) |
| `submission-copy.md` | 제출 초안 — 제목·소개·8항목 근거·장면표·유튜브 키트·정직 고지·남진님 결정 사항 |
| `_src/record.py` | 재현용 녹화 스크립트 (`python demo/_src/record.py` → `_src/raw/session.webm`) |
| `_src/narration.txt` · `_src/narration.mp3` | 내레이션 원문(415자) · AI 음성(ko-kr-podcaster-4, 58.75초 → 1.115배속으로 53.7초에 맞춤) |

## 장면 (53.7초)

| 시간 | 화면 |
|---|---|
| 0:00–0:08 | 홈 첫 화면 — 10번 테마 영상(8초 무음 루프) · 기본 3일 코스 요약 |
| 0:08–0:13 | [+] 두 번: 3 → 5일, 코스·해시 즉시 변경 |
| 0:13–0:19 | 맛집 슬라이더 25% → 70% (키보드), 합계 145% → 100% 환산 |
| 0:19–0:22 | AI 1등 피하기 켬 → 만장일치 장소 제외 |
| 0:22–0:33 | 날짜별 코스 — AI 언급률·GenRank.com 링크·인용문·지도·전화 카드 |
| 0:33–0:38 | 좋아요(이 브라우저 저장) · 공유 링크 복사 |
| 0:38–0:43 | 홈 전화·통역 카드 — 농어촌 마을 실제 번호(055-648-3088) · 듣기 · 1330 |
| 0:43–0:50 | `/call/v0040/` — 큰 글씨 한국어 문장·로마자·영어 뜻·듣기/복사·1330 버튼 |
| 0:50–0:54 | `/finding/` — AI 답변 348건 중 '통역' 0 · '1330' 0 · '영어' 2 · '외국인' 13 |
| 0:54–0:59 | `/en/` 영어 화면 |

## 합성 명령 (재현)

```bash
ffmpeg -y -i demo/_src/raw/session.webm -i demo/_src/narration.mp3 \
  -filter_complex "[1:a]atempo=1.115,apad[a]" -map 0:v -map "[a]" \
  -c:v libx264 -preset medium -crf 22 -pix_fmt yuv420p -r 25 -c:a aac -b:a 128k \
  -movflags +faststart -shortest demo/ten-flavors-demo-60s.mp4
```
