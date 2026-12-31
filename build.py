#!/usr/bin/env python3
"""정적 사이트 생성기 — dist/ 에 8종 페이지(홈·테마·장소·질문·카테고리·코스·전화카드·발견·안내)를 만든다.

실행:  python build.py        (의존: jinja2, pillow)
입력:  data/snapshot/<week>/*.json, data/geocode.json, data/public/villages_raw.json, config/*
출력:  dist/**  (+ sitemap.xml, robots.txt, og/*.jpg, assets/*, docs/page-meta.tsv)
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape, Undefined
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SNAP_ROOT = ROOT / "data" / "snapshot"
CONFIG = ROOT / "config" / "theme_map.yml"
SITE = "https://k198km-hue.github.io/genrank-korea-route"
KST = timezone(timedelta(hours=9))
FONT_BOLD = ROOT / "assets" / "fonts_src" / "Pretendard-Bold.otf"
FONT_REG = ROOT / "assets" / "fonts_src" / "Pretendard-Regular.otf"

sys.path.insert(0, str(ROOT))
from pipeline import planner  # noqa: E402

MODEL_SHORT = {
    "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "openai/gpt-6-luna": "GPT-6 Luna",
    "serpapi/google-ai-overview": "Google AI Overviews",
    "serpapi/naver-ai-mode": "Naver AI Tab",
    "serpapi/naver-ai-overview": "Naver AI Briefing",
}

# ── 화면 문구 (ko / en) ────────────────────────────────────────────────
UI = {
"ko": {
 "site_name": "열 가지 한국", "site_sub": "Ten Flavors · 외국인 한국여행 코스", "skip": "본문으로 건너뛰기",
 "nav_label": "주 메뉴", "nav_themes": "10가지 테마", "nav_finding": "발견", "nav_about": "안내·출처",
 "src_label": "출처:", "src_genrank": "GenRank.com API v2 (2026-12-27 주 · methodology 7.3) — AI 6곳의 답변을 모아 잰 언급 횟수이며 품질·판매 순위가 아닙니다.",
 "src_more": "농어촌 마을: 공공데이터포털 전국농어촌체험휴양마을표준데이터(한국농어촌공사) · 좌표 © OpenStreetMap contributors (ODbL) · 1330 관광통역안내: 한국관광공사 · 글꼴 Pretendard (SIL OFL 1.1)",
 "foot_limit": "이 서비스는 전화를 걸거나 통역을 대신하지 않습니다. 휴대폰 전화 앱과 한국관광공사 1330(24시간 무료 관광통역안내)으로 연결해 줄 뿐입니다.",
 "foot_ai": "히어로 배경영상: AI 생성(자사 제작, 무음 8초 반복) · 화면·문장·코드는 AI(아이비)가 만들고 GenRank.com 실제 응답과 공공데이터로 검증했습니다.",
 "hero_cap": "10번 테마 · 함께 다니기 좋은 여행지 — AI 생성 배경영상(무음, 8초 반복)",
 "hero_kicker": "10번 테마 · 함께 다니기 좋은 여행지",
 "hero_title": "AI가 추천한 한국,<br>외국인은 정말 갈 수 있나",
 "hero_lede": "AI 6곳(GenRank.com)이 꼽은 한국 여행지를 기간과 10가지 취향 %로 날짜별 코스로. 예약 전화번호·1330 통역·한국어 통화 카드까지.",
 "days_label": "며칠 머무르나요?", "days_minus": "하루 줄이기", "days_plus": "하루 늘리기",
 "dials_summary": "10가지 취향 % — 손가락으로 바꾸면 코스가 바로 바뀝니다", "dials_note": "합계가 100%가 아니어도 100%로 환산합니다. ‘근거 없음’ 테마는 0%로 잠깁니다.",
 "avoid_label": "AI 1등 피하기 — 6개 AI 중 5개 이상이 똑같이 꼽은 곳은 빼고 (정렬: 이 코스 기준)", "default_course_note": "기본: 3일 · 첫 방문 배분 — 열자마자 이 코스가 나옵니다.",
 "see_full": "전체 일정 보기 ↓",
 "banner_title": "AI 답변을 전수로 세 보니", "bn_answers": "개 AI 답변", "bn_interpreter": "답변에서 ‘통역’을 말함", "bn_1330": "답변에서 ‘1330’을 말함", "bn_english": "답변에서 ‘영어’를 말함",
 "banner_p": "이번 주(2026-12-27) GenRank.com 한국어 질문 58개 · AI 답변 348건에서 ‘통역’·‘1330’을 말한 답은 0건, ‘영어’는 2건(둘 다 ‘외국인 친구 데려가기 좋은 한식당’ 질문의 한 답변)이었습니다. 그래서 이 서비스는 AI가 안 알려 준 ‘전화·통역’ 부분을 공공데이터로 붙였습니다.",
 "banner_link": "어떻게 셌는지 · 근거 숫자 보기 →",
 "course_h": "날짜별 코스", "course_sub": "일정은 바꾸는 대로 이 자리에서 다시 계산됩니다. 이동은 직선거리 추정이고, 실제 길찾기는 각 장소의 지도 링크로 여세요.",
 "like": "이 코스 좋아요", "share": "공유 링크 복사", "png": "일정 1장 PNG 저장",
 "like_honest": "좋아요는 서버가 아니라 이 브라우저(localStorage)에만 저장됩니다. 공유 링크(#trip=…)를 연 사람의 브라우저에는 따로 저장됩니다 — 가짜 ‘N명 좋아요’ 숫자는 만들지 않습니다.",
 "call_h": "전화·통역 카드 — 진짜 전화번호로 예약하기", "call_sub": "농어촌 체험마을의 대표전화번호는 공공데이터포털 표준데이터에 있는 실제 번호입니다. 버튼을 누르면 휴대폰 전화 앱이 열립니다.",
 "village_tag": "농어촌체험휴양마을", "within": "에서", "program": "체험 프로그램", "village_program": "체험 프로그램", "call_now": "전화 걸기", "listen": "한국어로 듣기", "open_call_card": "통화 카드 열기",
 "k1330": "1330 통역 연결", "call_honest": "이 페이지는 전화를 걸거나 통역하지 않습니다 — 휴대폰 전화 앱(tel:)과 1330으로 연결합니다.",
 "call_1330_note": "1330은 한국관광공사 24시간 무료 관광통역안내입니다(한국어·영어·중국어·일본어 등, 경찰·소방·의료 3자 통역 지원). 한국에서는 1330, 해외에서는 +82-2-1330.",
 "why_h": "왜 이 코스인가 — 근거", "why_sub": "모든 장소는 이번 주 GenRank.com 질문의 AI 답변에서 나왔습니다. ‘AI 언급’은 6개 AI 모델의 답변 중 그 장소를 답으로 꼽은 답변 수입니다.",
 "th_stop": "장소", "th_theme": "테마", "th_evidence": "AI 답변 언급", "th_source": "출처",
 "why_honest": "GenRank.com 측정 2026-12-27 주 · methodology 7.3. AI가 많이 언급했다는 것은 품질·판매 순위가 아닙니다. 이 정렬은 ‘이 코스’ 기준이며 GenRank.com 의 결론을 바꿔 말하지 않습니다.",
 "themes_h": "10가지 테마", "day_n": "DAY", "unanimous_badge": "AI 만장일치", "dist_from_prev": "앞 장소에서 직선",
 "evidence_k": "AI 답변", "evidence_k2": "건에서 언급", "evidence_q": "질문", "week_short": "측정", "call_card_link": "전화·통역 카드", "village_public": "공공데이터",
 "status_label": {"full": "근거 충분", "partial": "근거 일부", "public": "공공데이터 보강", "products": "제품만 근거", "none": "근거 없음"},
 "theme_n": "테마", "theme_stat_k": "GenRank 질문", "theme_ans_k": "답변", "use_theme": "이 테마로 코스 짜기",
 "theme_places_h": "이 테마의 장소 (AI 답변 언급 순)", "no_places": "근거가 될 만한 국내 장소가 없습니다.",
 "products_h": "전통주 제품 목록 (GenRank.com 질문 4개의 답)", "products_sub": "‘술 마시기 좋은 장소’ 질문은 GenRank.com 에 없습니다. 제품 답변만 근거로 보여 줍니다 — 일정 장소로는 쓰지 않습니다.",
 "theme_questions_h": "근거가 된 GenRank.com 질문", "answers_unit": "답변", "old_week": "이번 주 미측정(최근 값)", "theme_cats_h": "관련 GenRank.com 카테고리", "brands_unit": "곳",
 "theme_honest": "측정: GenRank.com 2026-12-27 주. 언급 횟수는 품질 순위가 아닙니다.",
 "place_k": "장소", "rank_word": "위", "unanimous_note": "AI 만장일치 — 6개 AI 중 5개 이상이 한 질문에서 똑같이 꼽은 곳입니다. ‘AI 1등 피하기’를 켜면 이 장소는 빠집니다.",
 "answer_from": "답변 원문 보기", "place_evidence_h": "이 장소가 나온 질문과 답변", "th_question": "질문", "th_answers": "답변/전체", "th_week": "측정 주",
 "place_villages_h": "가까운 농어촌체험휴양마을 (전화 예약)", "place_villages_sub": "GenRank.com 앵커(한적한 해변·섬·캠핑장) 좌표 반경 30km 안의 마을 중 대표전화번호가 있는 곳입니다 — 공공데이터포털 「전국농어촌체험휴양마을표준데이터」.",
 "place_where_h": "위치", "place_geo_note": "좌표는 OpenStreetMap Nominatim 으로 찾은 위치이며 일정의 지역 묶음·직선거리 추정에만 씁니다. 지도 링크는 장소 이름으로 검색합니다.",
 "place_honest": "이 장소의 공식 외국어 안내·예약 페이지 존재 여부는 데이터로 확인하지 않았습니다(‘확인 안 됨’). TourAPI 등 공식 관광 데이터는 이 서비스가 쓰지 않습니다.",
 "back_to_theme": "테마로 돌아가기:",
 "nav_question": "질문", "question_k": "GenRank.com 질문", "week": "측정 주", "themes_word": "테마",
 "open_genrank_q": "GenRank.com 질문 페이지 열기", "q_top_h": "AI 6곳이 이 질문에 꼽은 장소", "q_no_answers": "이번 주에는 이 질문의 답변이 없습니다(GenRank.com 이 이번 주에 돌리지 않았습니다).",
 "q_honest": "답변 수는 6개 AI 모델의 응답 중 정상 응답 수입니다. 답변 원문 전체는 GenRank.com 질문 페이지에서 볼 수 있습니다.",
 "nav_category": "카테고리", "category_k": "GenRank.com 카테고리", "week_label": "주차",
 "open_genrank_c": "GenRank.com 카테고리 열기", "open_genrank_edition": "이번 주 순위표 열기", "cat_places_h": "이 카테고리에서 우리 스냅샷에 담긴 국내 장소", "cat_places_sub": "GenRank.com 카테고리 순위에서 국내 장소로 확인된 곳만 골라 순위 순으로 보여 줍니다. 해외 장소는 뺐습니다 — 전체 순위는 GenRank.com 에서 보세요.",
 "th_rank": "순위", "th_place": "장소", "th_themes": "테마", "cat_honest": "GenRank.com 측정 2026-12-27 주 · 순위·점수는 GenRank.com 원문 그대로입니다.",
 "nav_course": "코스", "course_k": "코스", "days_unit": "일", "avoid_short": "AI 1등 피하기 켬", "adjust_this": "이 코스를 홈에서 바꾸기", "course_honest": "이 코스는 기간·취향 %를 고정해 만든 예시입니다. 홈에서 기간과 %를 바꾸면 바로 다시 계산됩니다.",
 "call_k": "전화·통역 카드", "call_kind": {"village": "농어촌 체험마을 · 전화 예약", "place": "장소 · 택시·식당 제시 카드"}, "anchor": "앵커", "homepage": "홈페이지",
 "village_source_note": "출처: 공공데이터포털 「전국농어촌체험휴양마을표준데이터」(한국농어촌공사) · 데이터기준일자", "reference_date": "기준일",
 "theme_word": "테마", "speak_label": "큰 글씨 한국어 문장", "copy_btn": "복사",
 "k1330_h": "1330 — 한국관광공사 24시간 무료 관광통역안내", "k1330_p": "한국어를 못 해도 통화가 됩니다. 1330에 걸어 ‘한국어→영어’ 통역을 부탁하세요. 24시간, 무료, 영어·중국어·일본어 중심(러시아어·베트남어·태국어·말레이어·인도네시아어 등도 지원). 경찰·소방·의료기관과의 3자 통역도 해 줍니다.",
 "k1330_honest": "1330은 한국관광공사가 운영합니다. 한국에서는 1330, 해외에서는 +82-2-1330.",
 "back": "돌아가기",
 "finding_k": "발견", "finding_h": "AI는 관광통역 1330을 한 번도 말하지 않았다", "finding_lede": "이번 주 GenRank.com 한국어 질문 58개 · AI 답변 348건을 전수로 세었습니다. ‘통역’ 0건, ‘1330’ 0건, ‘영어’ 2건(모두 ‘외국인 친구 데려가기 좋은 한식당’ 질문의 답변). 6개 AI는 한국 여행지를 추천하면서, 외국인이 실제로 예약·통화할 때 필요한 것을 하나도 말해 주지 않았습니다.",
 "big_q": "이번 주 질문", "big_a": "AI 답변 (6개 모델)", "big_interp": "답변에서 ‘통역’", "big_1330": "답변에서 ‘1330’", "big_english": "답변에서 ‘영어’", "big_foreigner": "답변에서 ‘외국인’",
 "finding_how_h": "어떻게 셌나", "finding_how_1": "GenRank.com API v2 로 이번 주(2026-12-27) 측정된 질문 58개의 답변 348개(6개 모델)를 받아, 답변 원문을 그대로 낱말로 셌습니다. 요약·번역을 거치지 않았습니다.",
 "finding_how_2": "링크 주소(http…), 마크다운 링크·도메인 이름(english.visitkorea.or.kr)은 지우고 본문만 셌습니다. 지도 링크 안의 숫자 1330(place/1330xxxx)과 등산로 이름 ‘운탄고도 1330’은 ‘1330’으로 세지 않았습니다.",
 "finding_how_3": "‘외국인 친구 데려가기 좋은 한식당’ 질문은 질문 자체가 외국인을 묻기 때문에 따로 표시했습니다. ‘외국인’ 13건 중 6건이 이 질문의 답변입니다.",
 "finding_table_h": "낱말별 집계 (이번 주 답변 348건)", "th_term": "낱말", "th_answer_count": "그 낱말이 나온 답변 수", "th_occurrences": "나온 횟수",
 "finding_table_note": "‘예약’은 103건의 답변에서 나왔는데, 대부분은 손님이 예약하는 방법이 아니라 ‘예약이 필요할 수 있다’는 한 줄입니다 — 예약 전화번호·영어 통화 방법·통역 안내는 없습니다.",
 "finding_examples_h": "원문 예시", "term_labels": {"foreigner": "‘외국인’ 등장 예시", "english": "‘영어’ 등장 예시"},
 "finding_honesty_h": "정직하게: 빠짐없이 밝히는 것", "finding_honesty_1": "이번 주에 GenRank.com 이 측정한 질문은 58개(답변 348건)입니다. 우리가 받은 질문 67개 중 6개는 이번 주에 돌지 않아 GenRank.com 이 가장 최근 측정값(2026-09-27·2026-10-25, 답변 23건)을 돌려주었고, 3개는 답변이 0건이었습니다 — 전체 67개·376건도 스냅샷에 그대로 있습니다.",
 "finding_honesty_2": "표본은 우리가 고른 10가지 테마 관련 GenRank.com 질문입니다(전체 GenRank.com 질문의 일부). ‘AI 전체가 한 번도 말하지 않았다’가 아니라 ‘이 58개 질문·348건에서 한 번도 말하지 않았다’입니다.",
 "finding_honesty_3": "낱말 세기는 자동 집계라 문장 맥락을 판정하지 않습니다. 예: ‘외국인에게 인기’는 언급으로 셌지만 ‘외국인에게 영어로 예약 안내’ 같은 안내 문장은 예시에서 보듯 매우 드뭅니다.",
 "finding_honesty_4": "대표 숫자는 이번 주(2026-12-27) 측정값입니다. 전체(구 측정 포함)는 ‘외국인’ 16건·‘영어’ 2건·‘통역’ 0건·‘1330’ 0건(답변 376건)입니다.",
 "finding_repro_h": "다시 세어 보기 (재현)", "notfound_h": "찾는 페이지가 없습니다", "notfound_p": "주소를 다시 확인하시거나 첫 화면으로 돌아가세요.",
 "about_k": "안내", "about_h": "이 서비스는 무엇이고, 무엇을 하지 않는가", "about_lede": "「열 가지 한국」은 외국인이 한국 여행 코스를 짤 때 AI 6곳(GenRank.com)의 추천을 근거로 쓰되, 그 추천이 ‘외국인으로서 실제로 예약·통화할 수 있는지’의 빈칸을 공공데이터와 전화·통역 카드로 채우는 무료 정적 웹사이트입니다.",
 "about_how_h": "코스가 나오는 산식", "about_how_1": "테마별 가중치 w(장소, 테마) = 그 테마 질문들의 AI 답변 348건 중 그 장소를 답으로 꼽은 답변 수 ÷ 그 테마의 최댓값(0~1).",
 "about_how_2": "사용자 배분 pct(10테마, 합계 100%로 환산)로 권역과 날짜 블록을 먼저 고릅니다. 한 날은 한 구역(zone) 안에서만 움직이고, 섬(제주·울릉도·남해안)은 통째 블록으로만 넣습니다. 날마다 오전·점심·오후·숙소·저녁 슬롯을 시간표(체크인 15시 이후, 체크아웃 11시 이전, 22:30 전 종료)에 맞춰 채웁니다.",
 "about_how_3": "장소 점수 = Σ(테마 % × 장소의 테마 가중치). GenRank AI 추천은 답변 언급으로 잰 가중치(0~1)를, 확충한 OpenStreetMap 로컬 장소는 업종 적합도(최대 0.30)를 씁니다. 같은 구역에서 연속 이동이 45분을 넘으면 넣지 않고, 확인된 영업시간 밖이면 그 슬롯에서 뺍니다. 이동 줄에는 직선거리 기준 도보/대중교통 추정 시간을 적습니다.",
 "about_how_4": "‘AI 1등 피하기’를 켜면 6개 AI 중 5개 이상이 한 질문에서 똑같이 꼽은 ‘AI 만장일치’ 장소를 뺍니다. 이는 품질 순위가 아니라 ‘이 코스’의 정렬 기준입니다.",
 "about_sources_h": "데이터와 라이선스", "th_data": "데이터", "th_what": "무엇", "th_link": "링크",
 "src_genrank_row": "한국어 질문 67개(이번 주 58개) · AI 답변 376건(이번 주 348건) · 카테고리 순위 17개",
 "src_village_row": "체험마을명·체험프로그램·대표전화번호·홈페이지·주소·위경도 (공공데이터포털, 로그인 없이 파일 다운로드)",
 "rows_unit": "행", "phone_known": "대표전화번호 있는 곳", "reference_date": "데이터 기준일",
 "src_osm_row": "장소 좌표(일정의 지역 묶음·직선거리 추정용). 장소 이름 검색 결과이며 우연히 같은 이름의 다른 곳을 찾은 경우는 수동 보정했습니다.",
 "src_1330_row": "한국관광공사 24시간 무료 관광통역안내 — 전화번호 연결만 합니다(앱이 통역하지 않음).",
 "src_font_row": "본문 글꼴(서브셋 woff2)",
 "about_limits_h": "한계 — 하지 않는 것", "about_limit_1": "전화를 걸지 않고, 통역·가이드도 하지 않습니다. tel: 링크와 1330 번호를 보여 줄 뿐입니다.",
 "about_limit_2": "장소의 ‘공식 외국어 안내·예약 페이지 유무’는 TourAPI 같은 공식 데이터로 확인하지 않았습니다(가입·활용신청이 필요해 이번 버전에서는 쓰지 않음). 그래서 단정하지 않고 ‘확인 안 됨’으로 둡니다.",
 "about_limit_3": "좋아요는 서버에 쌓이지 않고 내 브라우저에만 저장됩니다. 가짜 ‘N명 좋아요’를 만들지 않았고, 공유 링크로도 좋아요 수 집계는 하지 않습니다.",
 "about_limit_4": "이동 거리·시간은 직선거리 추정입니다. 실제 길찾기는 카카오맵·네이버지도·구글지도 링크로 넘깁니다.",
 "about_limit_5": "GenRank.com 측정은 주 1회 갱신(2026-12-27 주). AI 언급 횟수는 품질·판매 순위가 아닙니다.",
 "about_limit_6": "농어촌 마을의 대표전화번호·프로그램은 공공데이터 기준일(2026-09-22)의 값이라 바뀌었을 수 있습니다. 전화 전에 마을 페이지에서 확인하세요. OpenStreetMap 로컬 장소의 영업시간·전화·홈페이지는 지도 기여자가 적은 태그라 실제와 다를 수 있습니다.",
 "src_local_row": "한국 실제 장소 — 상호·주소·전화·홈페이지·영업시간·좌표(OpenStreetMap 기여자 태그, ODbL). 상호·주소·전화·홈페이지가 기록된 곳만 구역별 상한 안에서 골랐습니다.",
 "about_local_h": "한국 실제 장소 확충 (Local verified)",
 "about_ai_h": "AI 도구와 제작", "about_ai_1": "히어로 배경영상(10번 테마, 8초 무음)은 이미지 생성 → 영상 생성 AI 도구로 자사 제작했습니다(저작권 0건, 외부 스톡 없음).",
 "about_ai_2": "화면·문장·코드·테스트는 AI 어시스턴트(아이비)가 작성했고, 숫자·링크는 GenRank.com API v2 실제 응답과 공공데이터로 검증했습니다.",
 "about_ai_3": "출처 표기: GenRank.com · 공공데이터포털(한국농어촌공사) · © OpenStreetMap contributors (ODbL) · Pretendard (SIL OFL 1.1).",
 "about_foot": "문의·정정: 이 페이지의 숫자는 재현 명령과 원본 해시(/finding/)로 누구나 다시 셀 수 있습니다.",
 "notes": {
  "arrive": "도착 · 호텔에 짐 맡기기(체크인 15:00부터, 짐 보관 가능)",
  "checkout": "체크아웃 — 11:00까지",
  "transfer": "",
  "return": "숙소로 복귀(막차 전)",
  "depart": "공항·역으로 출발 — 국내선 60분·KTX 20분 여유",
  "free_morning": "오전 자유 시간 — 이 구역에 GenRank 근거가 남아 있지 않습니다",
  "free_lunch": "점심 자유 — 이 구역에 GenRank 식당 근거가 없습니다(지도에서 고르세요)",
  "lunch_onsite": "점심은 현장에서 — 종일 일정이라 GenRank 식당을 넣지 않았습니다",
  "free_afternoon": "오후 자유 시간 — 이 구역에 GenRank 근거가 남아 있지 않습니다",
  "free_dinner": "저녁 자유 — 이 구역에 GenRank 저녁 식당 근거가 없습니다",
  "no_stay": "숙소 근거 없음 — GenRank 답변에 이 권역 숙소가 없습니다. 현지 예약 필요"
 },
 "mode": {"walk": "도보", "transit": "대중교통", "rail": "KTX·열차", "flight": "항공", "bus": "버스", "ferry": "여객선", "metro": "전철"},
 "role": {"arrival": "도착일", "normal": "일정일", "travel_in": "이동일", "final": "귀국일", "travel_in_final": "이동일 · 귀국일"},
 "hp": {"verified": "영업시간 확인", "check": "영업시간·휴무 확인 필요", "check_map": "지도에서 확인", "closed": "휴무", "break": "브레이크", "full": "종일", "travel": "이동", "transfer": "이동", "move": "이동", "km": "km", "min": "분", "stay_night": "숙박", "day_region": "권역", "zone": "구역", "notes_h": "일정 메모", "transit_h": "대중교통", "checkout_by": "11:00 체크아웃", "checkin_from": "15:00 체크인", "no_hours_src": "시간 확인 전 — 지도에서 확인"}
},
"en": {
 "site_name": "Ten Flavors", "site_sub": "Korea route builder for visitors", "skip": "Skip to content",
 "nav_label": "Main menu", "nav_themes": "10 themes", "nav_finding": "Finding", "nav_about": "About & sources",
 "src_label": "Source:", "src_genrank": "GenRank.com API v2 (week of 2026-12-27 · methodology 7.3) — mentions counted across the answers of six AI models; not a quality or sales ranking.",
 "src_more": "Rural villages: Public Data Portal standard dataset (Korea Rural Community Corporation) · Coordinates © OpenStreetMap contributors (ODbL) · 1330 Travel Helpline: Korea Tourism Organization · Typeface Pretendard (SIL OFL 1.1)",
 "foot_limit": "This site does not place calls or interpret. It only links to your phone app and to Korea Tourism Organization's 1330 (24h, free travel interpretation).",
 "foot_ai": "Hero video: AI-generated (made in-house, silent 8 s loop) · Site, copy and code written with an AI assistant and verified against real GenRank.com responses and public data.",
 "hero_cap": "Theme 10 · Best with others — AI-generated background video (silent, 8 s loop)",
 "hero_kicker": "Theme 10 · Best with others",
 "hero_title": "Six AIs pick Korea.<br>Can a foreigner actually go?",
 "hero_lede": "Set days and ten taste sliders: a day-by-day route from six AIs (GenRank.com) — with real booking phones, 1330 interpretation and Korean call cards.",
 "days_label": "How many days?", "days_minus": "One day fewer", "days_plus": "One day more",
 "dials_summary": "Ten taste sliders — move one and the route is rebuilt", "dials_note": "Totals are rescaled to 100%. No-evidence themes stay locked at 0%.",
 "avoid_label": "Skip the AI #1s — hide places 5 of 6 AIs named together (sorting: this route only)", "default_course_note": "Default: 3 days, first visit — this route appears the moment you open the page.",
 "see_full": "See the whole route ↓",
 "banner_title": "Counting every AI answer", "bn_answers": "AI answers", "bn_interpreter": "answers mention ‘interpretation’", "bn_1330": "answers mention ‘1330’", "bn_english": "answers mention ‘English’",
 "banner_p": "Across 58 Korean GenRank.com questions and 348 AI answers this week (2026-12-27): 0 answers mention interpretation, 0 mention 1330, and only 2 mention English (both inside one answer to the ‘Korean restaurant for foreign guests’ question). So this site fills that gap with public data: real phone numbers, the 1330 line, and Korean call cards.",
 "banner_link": "How we counted · the numbers →",
 "course_h": "Your route, day by day", "course_sub": "The itinerary recalculates right here whenever you change a control. Distances are straight-line estimates; open each place's map link for real directions.",
 "like": "Like this route", "share": "Copy share link", "png": "Save route as PNG",
 "like_honest": "Likes are stored only in this browser (localStorage), not on a server. Someone opening your share link (#trip=…) gets their own local copy — we do not invent a ‘N people liked’ count.",
 "call_h": "Call & interpretation cards — book with a real phone number", "call_sub": "These rural village phone numbers come from Korea's official Public Data Portal dataset. The button opens your phone's dialer.",
 "village_tag": "Rural experience village", "within": "from", "program": "Programmes", "village_program": "Programmes", "call_now": "Call now", "listen": "Listen in Korean", "open_call_card": "Open call card",
 "k1330": "Call 1330 interpreter", "call_honest": "This page does not place the call or interpret — it links to your phone app (tel:) and to 1330.",
 "call_1330_note": "1330 is the Korea Tourism Organization's 24-hour free travel interpretation line (Korean, English, Chinese, Japanese and more; three-way interpretation for police, fire and medical services). Dial 1330 in Korea, +82-2-1330 from abroad.",
 "why_h": "Why this route — the evidence", "why_sub": "Every place comes from this week's GenRank.com AI answers. ‘AI mentions’ is the number of answers (out of six AI models) that named the place.",
 "th_stop": "Place", "th_theme": "Theme", "th_evidence": "AI answers naming it", "th_source": "Source",
 "why_honest": "GenRank.com measurement week 2026-12-27 · methodology 7.3. Being named often by AI is not a quality or sales ranking. This ordering is for this route only and does not restate GenRank.com's conclusions.",
 "themes_h": "10 themes", "day_n": "DAY", "unanimous_badge": "AI unanimous", "dist_from_prev": "straight line from previous",
 "evidence_k": "Named in", "evidence_k2": " AI answers", "evidence_q": "questions", "week_short": "measured", "call_card_link": "Call & 1330 card", "village_public": "public data",
 "status_label": {"full": "strong evidence", "partial": "partial evidence", "public": "public data added", "products": "products only", "none": "no evidence"},
 "theme_n": "Theme", "theme_stat_k": "GenRank questions", "theme_ans_k": "answers", "use_theme": "Build a route with this theme",
 "theme_places_h": "Places in this theme (by AI answers)", "no_places": "No domestic place with usable evidence.",
 "products_h": "Traditional liquor list (answers to four GenRank.com questions)", "products_sub": "GenRank.com has no ‘where to drink’ place question. Only product answers exist, so they are shown here and never used as itinerary stops.",
 "theme_questions_h": "GenRank.com questions behind this theme", "answers_unit": "answers", "old_week": "not run this week (latest value)", "theme_cats_h": "Related GenRank.com categories", "brands_unit": "brands",
 "theme_honest": "Measured by GenRank.com in the week of 2026-12-27. Mention counts are not a quality ranking.",
 "place_k": "Place", "rank_word": "in", "unanimous_note": "AI unanimous — 5 or more of the six AIs named this place together in one question. Turning on ‘Skip the AI #1s’ removes it.",
 "answer_from": "see the answer", "place_evidence_h": "Questions and answers where this place appears", "th_question": "Question", "th_answers": "answers / total", "th_week": "Measured",
 "place_villages_h": "Rural experience villages nearby (phone booking)", "place_villages_sub": "Villages with a phone number within 30 km of this GenRank.com anchor (quiet beach, island or campsite) — from the Public Data Portal rural village standard dataset.",
 "place_where_h": "Location", "place_geo_note": "Coordinates come from OpenStreetMap Nominatim and are used only to cluster a day and estimate straight-line distance. Map links search by place name.",
 "place_honest": "We did not verify whether this place has official foreign-language information or an online booking page (‘not verified’). This site does not use TourAPI or other official tourism datasets.",
 "back_to_theme": "Back to theme:",
 "nav_question": "Question", "question_k": "GenRank.com question", "week": "Measured", "themes_word": "Themes",
 "open_genrank_q": "Open the GenRank.com question page", "q_top_h": "Places six AIs named for this question", "q_no_answers": "This question had no answers this week (GenRank.com did not run it).",
 "q_honest": "Answer counts are the successful responses out of six AI models. Full answer texts are on the GenRank.com question page.",
 "nav_category": "Category", "category_k": "GenRank.com category", "week_label": "week",
 "open_genrank_c": "Open the GenRank.com category", "open_genrank_edition": "Open this week's ranking", "cat_places_h": "Domestic places from this category in our snapshot", "cat_places_sub": "Only places verified as domestic, in category-rank order. Overseas places are left out — see GenRank.com for the full ranking.",
 "th_rank": "Rank", "th_place": "Place", "th_themes": "Themes", "cat_honest": "GenRank.com measurement week 2026-12-27 · ranks and scores as published by GenRank.com.",
 "nav_course": "Routes", "course_k": "Route", "days_unit": " days", "avoid_short": "Skip the AI #1s: on", "adjust_this": "Adjust this route on the home page", "course_honest": "This is an example route built from fixed length and sliders. Change them on the home page and it recalculates at once.",
 "call_k": "Call & interpretation card", "call_kind": {"village": "Rural experience village · phone booking", "place": "Place · taxi & restaurant card"}, "anchor": "Anchor", "homepage": "Homepage",
 "village_source_note": "Source: Public Data Portal rural experience village standard dataset (Korea Rural Community Corporation) · reference date", "reference_date": "reference date",
 "theme_word": "Theme", "speak_label": "Big Korean sentences", "copy_btn": "Copy",
 "k1330_h": "1330 — Korea Tourism Organization 24h free travel interpretation", "k1330_p": "You can talk even if you don't speak Korean. Call 1330 and ask for Korean–English interpretation. 24 hours, free, mainly English, Chinese and Japanese (also Russian, Vietnamese, Thai, Malay, Indonesian and more). They also do three-way interpretation with police, fire and hospitals.",
 "k1330_honest": "1330 is run by the Korea Tourism Organization. Dial 1330 in Korea, +82-2-1330 from abroad.",
 "back": "Back",
 "finding_k": "Finding", "finding_h": "The AIs never once mentioned Korea's 1330 interpretation line", "finding_lede": "We counted every word of all 348 AI answers to 58 Korean GenRank.com questions this week: ‘interpretation’ 0 answers, ‘1330’ 0, ‘English’ 2 (both inside one answer to the ‘Korean restaurant for foreign guests’ question). Six AIs recommend places in Korea without saying anything a foreigner needs to book or phone.",
 "big_q": "questions this week", "big_a": "AI answers (6 models)", "big_interp": "answers mention ‘interpretation’", "big_1330": "answers mention ‘1330’", "big_english": "answers mention ‘English’", "big_foreigner": "answers mention ‘foreigner’",
 "finding_how_h": "How we counted", "finding_how_1": "We pulled all 348 answers (six models) to the 58 questions measured this week (2026-12-27) through the GenRank.com API v2 and counted words in the raw answer text — no summarising, no translation.",
 "finding_how_2": "URLs, markdown link targets and domain names (english.visitkorea.or.kr) were stripped first. Digits 1330 inside map-link IDs (place/1330xxxx) and the hiking trail name ‘Untangodo 1330’ were not counted as ‘1330’.",
 "finding_how_3": "The ‘Korean restaurant for foreign guests’ question itself asks about foreigners, so it is shown separately: 6 of the 13 ‘foreigner’ answers come from that question.",
 "finding_table_h": "Word counts (this week's 348 answers)", "th_term": "Word", "th_answer_count": "Answers containing it", "th_occurrences": "Occurrences",
 "finding_table_note": "‘Reservation’ appears in 103 answers, but mostly as a one-line warning that booking may be needed — there is no booking phone number, no English call script, no interpretation guidance.",
 "finding_examples_h": "Raw examples", "term_labels": {"foreigner": "Examples with ‘foreigner’", "english": "Examples with ‘English’"},
 "finding_honesty_h": "In full — what we leave in", "finding_honesty_1": "GenRank.com measured 58 questions this week (348 answers). Of the 67 questions we pulled, 6 were not run this week and returned their latest older measurement (2026-09-27 or 2026-10-25, 23 answers), and 3 had no answers. All 67 questions and 376 answers are kept in the snapshot.",
 "finding_honesty_2": "The sample is the GenRank.com questions we chose for the ten themes (a part of all GenRank.com questions). It is ‘none of these 58 questions and 348 answers’, not ‘no AI ever’.",
 "finding_honesty_3": "Word counting is automatic and does not judge context: ‘popular with foreigners’ counts as a mention, while an actual sentence like ‘English booking available’ is very rare, as the examples show.",
 "finding_honesty_4": "Headline numbers are this week's (2026-12-27). Across all 376 answers including older measurements: ‘foreigner’ 16, ‘English’ 2, ‘interpretation’ 0, ‘1330’ 0.",
 "finding_repro_h": "Count it again (reproduce)", "notfound_h": "Page not found", "notfound_p": "Check the address or go back to the home page.",
 "about_k": "About", "about_h": "What this service is — and what it does not do", "about_lede": "Ten Flavors is a free static website that uses six AI models' recommendations (GenRank.com) as the evidence for a Korea itinerary, then fills the gap with public data and call cards: can a foreigner actually book and talk on the phone?",
 "about_how_h": "How the route is calculated", "about_how_1": "Weight w(place, theme) = number of AI answers (out of this theme's answers) that named the place ÷ the theme's maximum (0–1).",
 "about_how_2": "Your percentages pct (rescaled to 100%) first pick the regions and day blocks. Each day stays inside one zone, and islands (Jeju, Ulleungdo, the south coast) only come as whole blocks. Each day is filled on a timetable: morning, lunch, afternoon, stay, dinner — check-in from 15:00, check-out by 11:00, day ends before 22:30.",
 "about_how_3": "Place score = Σ(theme % × theme weight). GenRank AI picks carry a weight measured from answer mentions (0–1); the added OpenStreetMap local places carry a category fit (max 0.30). A leg over 45 minutes inside a zone is skipped, and a slot is dropped when it falls outside a verified opening time. Travel lines show walking/transit estimates from straight-line distance.",
 "about_how_4": "‘Skip the AI #1s’ removes places that 5 of 6 AIs named together in one question. That is a sorting rule for this route, not a quality ranking.",
 "about_sources_h": "Data and licences", "th_data": "Data", "th_what": "What", "th_link": "Link",
 "src_genrank_row": "67 Korean questions (58 this week) · 376 AI answers (348 this week) · 17 category rankings",
 "src_village_row": "Village name, programmes, phone number, homepage, address, lat/lon (Public Data Portal, file download without login)",
 "rows_unit": "rows", "phone_known": "with a phone number", "reference_date": "data reference date",
 "src_osm_row": "Place coordinates (day clustering and straight-line estimates only). Search results by place name; a few same-name mismatches were corrected by hand.",
 "src_1330_row": "Korea Tourism Organization 24h free travel interpretation — we only link the phone number (this app does not interpret).",
 "src_font_row": "Body typeface (subset woff2)",
 "about_limits_h": "Limits — what it does not do", "about_limit_1": "It does not place calls and does not interpret or guide. It only shows tel: links and the 1330 number.",
 "about_limit_2": "Whether a place has official foreign-language information or an online booking page was not verified with official tourism data such as TourAPI (needs registration), so we never claim it — the badge says ‘not verified’.",
 "about_limit_3": "Likes do not accumulate on a server; they are stored in your browser only. We did not invent a ‘N people liked’ count and do not count likes across share links.",
 "about_limit_4": "Travel distances/times are straight-line estimates. Real directions are handed to Kakao Map, Naver Map and Google Maps links.",
 "about_limit_5": "GenRank.com measurements refresh weekly (week of 2026-12-27). AI mention counts are not quality or sales rankings.",
 "about_limit_6": "Rural village phone numbers and programmes come from public data with a reference date of 2026-09-22 and may have changed — check before calling. Opening hours, phones and websites of OpenStreetMap local places are contributor tags and may differ from reality.",
 "src_local_row": "Real Korean places — name, address, phone, website, opening hours and coordinates from OpenStreetMap contributors (ODbL). Only entries with a name/address/phone/website are kept, under a per-zone cap.",
 "about_local_h": "Real Korean places added (Local verified)",
 "about_ai_h": "AI tools and production", "about_ai_1": "The hero background video (theme 10, 8 s, silent) was generated in-house with an image-generation then a video-generation AI tool (no third-party stock, no rights issues).",
 "about_ai_2": "The interface, copy, code and tests were written by an AI assistant and verified against real GenRank.com API v2 responses and public data.",
 "about_ai_3": "Credits: GenRank.com · Public Data Portal (Korea Rural Community Corporation) · © OpenStreetMap contributors (ODbL) · Pretendard (SIL OFL 1.1).",
 "about_foot": "Every number on this page can be recounted by anyone with the reproduce command and raw hashes (/finding/).",
 "notes": {
  "arrive": "Arrive · drop your bags at the hotel (check-in from 15:00; luggage storage is standard)",
  "checkout": "Check out — by 11:00",
  "transfer": "",
  "return": "Back to the hotel (before the last train)",
  "depart": "Head to the airport / station — allow 60 min for a domestic flight, 20 min for KTX",
  "free_morning": "Free morning — no GenRank place left in this area",
  "free_lunch": "Lunch on your own — no GenRank restaurant here (pick one on the map)",
  "lunch_onsite": "Lunch on site — it is a full-day stop, so no GenRank restaurant is scheduled",
  "free_afternoon": "Free afternoon — no GenRank place left in this area",
  "free_dinner": "Dinner on your own — no GenRank dinner restaurant here",
  "no_stay": "No GenRank hotel for this region — book locally (map / booking site)"
 },
 "mode": {"walk": "walk", "transit": "transit", "rail": "KTX/rail", "flight": "flight", "bus": "bus", "ferry": "ferry", "metro": "metro"},
 "role": {"arrival": "Arrival day", "normal": "Day plan", "travel_in": "Travel day", "final": "Departure day", "travel_in_final": "Travel + departure day"},
 "hp": {"verified": "Hours checked", "check": "Hours & closed days: check map", "check_map": "Check on the map", "closed": "Closed", "break": "Break", "full": "Full day", "travel": "Travel", "transfer": "Transfer", "move": "Move", "km": "km", "min": "min", "stay_night": "Stay", "day_region": "Region", "zone": "Area", "notes_h": "Day notes", "transit_h": "Local transit", "checkout_by": "Check out by 11:00", "checkin_from": "Check-in from 15:00", "no_hours_src": "Not checked yet — see the map"}
},
}


# ── 2026-12-31 추가 문구: 음식 0% 메모 · 이동·교통 가이드 · 장소 사진 표기 ──────────────
UI["ko"]["nav_guide"] = "이동·교통"
UI["ko"]["hp"].update({"rep_photo": "대표 사진"})
UI["ko"]["notes"].update({
 "free_lunch_zero": "점심 자유 식사 — 음식 테마를 0%로 두어 GenRank 식당을 넣지 않았습니다(지도에서 고르세요)",
 "free_dinner_zero": "저녁 자유 식사 — 음식 테마를 0%로 두어 GenRank 식당을 넣지 않았습니다(지도에서 고르세요)",
})
UI["ko"].update({
 "course_guide_hint": "지하철·버스·택시 어떻게 타나요? 이동·교통 안내 보기 ↓",
 "ga_kicker": "Getting Around Korea",
 "ga_h": "Getting Around Korea — 교통카드·지하철·택시",
 "ga_lede": "외국인 여행자가 실제로 교통카드를 사고, 지하철·버스를 타고, 택시를 부르는 방법을 공식 안내와 보도 기준으로 정리했습니다(2026-12-31 확인).",
 "ga_c1_h": "① T-money 교통카드",
 "ga_c1_p": "편의점(GS25·CU·7-Eleven·이마트24)에서 카드 구입(기본 3,000원·여행자용 Tmoney Travel Card 4,000원), 현금으로 충전(1,000~90,000원 단위). 지하철·버스는 탈 때와 내릴 때 꼭 찍고, 내린 뒤 30분 안(21:00~07:00는 60분)에 갈아타면 한 번 요금입니다.",
 "ga_c2_h": "② 기후동행카드 단기권 vs WOWPASS",
 "ga_c2_p": "서울만 다니며 하루 3번 이상 타면 기후동행카드 단기권(1일 5,000원~7일 20,000원 + 실물카드 3,000원, 서울 지하철·서울 면허 버스 무제한). 현금 환전·결제·교통을 한 장으로 쓰려면 WOWPASS(최초 발급 6,000원, 충전·결제 수수료 0원, 환율 마진 있음).",
 "ga_c3_h": "③ 택시 — 외국인은 k.ride · Kakao T · Uber",
 "ga_c3_p": "k.ride: 카카오의 외국인 전용 택시 앱(영어·일본어·중국어, 해외 카드·PayPal·알리페이+ 자동결제, 요금 미리 확인). Uber: 이미 쓰는 계정 그대로, 한국에서는 법인택시를 부릅니다. 길에서 잡으면 미터기 요금을 현금·카드·T-money로 냅니다.",
 "ga_more": "교통카드·지하철·택시 전체 안내 보기 →",
 "guide_k": "이동·교통",
 "guide_h": "Getting Around Korea — 교통카드·지하철·택시 가이드",
 "guide_lede": "한국에서 외국인 여행자가 교통카드를 사고 충전하는 법, 지하철·버스를 타고 갈아타는 법, 택시 앱(k.ride·Kakao T·Uber)을 고르는 법, 기사님께 보여 줄 한국어 카드까지 한 장에 정리했습니다.",
 "guide_checked": "2026-12-31 기준, 각 기관 공식 안내·보도로 확인한 값입니다. 요금과 제도는 바뀔 수 있으니 타기 전에 공식 안내를 다시 확인하세요.",
 "g_quick_h": "30초 요약",
 "g_quick": [
  "① 편의점에서 T-money 카드(3,000~4,000원)를 사서 현금으로 충전하고, 지하철·버스에서 탈 때·내릴 때 꼭 찍는다.",
  "② 서울 안에서만 하루 3~4번 이상 탄다면 기후동행카드 단기권(1일 5,000원~7일 20,000원, 카드값 3,000원 별도)이 더 싸다.",
  "③ 현금 환전·가게 결제·교통을 한 장으로 쓰려면 WOWPASS(발급 6,000원). 해외 카드 수수료가 낮다면 그냥 본인 카드 + T-money가 낫다.",
  "④ 택시는 출국 전에 k.ride(외국인 전용) 또는 Uber 앱에 카드를 등록해 두면 한국어 없이도 타고 자동결제된다."
 ],
 "g_tmoney_h": "1. T-money 교통카드 — 사기·충전·환불",
 "g_tmoney_rows": [
  ["어디서 사나", "GS25·CU·7-Eleven·이마트24·미니스톱·스토리웨이 등 편의점, 지하철역 고객안전실·i센터. 인천공항 버스 매표소에서도 여행자용 Tmoney Travel Card(4,000원) 판매. 기본 카드 약 3,000원 — 카드값은 환불되지 않는다."],
  ["충전", "현금(원화)만. 편의점·지하철역 충전기·역 안내센터, 티머니타운(서울역 10번 출구). 1,000원 단위로 1회 1,000~90,000원, 카드당 최대 잔액 500,000원."],
  ["요금(서울 성인, 2026년 12월)", "지하철 기본 1,550원(1회권 1,650원), 시내버스 1,500원. 10km 초과 시 5km마다 100원 추가. 현금을 받지 않는 버스가 많다."],
  ["탑승·하차 태그", "지하철·버스 모두 탈 때 찍고 내릴 때도 찍는다. 2026년 3월 7일부터 서울 지하철에서 내릴 때 안 찍으면 다음 승차 때 기본요금이 한 번 더 붙는다."],
  ["환승 30분 규칙", "내린 뒤 30분 안(21:00~07:00는 60분)에 다시 타면 한 번 요금으로 계산. 1회 최대 4번 환승(5회 탑승). 같은 노선 버스끼리는 환승이 아니다."],
  ["환불", "T-money를 파는 편의점에서 현금으로 환불(수수료 500원). 잔액 한도: CU·이마트24 30,000원까지, 7-Eleven 20,000원까지, GS25 20,000원 미만. 카드값은 환불 안 됨."],
 ],
 "g_wow_h": "2. WOWPASS — 외국인 전용 선불카드(결제+교통)",
 "g_wow_rows": [
  ["무엇", "외국 여권으로 만드는 선불카드. WOWPASS 잔액(가게 결제, 카드를 IC칩에 꽂아 결제)과 T-money 잔액(지하철·버스 탭)이 따로 있다."],
  ["비용", "최초 발급(회원등록) 6,000원 — 환불 불가. 환전·결제·연회비는 무료(환율에 마진이 붙는다). 현금 인출 1회 1,000원(최대 100,000원). 재발급 3,000~4,000원."],
  ["충전", "WOWPASS 기계에서 16개국 통화 현금 충전(수수료 0원). T-money 잔액은 지하철 충전기·편의점에서 원화 현금으로 충전하거나, 앱에서 WOWPASS 잔액을 T-money로 옮긴다(한 방향, 2025-12-01부터 건당 500원)."],
  ["한도·장소", "잔액 최대 1,000,000원. 기계: 인천공항 T1·T2(CU), 김포공항, 제주공항, 서울 주요 역·명소. WOW Exchange 기계에서 원화 현금 인출 가능."],
  ["언제 유리", "현금을 바꿔 가게 결제와 교통을 한 장으로 쓰고 싶을 때. 온라인·배달 앱 결제는 안 된다."],
 ],
 "g_climate_h": "3. 기후동행카드 단기권 — 서울 무제한 교통",
 "g_climate_rows": [
  ["가격(2026-10-01 기준)", "1일권 5,000원 · 2일권 8,000원 · 3일권 10,000원 · 5일권 15,000원 · 7일권 20,000원. 실물카드값 3,000원 별도(환불 안 됨)."],
  ["무엇이 되나", "서울 지역 지하철 + 인천공항 1·2터미널역 하차(그 역에서 타기는 불가) + 서울시 면허 시내·마을·심야·순환버스. 2026년 10월 1일부터 서울 밖(김포·고양·과천·성남·하남 등)은 빠졌다."],
  ["안 되는 것", "신분당선, GTX, 서울 밖 지하철, 광역버스·공항버스, 따릉이, 한강버스. 범위 밖 역에서 내리면 별도 운임."],
  ["사는 곳·충전", "1~8호선 역의 신형 교통카드 발매기(2026-03-17부터 해외 발급 카드로 구매 가능, 수수료 약 3.7%) 또는 9호선·우이신설선·신림선 주변 편의점. 안드로이드(OS 12+)는 '모바일 티머니' 앱. 아이폰·외국인은 실물카드가 안전."],
  ["사용·환불", "충전한 날이 첫날(그날 첫차~마지막 날 막차, 익일 04시까지). 미리 충전 불가. 환불은 사용 기간 안에 500원 수수료를 내고 '티머니 카드&페이' 홈페이지 등록 후 신청. 국내 계좌가 없으면 티머니 본사에서 현금 환불 문의. 30일권은 2026-10-01 종료."],
  ["언제 이득", "서울 안에서 하루 3~4번 이상 탈 때. 서울 밖 당일치기(경기·강원·전주 등)가 많은 일정이면 T-money가 낫다."],
 ],
 "g_use_h": "4. 지하철·버스 타는 법",
 "g_use": [
  "지하철역에서 카드를 개찰구에 댄다(탭 인). 나올 때도 반드시 댄다(탭 아웃) — 안 찍으면 다음에 기본요금이 추가된다.",
  "환승은 내린 뒤 30분 안(21:00~07:00는 60분)에 다시 태그. 환승역에서는 표지판의 출구 번호를 보고 나간다.",
  "서울 지하철은 대략 05:30~23:30 운행(일부 노선 24:00), 막차는 노선·역마다 이르다. 이 일정표는 21시 전에 하루 일정을 끝낸다.",
  "버스 색: 파랑 간선, 초록 지선, 빨강 광역, 노랑 순환. 정류장 표지판의 번호·색과 앱의 번호·색이 같으면 맞는 버스다.",
  "KTX·시외버스는 코레일/터미널에서 예매한다. 공항철도는 인천공항에서 서울역까지 43분, 다른 교통카드와 같은 T-money로 탄다.",
 ],
 "g_map_h": "5. 네이버 지도 · 카카오맵 영문 사용법",
 "g_map": [
  "네이버 지도(NAVER Map): 앱 설치 → 프로필(MY) → 설정(톱니) → Language → English. 휴대폰 언어를 English로 쓰면 자동으로 영문으로 열린다.",
  "길찾기에서 대중교통을 고르면 출구 번호, 환승 통로와 가까운 칸, 실시간 도착, 내릴 역 알림까지 나온다. 영어 검색이 안 되는 작은 가게는 장소 카드의 한국어 이름을 복사해 붙여넣는다.",
  "카카오맵(KakaoMap): 메뉴(≡) → 설정 → 앱 설정 → Language → English. 영문은 일부만 지원(둘째 선택지로 쓰면 좋다).",
  "구글 지도는 한국에서 도보·운전 길찾기가 안 된다 — 후기·사진 보기용으로만.",
 ],
 "g_taxi_h": "6. 택시 부르는 방법 — 외국인 전용 안내",
 "g_taxi_lede": "한국 택시는 모두 요금계(미터기)로 다니고, 셋 다 법인택시를 부른다. 다른 점은 가입·결제·수수료뿐이다. 아래는 2026-12-31 기준 공식 앱 안내와 보도로 확인했다.",
 "g_taxi_head": ["앱", "가입", "외국 카드 결제", "추가 비용", "이럴 때"],
 "g_taxi_rows": [
  ["k.ride (카카오, 외국인 전용)", "전화번호·이메일·Google·Apple. 한국 계정/번호 불필요", "가능 — 해외 Visa·Mastercard·Amex, PayPal, 알리페이+, 위챗페이. 한국 카드는 안 됨. 자동결제만", "서비스 수수료가 붙는다(2024~2026 보도 약 10%, Booking 전에 표시되는 금액 확인)", "한국어 없이 처음 부를 때. 인터페이스 영어·일본어·중국어, 목적지 검색·기사 채팅 100여 개 언어 번역"],
  ["Kakao T (한국 1등)", "카카오 계정 + 휴대폰 문자 인증(한국 밖 번호도 가능)", "해외 Visa·Mastercard·Amex·JCB 자동결제 등록 가능. 일반 호출은 '기사님께 직접결제'(현금·카드·T-money) 선택 가능", "일반 호출은 추가 요금 없음", "차가 가장 많다. 이미 카카오를 쓰거나, 현장에서 직접 결제하고 싶을 때"],
  ["Uber", "이미 쓰는 Uber 계정 그대로", "저장된 카드 또는 '현장 결제'(기사님께 현금·카드). 해외 카드 등록은 보장 안 됨", "Speed Call +3,000원, Green +1,000원(요금에 포함). 취소 수수료 최대 2,000원", "앱을 새로 만들기 싫을 때. 서울·부산·인천 강함, 지방은 차가 적다"],
  ["길에서 잡기", "없음", "현금·카드·T-money(차 안 단말기). 해외 카드 가능", "미터기 요금만(심야 할증 있음)", "앱이 안 될 때. 손을 들어 잡고, 아래 한국어 카드를 보여 준다"],
 ],
 "g_taxi_tips_h": "택시 탈 때 주의할 점",
 "g_taxi_tips": [
  "표시등이 켜진 '빈차'만 선다. 앞 유리 오른쪽의 회사명·번호가 있는 일반 택시를 타고, 부르지 않은 차가 먼저 말을 걸고 큰 요금을 부르면 타지 않는다.",
  "출발 전에 기사님이 미터기를 켜는지 본다. 앱 호출은 도착 예정 차량의 번호판·차종을 확인하고 탄다.",
  "앱에서 자동결제로 불렀으면 내릴 때 기사님께 또 내지 않는다. 호출 화면의 결제 방식을 확인.",
  "카드 결제가 거절되면 현금·T-money가 대안. 영수증이 필요하면 카드에 영수증을 요청한다.",
  "심야(22:00 이후)에는 할증이 붙는다. 인천공항·김포공항·제주공항은 k.ride 공항 픽업 예약이 가능하다(2026년 6월부터).",
 ],
 "g_card_h": "기사님께 보여 주는 한국어 카드",
 "g_card_lede": "큰 글씨로 기사님께 보여 주고, 필요하면 버튼으로 한국어를 듣거나 복사하세요. 아래 '장소별 카드'처럼 일정의 어느 장소든 택시 문장이 들어 있는 전화·통역 카드가 따로 있습니다.",
 "g_card_cards": [
  {"label": "① 목적지 — 이 주소로 가 주세요 (주소를 함께 보여 주세요)", "ko": "기사님, 이 주소로 가 주세요.", "rom": "Gisanim, i juso-ro ga juseyo.", "en": "Driver, please take me to this address."},
  {"label": "② 결제 — 카드로 결제할게요", "ko": "카드로 결제할게요.", "rom": "Kadeu-ro gyeolje-halkkeyo.", "en": "I'll pay by card."},
  {"label": "③ 정차 — 여기서 세워 주세요", "ko": "여기서 세워 주세요.", "rom": "Yeogiseo sewo juseyo.", "en": "Please stop here."},
  {"label": "④ 영수증 — 영수증 주세요", "ko": "영수증 주세요.", "rom": "Yeongsujeung juseyo.", "en": "Could I have a receipt, please?"},
 ],
 "g_card_stops_h": "장소별 한국어 택시 카드 바로가기",
 "g_src_h": "출처 (2026-12-31 확인)",
 "g_src_note": "가격·요금·지원 범위는 기관 공식 안내를, 일부 보도 수치는 출처를 함께 적었습니다. 제도가 바뀌면 이 표가 낡을 수 있습니다.",
 "img_credit_h": "장소 사진 출처와 라이선스",
 "img_credit_note": "장소 사진은 Wikimedia Commons 의 자유 라이선스 사진 중 2026-12-31 눈으로 검수한 것만 씁니다(장소 일치·한국 확인). 맞는 실제 사진이 없으면 해외 사진을 대신 붙이지 않고, 장소 이름과 지역을 새긴 타이포 카드를 'Representative photo · typographic card (not a photo of this place)' 로 정직하게 표기합니다. 농어촌 마을은 모두 타이포 카드입니다.",
})

UI["en"]["nav_guide"] = "Getting around"
UI["en"]["hp"].update({"rep_photo": "Representative photo"})
UI["en"]["notes"].update({
 "free_lunch_zero": "Free meal break (food theme set to 0%) — no GenRank restaurant is scheduled; pick one on the map",
 "free_dinner_zero": "Free dinner break (food theme set to 0%) — no GenRank restaurant is scheduled; pick one on the map",
})
UI["en"].update({
 "course_guide_hint": "Taking the subway or a taxi? How to buy a card and ride ↓",
 "ga_kicker": "Getting Around Korea",
 "ga_h": "Getting Around Korea — transit cards, subway & taxis",
 "ga_lede": "How a foreign visitor actually buys a transit card, rides subway and buses, and calls a taxi in Korea — checked against official guidance and reporting on 2026-12-31.",
 "ga_c1_h": "① T-money transit card",
 "ga_c1_p": "Buy the card at a convenience store (GS25, CU, 7-Eleven, emart24; basic card about ₩3,000, Tmoney Travel Card ₩4,000) and top up with cash (₩1,000–₩90,000 per top-up). Tap in and tap out on every subway and bus; re-board within 30 minutes (60 min 21:00–07:00) and it counts as one fare.",
 "ga_c2_h": "② Climate Card short-term pass vs WOWPASS",
 "ga_c2_p": "If you stay in Seoul and ride 3+ times a day, the Climate Card short-term pass (1 day ₩5,000 – 7 days ₩20,000, plus ₩3,000 for the physical card; unlimited Seoul subway and Seoul-licensed buses) is cheaper. For cash exchange + card payments + transit in one card, use WOWPASS (₩6,000 to issue, no top-up or payment fee, margin in the exchange rate).",
 "ga_c3_h": "③ Taxis — k.ride, Kakao T or Uber",
 "ga_c3_p": "k.ride is Kakao's app for foreign visitors (English, Japanese, Chinese; overseas cards, PayPal, Alipay+ auto-payment; fare shown before you book). Uber works with the account you already have and calls licensed taxis in Korea. A taxi hailed on the street takes cash, card or T-money at the meter.",
 "ga_more": "Full transit, card & taxi guide →",
 "guide_k": "Getting around",
 "guide_h": "Getting Around Korea — transit cards, subway & taxi guide",
 "guide_lede": "Buying and topping up a transit card, riding and transferring on the subway and buses, choosing between k.ride, Kakao T and Uber, and Korean cards to show the driver — all on one page.",
 "guide_checked": "Checked 2026-12-31 against official guidance and reporting. Fares and rules change — confirm on the official page before you ride.",
 "g_quick_h": "The 30-second version",
 "g_quick": [
  "① Buy a T-money card at a convenience store (₩3,000–4,000), top it up with cash, and tap in and tap out on every subway and bus.",
  "② Staying in Seoul and riding 3–4+ times a day? The Climate Card short-term pass (₩5,000 for 1 day – ₩20,000 for 7 days, ₩3,000 card separate) is cheaper.",
  "③ Want cash exchange, shop payments and transit on one card? WOWPASS (₩6,000 to issue). If your own card has low foreign fees, your card + T-money is simpler.",
  "④ For taxis, register a card in k.ride (built for visitors) or Uber before you fly — no Korean needed, charged automatically."
 ],
 "g_tmoney_h": "1. T-money card — buy, top up, refund",
 "g_tmoney_rows": [
  ["Where to buy", "Convenience stores (GS25, CU, 7-Eleven, emart24, Ministop, StoryWay) and subway station customer centres. The Tmoney Travel Card (₩4,000) is also sold at the Incheon Airport bus ticket counter. A basic card is about ₩3,000 — the card price is not refunded."],
  ["Top-up", "Cash (Korean won) only: convenience stores, subway top-up machines and station centres, Tmoney Town (Seoul Station exit 10). In ₩1,000 units, ₩1,000–₩90,000 per top-up, maximum balance ₩500,000."],
  ["Fares (Seoul adult, Dec 2026)", "Subway base fare ₩1,550 (single-ride ticket ₩1,650); city bus ₩1,500. ₩100 more per 5 km beyond 10 km. Many buses do not take cash."],
  ["Tap in, tap out", "Tap on boarding and again on getting off, on subway and bus. Since 7 March 2026, leaving a Seoul subway station without tapping out adds the base fare to your next ride."],
  ["The 30-minute transfer rule", "Tap off, then board again within 30 minutes (60 minutes between 21:00 and 07:00) to continue on one fare — up to 4 transfers (5 rides). Returning to the same bus route is not a transfer."],
  ["Refund", "Cash refund at T-money stores minus a ₩500 fee. Store refund limits: CU and emart24 up to ₩30,000, 7-Eleven up to ₩20,000, GS25 under ₩20,000. Card price is not refunded."],
 ],
 "g_wow_h": "2. WOWPASS — prepaid card for foreign visitors (payments + transit)",
 "g_wow_rows": [
  ["What it is", "A prepaid card made with your passport. It has two separate balances: WOWPASS balance (insert the chip to pay in shops) and T-money balance (tap for subway and buses)."],
  ["Fees", "First issue (membership) ₩6,000, non-refundable. No exchange fee, payment fee or annual fee (a margin sits in the exchange rate). Cash withdrawal ₩1,000 each (up to ₩100,000). Reissue ₩3,000–4,000."],
  ["Top-up", "Cash in 16 currencies at WOWPASS machines (no top-up fee). Top up the T-money side with won cash at subway machines or convenience stores, or move money from the WOWPASS balance to T-money in the app (one way; ₩500 per transfer since 1 Dec 2025)."],
  ["Limits & machines", "Balance up to ₩1,000,000. Machines at Incheon Airport T1/T2 (CU), Gimpo Airport, Jeju Airport and major Seoul stations. WOW Exchange machines also give won cash."],
  ["When it pays off", "When you carry cash and want one card for exchange, shop payments and transit. It does not work for online or delivery-app payments."],
 ],
 "g_climate_h": "3. Climate Card short-term pass — unlimited Seoul transit",
 "g_climate_rows": [
  ["Prices (from 1 Oct 2026)", "1 day ₩5,000 · 2 days ₩8,000 · 3 days ₩10,000 · 5 days ₩15,000 · 7 days ₩20,000. Physical card ₩3,000 separate (not refunded)."],
  ["What it covers", "Seoul subway + getting off at Incheon Airport T1/T2 (cannot board there) + Seoul-licensed city, village, late-night and circular buses. From 1 Oct 2026 coverage shrank to Seoul only (Gimpo, Goyang, Gwacheon, Seongnam, Hanam etc. dropped)."],
  ["Not covered", "Sinbundang Line, GTX, subway outside Seoul, wide-area and airport buses, Ddareungi bikes, Hangang Bus. Getting off outside the covered stations means a separate fare."],
  ["Where to buy & charge", "New transport-card kiosks at Lines 1–8 stations (foreign-issued cards accepted since 17 Mar 2026; about 3.7% service fee), or convenience stores near Lines 9, Ui-Sinseol and Sillim. Android (OS 12+) can use the Mobile T-money app; iPhone users and visitors are safest with the physical card."],
  ["Use & refund", "The day you charge is day 1 (first train that day to last train on the final day, about 04:00 next day). Cannot be charged in advance. Refund within the validity period minus ₩500 after registering the card on the Tmoney Card&Pay site; visitors without a Korean bank account ask at Tmoney HQ for a cash refund. The 30-day pass ended on 1 Oct 2026."],
  ["When it pays off", "3–4+ rides inside Seoul per day. If you do day trips outside Seoul most days, T-money is better."],
 ],
 "g_use_h": "4. Riding the subway and buses",
 "g_use": [
  "Tap your card on the gate when you enter (tap in) and — always — when you leave (tap out). Without tapping out, the base fare is charged again on your next ride.",
  "Transfers: tap again within 30 minutes of tapping off (60 minutes 21:00–07:00). In big stations, follow the exit number on the signs.",
  "Seoul metro runs about 05:30–23:30 (some lines to 24:00); last trains vary by line and station and are earlier on Sundays. This itinerary finishes each day before about 21:00.",
  "Bus colours match the stop signs: blue trunk, green local, red wide-area, yellow circular. If the number and colour in the app match the sign above you, it is your bus.",
  "KTX and intercity buses are booked at Korail or the terminal. The Airport Railroad takes 43 minutes from Incheon Airport to Seoul Station and takes the same T-money card.",
 ],
 "g_map_h": "5. Naver Map and KakaoMap in English",
 "g_map": [
  "NAVER Map: install the app → profile (MY) → settings (gear) → Language → English. If your phone is in English, the app opens in English.",
  "In directions, choose transit to see the exit number, the carriage nearest the transfer, live arrivals and a get-off alert. If English search misses a small shop, paste the Korean name from the place card.",
  "KakaoMap: menu (≡) → settings → app settings → Language → English. English is partial — use it as a second opinion.",
  "Google Maps has no walking or driving directions in Korea — keep it for reviews and photos.",
 ],
 "g_taxi_h": "6. How to take a taxi — for foreign visitors",
 "g_taxi_lede": "All Korean taxis run on a meter, and all three apps call licensed taxis. The differences are sign-up, payment and fees. Facts below were checked on 2026-12-31 against the apps' own guidance and reporting.",
 "g_taxi_head": ["App", "Sign-up", "Foreign card payment", "Extra cost", "Best for"],
 "g_taxi_rows": [
  ["k.ride (Kakao, for visitors)", "Phone, email, Google or Apple. No Korean number or Kakao account", "Yes — overseas Visa, Mastercard, Amex, PayPal, Alipay+, WeChat Pay. Korean cards are not accepted. Auto-payment only", "A service fee applies (about 10% in 2024–2026 reporting; check the total shown before booking)", "First-timers without Korean. Interface in English, Japanese and Chinese; destination search and driver chat translated across 100+ languages"],
  ["Kakao T (Korea's #1)", "Kakao account + SMS check to your phone (foreign numbers work)", "Overseas Visa, Mastercard, Amex and JCB can be registered for auto-pay. On regular calls choose 'pay the driver' (cash, card, T-money)", "None on a regular call", "The most cars. If you already use Kakao, or want to pay the driver directly"],
  ["Uber", "The Uber account you already have", "Your saved card or 'in-person payment' to the driver. Foreign card in-app is not guaranteed", "Speed Call +₩3,000, Green +₩1,000 (included). Cancellation up to ₩2,000", "If you don't want a new app. Strong in Seoul, Busan and Incheon; thin elsewhere"],
  ["Street hail", "None", "Cash, card or T-money (card reader in the car). Foreign cards accepted", "Meter only (night surcharge applies)", "When apps fail. Raise your arm and show the Korean card below"],
 ],
 "g_taxi_tips_h": "Tips for riding a taxi",
 "g_taxi_tips": [
  "Only stop a taxi with its 'vacant' light on. Take a regular taxi with the company name and number on the windshield; if an unbooked car approaches first and quotes a flat high price, do not get in.",
  "Watch the driver switch on the meter before you leave. For app bookings, match the plate number and car model shown in the app.",
  "If you booked with automatic payment, do not pay the driver again. Check the payment method shown on the ride screen.",
  "If a card is declined, cash or T-money is the fallback. Ask for a receipt — the card reader prints one.",
  "A night surcharge applies after 22:00. k.ride offers airport pickup reservations at Incheon, Gimpo and Jeju airports (since June 2026).",
 ],
 "g_card_h": "Show-to-driver Korean card",
 "g_card_lede": "Show the big Korean text to the driver, listen to it, or copy it. Every stop in your route also has its own call & interpretation card with a taxi sentence — see the stop cards below.",
 "g_card_cards": [
  {"label": "① Destination — take me to this address (show the address too)", "ko": "기사님, 이 주소로 가 주세요.", "rom": "Gisanim, i juso-ro ga juseyo.", "en": "Driver, please take me to this address."},
  {"label": "② Payment — I'll pay by card", "ko": "카드로 결제할게요.", "rom": "Kadeu-ro gyeolje-halkkeyo.", "en": "I'll pay by card."},
  {"label": "③ Stop — stop here please", "ko": "여기서 세워 주세요.", "rom": "Yeogiseo sewo juseyo.", "en": "Please stop here."},
  {"label": "④ Receipt — receipt please", "ko": "영수증 주세요.", "rom": "Yeongsujeung juseyo.", "en": "Could I have a receipt, please?"},
 ],
 "g_card_stops_h": "Korean taxi cards for stops in this route",
 "g_src_h": "Sources (checked 2026-12-31)",
 "g_src_note": "Prices, fares and coverage come from official pages; where a figure is from reporting it is named. This page can go stale when rules change.",
 "img_credit_h": "Place photo credits and licences",
 "img_credit_note": "Photos are free-licence Wikimedia Commons images that passed a visual check on 2026-12-31 (same place, in Korea). Where no matching real photo exists we do not substitute a foreign photo: we draw a typographic card with the place name and region, labelled 'Representative photo · typographic card (not a photo of this place)'. Every rural village uses such a card.",
})

def now_kst() -> str:
    return datetime.now(KST).isoformat(timespec="seconds")


def load_snapshot():
    weeks = sorted([d.name for d in SNAP_ROOT.iterdir() if d.is_dir() and (d / "meta.json").exists()])
    week = weeks[-1]
    d = SNAP_ROOT / week
    load = lambda n: json.loads((d / n).read_text(encoding="utf-8"))  # noqa: E731
    return week, {n: load(n + ".json") for n in ["meta", "themes", "questions", "places", "villages", "products", "findings"]}


def short_model(mid: str) -> str:
    return MODEL_SHORT.get(mid, mid.split("/")[-1])


class Site:
    def __init__(self):
        self.cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        self.week, self.snap = load_snapshot()
        self.meta = self.snap["meta"]
        self.week_start = self.meta["week_start"]
        self.week_label = self.meta["week_label"]
        self.themes_raw = self.snap["themes"]
        self.places_raw = self.snap["places"]
        self.questions_raw = self.snap["questions"]
        self.villages_raw = self.snap["villages"]
        self.products = self.snap["products"].get("makgeolli", [])
        self.findings = self.snap["findings"]
        self.default_pct = {int(k): v for k, v in self.cfg["default_preset"]["pct"].items()}
        self.geo = json.loads((ROOT / "data" / "geocode.json").read_text(encoding="utf-8"))
        # 2026-12-31 확충: OpenStreetMap 로컬 장소(local_places.json) — AI 추천과 정직하게 구분한다
        snap_dir = SNAP_ROOT / self.week
        lp = snap_dir / "local_places.json"
        self.local_raw = json.loads(lp.read_text(encoding="utf-8")) if lp.exists() else []
        self.places_all_raw = self.places_raw + self.local_raw
        self.local_slugs = {p["slug"] for p in self.local_raw}
        self.place_by_id = {p["id"]: p for p in self.places_all_raw}
        self.place_by_slug = {p["slug"]: p for p in self.places_all_raw}
        self.q_by_slug = {q["slug"]: q for q in self.questions_raw}
        self.village_by_id = {v["id"]: v for v in self.villages_raw}
        # 동선 엔진(2026-12-31 재설계): 권역·구역·영업시간 메타
        self.regions, self.place_meta = planner.load_config(ROOT)
        self.places, self.villages = planner.enrich(self.places_all_raw, self.villages_raw, self.regions, self.place_meta)
        self.place_m = {p["id"]: p for p in self.places}
        self.village_m = {v["id"]: v for v in self.villages}
        self.villages_by_anchor = {}
        for v in self.villages_raw:
            self.villages_by_anchor.setdefault(v["anchor"], []).append(v)
        # 파일명에 쓸 수 없는 문자만 막는다 (아주 드문 경우)
        import os as _os
        from jinja2 import StrictUndefined
        self.env = Environment(loader=FileSystemLoader(str(ROOT / "templates")), autoescape=select_autoescape(["html"]),
                               undefined=StrictUndefined if _os.environ.get("TF_STRICT") == "1" else Undefined)
        self.env.filters["urlencode"] = lambda s: quote(str(s), safe="")
        self.pages = []  # (path, title, desc, og)
        self.map_meta = []  # docs/page-meta.tsv rows
        self.built = 0
        # 카테고리 정보(랭킹 원본에서 이름·개수)
        self.categories = self._load_categories()
        # 장소 썸네일(2026-12-31): Wikimedia Commons 자유 라이선스 실제 사진 + 테마 대표 사진
        img_path = ROOT / "data" / "place_images.json"
        self.images = json.loads(img_path.read_text(encoding="utf-8")) if img_path.exists() else {"places": {}, "villages": {}, "reps": {}}

        # 발견 숫자를 UI 문장에 반영(하드코딩된 예전 숫자를 실제 findings 값으로 치환)
        self._localize_ui_numbers()
        # 지도(Leaflet) 설정
        self.map_tile = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        self.map_attrib = "&copy; OpenStreetMap contributors"

    def _localize_ui_numbers(self):
        f = self.findings
        qt, at = f["questions_this_week"], f["answers_this_week"]
        qT, aT = f["questions_total"], f["answers_total"]
        qo, qz = f["questions_old_week"], f["questions_zero"]
        aOld = aT - at
        fo, fex = f["foreigner_answers"], f["foreigner_answers_ex_foreign_question"]
        resv = f["reservation_answers"]
        reps = {
            "ko": [("질문 58개", f"질문 {qt}개"), ("답변 348건", f"답변 {at}건"), ("답변 348개", f"답변 {at}개"),
                   ("348건", f"{at}건"), ("58개", f"{qt}개"), ("질문 67개", f"질문 {qT}개"), ("67개", f"{qT}개"),
                   ("376건", f"{aT}건"), ("6개는", f"{qo}개는"), ("3개는", f"{qz}개는"), ("답변 23건", f"답변 {aOld}건"),
                   ("103건", f"{resv}건"), ("13건", f"{fo}건"), ("6건이", f"{fex}건이"), ("‘외국인’ 16건", f"‘외국인’ {f['overall']['terms']['foreigner']['answers']}건")],
            "en": [("58 Korean", f"{qt} Korean"), ("348 AI", f"{at} AI"), ("348 answers", f"{at} answers"),
                   ("58 questions", f"{qt} questions"), ("67 questions", f"{qT} questions"), ("67 Korean", f"{qT} Korean"),
                   ("376 AI", f"{aT} AI"), ("376 answers", f"{aT} answers"), ("6 were not run", f"{qo} were not run"),
                   ("3 had no answers", f"{qz} had no answers"), ("23 answers", f"{aOld} answers"),
                   ("‘foreigner’ 16", f"‘foreigner’ {f['overall']['terms']['foreigner']['answers']}"), ("0 of 348", f"0 of {at}")],
        }
        def walk(o, rr):
            if isinstance(o, str):
                for a, b in rr:
                    o = o.replace(a, b)
                return o
            if isinstance(o, list):
                return [walk(x, rr) for x in o]
            if isinstance(o, dict):
                return {k: walk(v, rr) for k, v in o.items()}
            return o
        for lang in ("ko", "en"):
            UI[lang] = walk(UI[lang], reps[lang])
        # 2026-12-31 확충 UI 키
        UI["ko"].update({
            "local_tag": "한국 실제 장소 · Local verified", "local_src": "OpenStreetMap(ODbL) 현지 태그",
            "local_official": "한국 공식 데이터 / Local verified", "local_block_h": "한국 실제 장소 (로컬 검증 · OpenStreetMap)",
            "local_block_sub": "GenRank AI 추천과 섞지 않고 따로 둡니다. OpenStreetMap 에 상호·주소·전화·홈페이지가 적힌 한국의 실제 식당·카페·바·명소·박물관·공원·호텔입니다. 출처: © OpenStreetMap contributors (ODbL)",
            "local_osm_hours": "OSM 영업시간", "local_phone": "전화", "local_website": "홈페이지", "local_osm_link": "OpenStreetMap에서 보기 ↗",
            "local_grade": "Locally verified", "local_place_k": "한국 실제 장소 · Local verified",
            "local_info_h": "장소 정보 · 출처 (OpenStreetMap)",
            "map_h": "동선 지도", "map_sub": "색 핀은 DAY 별 순서입니다. 핀을 누르면 아래 일정 카드로 이동하고, 선은 그날의 이동 순서를 잇습니다. 지도 타일 © OpenStreetMap contributors.",
            "map_all": "전체", "map_zoom_hint": "지도를 크게 보려면 핀치·스크롤",
            "local_note_about": "로컬 장소는 OpenStreetMap(ODbL)의 상호·주소·전화·홈페이지·영업시간 태그가 있는 곳만 골랐고, 테마 점수는 AI 추천이 아니라 업종에 따른 분류 적합도입니다(최대 0.30). 영업시간은 OSM 원문 태그를 그대로 보여 주며 바뀌었을 수 있습니다.",
        })
        UI["en"].update({
            "local_tag": "Local verified · OpenStreetMap", "local_src": "OpenStreetMap (ODbL) local tags",
            "local_official": "Official Korean data / Local verified", "local_block_h": "Real Korean places (local verified · OpenStreetMap)",
            "local_block_sub": "Kept apart from the GenRank AI picks. Real Korean restaurants, cafés, bars, sights, museums, parks and hotels that carry a name, address, phone or website in OpenStreetMap. Source: © OpenStreetMap contributors (ODbL)",
            "local_osm_hours": "OSM opening hours", "local_phone": "Phone", "local_website": "Website", "local_osm_link": "View on OpenStreetMap ↗",
            "local_grade": "Locally verified", "local_place_k": "Real Korean place · Local verified",
            "local_info_h": "Place details & source (OpenStreetMap)",
            "map_h": "Route map", "map_sub": "Colour pins are in DAY order. Tap a pin to jump to its timeline card; the line joins that day's stops. Map tiles © OpenStreetMap contributors.",
            "map_all": "All days", "map_zoom_hint": "Pinch or scroll to zoom",
            "local_note_about": "Local places are OpenStreetMap (ODbL) entries that carry a name, address, phone, website or opening-hours tag. Their theme score is a category fit, not an AI recommendation (max 0.30). Opening hours are shown as the raw OSM tag and may have changed.",
        })

    # ── helpers ──────────────────────────────────────────────────
    def _load_categories(self):
        raw = ROOT / "data" / "raw"
        cats = {}
        for mf in sorted(raw.glob("*.meta.json")):
            m = json.loads(mf.read_text(encoding="utf-8"))
            if m["path"].endswith("/rankings"):
                key = m["path"].split("/")[2]
                data = json.loads(mf.with_name(mf.name.replace(".meta.json", ".json")).read_text(encoding="utf-8"))
                c = data.get("category", {})
                cats[key] = {
                    "key": key, "name_ko": c.get("name_ko", key), "name_en": c.get("name_en", ""),
                    "total": data.get("total", 0), "week_start": data.get("week_start", self.week_start),
                    "rankings": data.get("rankings", []),
                }
        return cats

    def theme(self, tid: int, lang: str = "ko") -> dict:
        t = next(x for x in self.themes_raw if x["id"] == tid)
        return {
            "id": t["id"], "key": t["key"], "status": t["status"], "placeable": t["placeable"],
            "name": t["name_ko"] if lang == "ko" else t["name_en"],
            "desc": t["desc_ko"] if lang == "ko" else t["desc_en"],
            "note": t["note_ko"] if lang == "ko" else t["note_en"],
            "questions": t["questions"], "answers": t["answers"], "categories": t["categories"],
            "places": t["places"],
        }

    def all_themes(self, lang: str) -> list:
        return [self.theme(t["id"], lang) for t in self.themes_raw]

    def theme_for_place(self, p: dict) -> int:
        # 첫 번째(가장 강한) 테마
        tids = p.get("theme_ids") or [1]
        return max(tids, key=lambda tid: p["w"].get(str(tid), 0))

    def img_info(self, rec: dict | None, lang: str, alt: str) -> dict | None:
        """place_images.json 기록 → 화면용 썸네일 정보(루트 기준 상대경로·표기·출처)."""
        if not rec:
            return None
        lic = rec.get("license") or ""
        if rec.get("kind") == "photo":
            who = (rec.get("author") or "Wikimedia Commons").strip()
            who = who if len(who) <= 30 else who[:29] + "…"
            short = f"{who} · {lic}"
        else:
            short = f"{UI[lang]['hp']['rep_photo']} · typographic card"
        return {"src": rec["src"], "kind": rec.get("kind", "card"), "alt": alt,
                "short": short, "source_url": rec.get("source_url", ""), "license": lic, "author": rec.get("author", "")}

    def transfer_text(self, d: dict, lang: str) -> str:
        reg = self.regions["regions"][d["region"]]
        tr = d.get("transfer") or {}
        src = tr.get("from")
        if src and src != "seoul" and src in self.regions["regions"]:
            a = self.regions["regions"][src]["name_" + lang]
            b = reg["name_" + lang]
            mins = int(tr.get("minutes") or 0)
            mode = UI[lang]["mode"].get(tr.get("mode") or "", "")
            return (f"{a} → {b}: 약 {mins}분 ({mode})" if lang == "ko" else f"{a} → {b}: about {mins} min ({mode})")
        return reg["transfer"][lang]

    def course_view(self, course: dict, lang: str):
        """동선 코스 → 템플릿용 일차별 타임라인 뷰 (장소 카드 + 사진 + 노트 + 이동 줄)."""
        ui = UI[lang]
        tmap = {t["id"]: self.theme(t["id"], lang) for t in self.themes_raw}
        notes = ui["notes"]
        out = []
        for d in course["itinerary"]:
            reg = self.regions["regions"][d["region"]]
            zn = self.regions["zones"].get(d["zone"], {})
            items = []
            for it in d["items"]:
                base = {"key": it["key"], "start": it["start"], "end": it["end"], "full": it.get("full"),
                        "km": it["km"], "mode": it["mode"], "minutes": it["minutes"], "text": None, "place": None, "village": None,
                        "img": None}
                if it.get("place_id"):
                    if it["place_id"] in self.place_m:
                        p = self.place_m[it["place_id"]]
                        tid = self.theme_for_place(p)
                        base["place"] = p
                        base["theme"] = tmap[tid]
                        base["source"] = p.get("source") or ("osm" if p["slug"] in self.local_slugs else "genrank")
                        base["cat_label"] = self.local_cat_label(p.get("category", ""), lang) if base["source"] == "osm" else ""
                        base["hit"] = (p.get("theme_hits") or {}).get(str(tid))
                        base["quote_model_short"] = short_model(p.get("quote_model", ""))
                        alt = p["name_en"] if (lang == "en" and p.get("name_en")) else p["name"]
                        base["img"] = self.img_info(self.images["places"].get(p["slug"]), lang, alt)
                    else:
                        v = self.village_m[it["place_id"]]
                        base["village"] = v
                        alt = v.get("name_en") if (lang == "en" and v.get("name_en")) else v["name"]
                        base["img"] = self.img_info(self.images["villages"].get(v["id"]), lang, alt)
                    base["kind"] = "village" if base["village"] else "place"
                else:
                    base["kind"] = "note"
                    if it["key"] == "transfer":
                        base["text"] = self.transfer_text(d, lang)
                    else:
                        base["text"] = notes.get(it.get("text_key") or "", "")
                base["mode_text"] = ui["mode"].get(it["mode"] or "", "")
                items.append(base)
            out.append({
                "day": d["day"], "region": d["region"], "zone": d["zone"], "role": d["role"],
                "region_name": reg["name_" + lang], "zone_name": zn.get("name_" + lang, ""),
                "transit": reg.get("transit_" + lang, ""),
                "transfer": ({"mode": d["transfer"]["mode"], "minutes": d["transfer"]["minutes"],
                              "from": d["transfer"].get("from"),
                              "text": self.transfer_text(d, lang)} if d.get("transfer") else None),
                "items": items,
                "role_label": ui["role"].get(d["role"], ""),
            })
        return out

    def course_counts(self, course_view):
        n = sum(1 for d in course_view for i in d["items"] if i["kind"] != "note")
        return n

    def planner_payload(self, lang: str = "en") -> dict:
        ui = UI[lang]
        return {
            "ui": {k: ui[k] for k in ("notes", "mode", "role", "hp", "village_tag", "village_public", "call_card_link", "call_now", "open_call_card", "unanimous_badge", "evidence_k", "evidence_k2", "day_n", "week_short", "default_course_note", "hero_cap", "local_official", "local_src", "local_osm_hours", "local_phone", "local_website", "map_all")},
            "map_tile": self.map_tile, "map_attrib": self.map_attrib,
            "week_start": self.week_start,
            "default_pct": {str(k): v for k, v in self.default_pct.items()},
            "themes": [
                {"id": t["id"], "key": t["key"], "name_ko": t["name_ko"], "name_en": t["name_en"],
                 "status": t["status"], "placeable": t["placeable"]}
                for t in self.themes_raw
            ],
            "places": [
                dict({k: p.get(k) for k in ("id", "slug", "name", "name_en", "theme_ids", "w", "unanimous", "mention_answers",
                                            "rank", "rank_category", "theme_hits", "genrank_url", "quote", "quote_model",
                                            "lat", "lon", "sido_ko", "sido_en", "zone", "kind", "duration", "hours",
                                            "hours_note_ko", "hours_note_en", "source", "category", "address", "district",
                                            "phone", "website", "opening_hours", "osm_url")},
                     source=(p.get("source") or ("osm" if p["slug"] in self.local_slugs else "genrank")),
                     mention_answers=p.get("mention_answers", 0),
                     img=self.img_info(self.images["places"].get(p["slug"]), lang,
                                       p["name_en"] if (lang == "en" and p.get("name_en")) else p["name"]))
                for p in self.places
            ],
            "villages": [
                dict({k: v.get(k) for k in ("id", "name", "name_en", "phone", "phone_tel", "distance_km",
                                            "sido", "sigungu", "anchor", "anchor_name", "zone", "lat", "lon")},
                     program=(v.get("program") or "")[:120],
                     img=self.img_info(self.images["villages"].get(v["id"]), lang,
                                       v["name_en"] if (lang == "en" and v.get("name_en")) else v["name"]))
                for v in self.villages
            ],
            "regions": self.regions,
        }

    def base_ctx(self, lang: str, root: str, alt_href: str, title: str, desc: str, canonical: str, og_image: str, **kw) -> dict:
        ctx = {
            "lang": lang, "root": root, "alt_lang_href": alt_href, "title": title, "desc": desc,
            "canonical": canonical, "og_image": og_image, "ui": UI[lang], "week_start": self.week_start,
            "lang_prefix": "" if lang == "en" else "ko/", "jsonld": None, "is_home": False,
            "noindex": False, "og_type": "website", "og_title": title, "body_class": "",
        }
        ctx.update(kw)
        return ctx

    def write(self, rel: str, html: str):
        out = DIST / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        self.built += 1

    def abs(self, path: str) -> str:
        if path in ("", "/"):
            return SITE + "/"
        return SITE + "/" + path.lstrip("/")

    def log_meta(self, path, title, desc, og):
        self.map_meta.append((path, title, desc, og))

    # ── OG 이미지 ────────────────────────────────────────────────
    def font(self, size: int, bold: bool = False):
        return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REG), size)

    def wrap(self, draw, text, font, width):
        words = list(text) if any("\uac00" <= ch <= "\ud7a3" for ch in text) else text.split(" ")
        lines, cur = [], ""
        joiner = "" if words and len(words[0]) == 1 else " "
        for w in words:
            trial = (cur + joiner + w).strip() if cur else w
            if draw.textlength(trial, font=font) <= width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    def make_og(self, out_rel: str, kicker: str, title: str, sub: str = "", bg: str = "#F4F1EA", fg: str = "#16181B", accent: str = "#B23A1F"):
        W, H = 1200, 630
        im = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 24, H], fill=accent)
        d.text((72, 56), kicker[:60], font=self.font(30, True), fill=accent)
        lines = self.wrap(d, title, self.font(66, True), W - 144)
        y = 130
        for ln in lines[:3]:
            d.text((72, y), ln, font=self.font(66, True), fill=fg)
            y += 84
        if sub:
            for ln in self.wrap(d, sub, self.font(30), W - 144)[:2]:
                d.text((72, y + 16), ln, font=self.font(30), fill="#4A463E")
                y += 40
        d.text((72, H - 62), "k198km-hue.github.io/genrank-korea-route", font=self.font(26), fill="#5E5A50")
        d.text((W - 360, H - 62), "GenRank.com", font=self.font(26, True), fill=accent)
        p = DIST / out_rel
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, "JPEG", quality=82, optimize=True)
        return "/" + out_rel

    def make_og_hero(self):
        """홈 공유 그림: 히어로 영상 첫 프레임 + 제목."""
        W, H = 1200, 630
        # 포스터(assets/hero-poster.webp)는 커밋된 파일 — CI 에서도 같은 그림을 쓴다
        src = ROOT / "assets" / "hero-poster.webp"
        im = Image.open(src).convert("RGB")
        # 1200x630 크롭 (가운데)
        sw, sh = im.size
        scale = max(W / sw, H / sh)
        im = im.resize((int(sw * scale), int(sh * scale)), Image.LANCZOS)
        left = (im.width - W) // 2
        top = (im.height - H) // 2
        im = im.crop((left, top, left + W, top + H))
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        for x in range(W):
            a = int(30 + 200 * max(0.0, (x - W * 0.35) / (W * 0.65)))
            d.line([(x, 0), (x, H)], fill=(12, 14, 16, a))
        im = Image.alpha_composite(im.convert("RGBA"), ov).convert("RGB")
        d = ImageDraw.Draw(im)
        d.text((64, 60), "열 가지 한국 · TEN FLAVORS", font=self.font(30, True), fill="#F7F4EC")
        d.text((64, 150), "AI가 추천한 한국,", font=self.font(70, True), fill="#F7F4EC")
        d.text((64, 236), "외국인은 정말 갈 수 있나", font=self.font(70, True), fill="#F7F4EC")
        d.text((64, 340), "10테마 % 코스 · 농어촌 실제 전화번호 · 1330 통역 카드", font=self.font(30), fill="#E8E4D8")
        d.text((64, 548), "k198km-hue.github.io/genrank-korea-route", font=self.font(26), fill="#E8E4D8")
        d.text((W - 300, 548), "GenRank.com", font=self.font(28, True), fill="#F08A6A")
        p = DIST / "assets" / "og-hero.jpg"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, "JPEG", quality=82, optimize=True)
        return "/assets/og-hero.jpg"

    # ── 페이지 ───────────────────────────────────────────────────
    def build(self):
        if DIST.exists():
            shutil.rmtree(DIST)
        DIST.mkdir(parents=True)
        self.copy_assets()
        self.make_og_hero()
        self.build_home()
        self.build_themes()
        self.build_places()
        self.build_questions()
        self.build_categories()
        self.build_courses()
        self.build_calls()
        self.build_finding()
        self.build_guide()
        self.build_about()
        self.build_404()
        self.build_sitemap()
        self.build_meta_tsv()
        print("built", self.built, "pages;", len(self.map_meta), "meta rows")

    def copy_assets(self):
        out = DIST / "assets"
        out.mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "static").iterdir():
            if f.is_file():
                shutil.copy2(f, out / f.name)
        lf = ROOT / "static" / "leaflet"
        if lf.exists():
            shutil.copytree(lf, out / "leaflet", dirs_exist_ok=True)
        for name in ("hero.webm", "hero.mp4", "hero-480.webm", "hero-480.mp4", "hero-poster.webp", "hero-poster-480.webp"):
            shutil.copy2(ROOT / "assets" / name, out / name)
        for n in (2, 3, 4):   # 히어로 회전 클립(서울 야경 · 설악산 · 야시장)
            for suf in (".webm", ".mp4", "-480.webm", "-480.mp4", "-poster.webp", "-poster-480.webp"):
                shutil.copy2(ROOT / "assets" / f"hero{n}{suf}", out / f"hero{n}{suf}")
        src_places = ROOT / "assets" / "places"   # 장소 썸네일(WebP 480×360)
        if src_places.exists():
            dst = out / "places"
            dst.mkdir(parents=True, exist_ok=True)
            for f in src_places.glob("*.webp"):
                shutil.copy2(f, dst / f.name)

    # 홈 ─────────────────────────────────────────────
    def build_home(self):
        for lang in ("ko", "en"):
            root = "" if lang == "en" else "../"
            prefix = "" if lang == "en" else "ko/"
            alt = "./ko/" if lang == "en" else "../"
            course = planner.build_course(3, self.default_pct, False, self.themes_raw, self.places, self.villages, self.default_pct, self.regions)
            days = self.course_view(course, lang)
            ui = UI[lang]
            title = ("열 가지 한국 — AI가 추천한 한국, 외국인은 정말 갈 수 있나 · 10테마 % 코스" if lang == "ko"
                     else "Ten Flavors — Korea as six AIs recommend it, built into a % route with real phone numbers")
            desc = ("AI 6곳(GenRank.com)이 꼽은 한국 여행지를 기간과 10가지 취향 %로 날짜별 코스로. 농어촌체험휴양마을 실제 전화번호·1330 통역 카드·한국어 통화 카드. "
                    "AI 답변 348건 중 '통역' 0건." if lang == "ko" else
                    "Turn six AI models' Korea picks into a day-by-day route by days and ten taste sliders — real rural village phone numbers, 1330 interpretation, Korean call cards.")
            og = "/assets/og-hero.jpg"
            f = self.findings
            featured = self.villages_raw[0] if self.villages_raw else None
            if featured:
                featured = dict(featured)
                featured["speak_ko"], featured["speak_rom"], featured["speak_en"] = self.village_phrases(featured)
            why_rows = []
            for day in days[:2]:
                for st in day["items"]:
                    if st["kind"] == "note" or not st.get("place"):
                        continue
                    p = st["place"]
                    h = st.get("hit")
                    is_loc = (p.get("source") == "osm")
                    why_rows.append({
                        "slug": p["slug"], "name": p["name"], "theme": st["theme"]["name"],
                        "evidence": ((f"{h['answers']}/{h['of']} 답변 · {h['pct']}%" if lang == "ko" else f"{h['answers']}/{h['of']} answers · {h['pct']}%") if h else
                                     (ui.get("local_tag", "Local verified") if is_loc else "")),
                        "genrank_url": p.get("genrank_url") or p.get("osm_url") or "",
                        "src_label": ("OpenStreetMap ↗" if is_loc else "GenRank.com ↗"),
                    })
            ctx = self.base_ctx(
                lang, root, alt, title, desc, self.abs(prefix), SITE + og,
                is_home=True, themes=self.all_themes(lang), default_pct=self.default_pct,
                default_course=course, course_days=days, f=f, featured_village=featured,
                hero_clips=[{"webm": f"{root}assets/hero{s}.webm", "mp4": f"{root}assets/hero{s}.mp4",
                             "webm480": f"{root}assets/hero{s}-480.webm", "mp4480": f"{root}assets/hero{s}-480.mp4",
                             "poster": f"{root}assets/hero{s}-poster.webp", "poster480": f"{root}assets/hero{s}-poster-480.webp"}
                            for s in ("", 2, 3, 4)],
                course_share=course["share"],
                why_rows=why_rows, planner_json=json.dumps(self.planner_payload(lang), ensure_ascii=False),
                body_class="page-home",
            )
            jsonld = {"@context": "https://schema.org", "@type": "WebSite", "name": ui["site_name"], "url": self.abs(prefix),
                      "inLanguage": "ko" if lang == "ko" else "en", "description": desc}
            ctx["jsonld"] = json.dumps(jsonld, ensure_ascii=False)
            html = self.env.get_template("home.html").render(**ctx)
            rel = f"{prefix}index.html"
            self.write(rel, html)
            self.log_meta("/" + prefix, title, desc, og)

    # 테마 ───────────────────────────────────────────
    def build_themes(self):
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            for t in self.themes_raw:
                tid = t["id"]
                root = "../../" if lang == "en" else "../../../"
                alt = f"../../ko/theme/{tid}/" if lang == "en" else f"../../../theme/{tid}/"
                th = self.theme(tid, lang)
                ui = UI[lang]
                places = []
                for pid in t["places"]:
                    p = self.place_by_id[pid]
                    hit = p["theme_hits"][str(tid)]
                    places.append({"slug": p["slug"], "name": p["name"], "name_en": p["name_en"], "hit": hit, "place": p})
                qs = [self.q_by_slug[s] for s in t["questions"]]
                cats = []
                for ck in t.get("categories", []):
                    if ck in self.categories:
                        c = self.categories[ck]
                        cats.append({"key": ck, "name": c["name_ko"], "total": c["total"]})
                title = f"{th['name']} — {ui['theme_stat_k']} {len(qs)} · {ui['status_label'][th['status']]} | {ui['site_name']}" if lang == "ko" else f"{th['name']} — {len(qs)} GenRank questions, {ui['status_label'][th['status']]} | {ui['site_name']}"
                desc = (f"GenRank.com 2026-12-27 주 측정. {th['desc']} 질문 {len(qs)}개·답변 {th['answers']}건 근거. 출처: GenRank.com" if lang == "ko"
                        else f"GenRank.com measurement week 2026-12-27. {th['desc']} {len(qs)} questions · {th['answers']} answers. Source: GenRank.com")
                og = self.make_og(f"og/theme-{tid}-{lang}.jpg", f"{ui['theme_n']} {tid} · {ui['status_label'][th['status']]}", th["name"], th["desc"])
                local_list = []
                for p in self.places:
                    if p.get("source") != "osm" or str(tid) not in (p.get("w") or {}):
                        continue
                    local_list.append({"slug": p["slug"], "name": p["name"], "name_en": p.get("name_en", ""), "place": p,
                                       "w": p["w"][str(tid)], "cat": self.local_cat_label(p.get("category", ""), lang)})
                local_list.sort(key=lambda x: (-x["w"], x["place"].get("local_score", 0), x["name"]))
                ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}theme/{tid}/"), SITE + og,
                                    theme=th, places=places, questions=qs, categories=cats, local_places=local_list[:80],
                                    local_total=len(local_list),
                                    products=self.products if tid == 7 else None, body_class="page-theme")
                ctx["jsonld"] = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": th["name"],
                                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["name"], "url": self.abs(f"place/{p['slug']}/")} for i, p in enumerate(places[:10])]}, ensure_ascii=False)
                self.write(f"{prefix}theme/{tid}/index.html", self.env.get_template("theme.html").render(**ctx))
                self.log_meta(f"/{prefix}theme/{tid}/", title, desc, og)

    # 장소 ───────────────────────────────────────────
    def build_places(self):
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            for p in self.places_all_raw:
                is_local = p["slug"] in self.local_slugs
                tid = self.theme_for_place(p)
                th = self.theme(tid, lang)
                ui = UI[lang]
                root = "../../" if lang == "en" else "../../../"
                alt = f"../../ko/place/{p['slug']}/" if lang == "en" else f"../../../place/{p['slug']}/"
                nm = p["name"] + (f" ({p['name_en']})" if lang == "en" and p.get("name_en") else "")
                catname = self.local_cat_label(p.get("category", ""), lang) if is_local else ""
                if not is_local:
                    hit = p["theme_hits"][str(tid)]
                    hits = []
                    for h in p["hits"]:
                        q = self.q_by_slug[h["q"]]
                        hits.append({"q": h["q"], "text": q["text"], "answers": h["answers"], "of": h["of"], "week": q["week_start"], "this_week": q["this_week"]})
                    p2 = dict(p)
                    p2["hits"] = hits
                    p2["quote_model_short"] = short_model(p.get("quote_model", ""))
                    p2["source"] = "genrank"
                    title = (f"{p['name']}{' — ' + p['name_en'] if p['name_en'] else ''} — {th['name']} · AI 답변 {hit['answers']}/{hit['of']} | {ui['site_name']}" if lang == "ko"
                             else f"{p['name_en'] or p['name']} — {th['name']} · {hit['answers']}/{hit['of']} AI answers | {ui['site_name']}")
                    desc = (f"GenRank.com 2026-12-27 주 측정. {th['name']} 테마에서 AI 답변 {hit['answers']}/{hit['of']}건({hit['pct']}%)이 꼽은 {p['name']}. 근거 질문·원문·지도·전화·1330 카드. 출처: GenRank.com" if lang == "ko"
                            else f"GenRank.com week 2026-12-27: {p['name_en'] or p['name']} named in {hit['answers']}/{hit['of']} AI answers ({hit['pct']}%) for {th['name']}. Evidence, maps, call card.")
                    og = self.make_og(f"og/place-{p['slug']}-{lang}.jpg", f"{th['name']} · {ui['evidence_k']} {hit['answers']}/{hit['of']}", nm, f"{hit['pct']}% · GenRank.com 2026-12-27")
                    villages = self.villages_by_anchor.get(p["id"], []) if tid == 6 else []
                    cat_name = ""
                    if p.get("rank_category") and p["rank_category"] in self.categories:
                        c = self.categories[p["rank_category"]]
                        cat_name = c["name_ko"] if lang == "ko" else (c["name_en"] or c["name_ko"])
                else:
                    hit = None
                    p2 = dict(p)
                    p2["source"] = "osm"
                    p2["img"] = self.img_info(self.images["places"].get(p["slug"]), lang, nm)
                    villages = []
                    cat_name = ""
                    title = (f"{p['name']} — {th['name']} · 한국 실제 장소 (OpenStreetMap) | {ui['site_name']}" if lang == "ko"
                             else f"{p['name_en'] or p['name']} — {th['name']} · Local verified (OpenStreetMap) | {ui['site_name']}")
                    desc = (f"{p['name']} ({catname}) — {p.get('address') or ''} OpenStreetMap에 기록된 {catname}의 실제 장소. 전화·홈페이지·영업시간 태그와 지도·택시 카드. 한국 공식 데이터 / Local verified." if lang == "ko"
                            else f"{p['name_en'] or p['name']} ({catname}) — a real Korean place in OpenStreetMap. Local verified: phone, website, opening-hours tags, maps and taxi card.")[:300]
                    og = self.make_og(f"og/place-{p['slug']}-{lang}.jpg", f"{ui['local_grade']} · {th['name']}", nm, f"{catname} · OpenStreetMap")
                ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}place/{p['slug']}/"), SITE + og,
                                    place=p2, theme=th, hit=hit, villages=villages, category_name=cat_name, local_cat=catname,
                                    qurl=lambda slug: f"https://www.genrank.com/ko-kr/q/{slug}",
                                    is_local=is_local, body_class="page-place")
                ctx["jsonld"] = json.dumps({"@context": "https://schema.org", "@type": "TouristAttraction", "name": p["name"],
                                            "address": p.get("display_name", "") or p.get("address", ""), "url": self.abs(f"{prefix}place/{p['slug']}/"),
                                            "geo": ({"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lon"]} if p.get("lat") is not None else None)}, ensure_ascii=False)
                self.write(f"{prefix}place/{p['slug']}/index.html", self.env.get_template("place.html").render(**ctx))
                self.log_meta(f"/{prefix}place/{p['slug']}/", title, desc, og)

    def local_cat_label(self, cat: str, lang: str) -> str:
        ko = {"restaurant": "음식점", "bakery": "빵집", "cafe": "카페", "bar": "바·펍", "museum": "박물관", "gallery": "미술관",
              "heritage": "유적·궁궐", "attraction": "명소", "park": "공원", "mall": "쇼핑몰", "themepark": "테마파크",
              "zoo": "동물원", "aquarium": "아쿠아리움", "stay": "숙소"}
        en = {"restaurant": "Restaurant", "bakery": "Bakery", "cafe": "Café", "bar": "Bar · pub", "museum": "Museum",
              "gallery": "Gallery", "heritage": "Heritage site", "attraction": "Attraction", "park": "Park", "mall": "Mall",
              "themepark": "Theme park", "zoo": "Zoo", "aquarium": "Aquarium", "stay": "Hotel"}
        return (ko if lang == "ko" else en).get(cat, cat)

    # 질문 ───────────────────────────────────────────
    def build_questions(self):
        lang = "ko"
        ui = UI[lang]
        prefix = "ko/"
        for q in self.questions_raw:
            q2 = dict(q)
            ents = []
            for e in q["top_entities"]:
                pp = self.place_by_id.get(e["id"])
                ents.append({"name": e["name"], "answers": e["answers"], "slug": pp["slug"] if pp else None})
            q2["top_entities"] = ents
            q2["theme_objs"] = [self.theme(t, "ko") for t in q["themes"]]
            title = f"{q['text']} — AI 6곳의 답변과 장소 | {ui['site_name']}"
            desc = f"GenRank.com 질문 '{q['text']}' — 2026-12-27 주 측정, AI 답변 {q['answers']}개. AI 6곳이 꼽은 장소와 원문 링크. 출처: GenRank.com"
            og = self.make_og(f"og/question-{q['slug']}.jpg", f"GenRank.com 질문 · {q['week_start']}", q["text"], f"AI {q['answers']}곳의 답변 · 관련 테마 {len(q['themes'])}개")
            ctx = self.base_ctx(lang, "../../../", "../../../", title, desc, self.abs(f"ko/question/{q['slug']}/"), SITE + og,
                                q=q2, body_class="page-question")
            self.write(f"ko/question/{q['slug']}/index.html", self.env.get_template("question.html").render(**ctx))
            self.log_meta(f"/ko/question/{q['slug']}/", title, desc, og)

    # 카테고리 ───────────────────────────────────────
    def build_categories(self):
        ui = UI["ko"]
        for key, c in self.categories.items():
            rows = []
            for r in c["rankings"]:
                pp = self.place_by_id.get(r["id"])
                if not pp:
                    continue
                rows.append({"rank": r["rank"], "name": r["name"], "name_en": pp.get("name_en", ""), "slug": pp["slug"],
                             "theme_names": ", ".join(self.theme(t, "ko")["name"] for t in pp["theme_ids"]), "genrank_url": pp["genrank_url"]})
            rows.sort(key=lambda x: x["rank"])
            cat = {"key": key, "name": c["name_ko"], "name_en": c["name_en"], "total": c["total"]}
            title = f"{c['name_ko']} — GenRank.com 2026-12-27 주 순위와 국내 장소 | {ui['site_name']}"
            desc = f"GenRank.com {c['name_ko']} 카테고리(전체 {c['total']}곳) 2026-12-27 주 순위 중 국내 장소 {len(rows)}곳. 장소별 근거·출처 링크. 출처: GenRank.com"
            og = self.make_og(f"og/category-{key}.jpg", "GenRank.com 카테고리", c["name_ko"], f"{c['total']}곳 · 2026-12-27 주")
            ctx = self.base_ctx("ko", "../../../", "../../../", title, desc, self.abs(f"ko/category/{key}/"), SITE + og,
                                cat=cat, rows=rows, week_label=c["week_start"], body_class="page-category")
            self.write(f"ko/category/{key}/index.html", self.env.get_template("category.html").render(**ctx))
            self.log_meta(f"/ko/category/{key}/", title, desc, og)

    # 코스(프리셋) ────────────────────────────────────
    def presets(self):
        P = [
            ("3d-first", "3일 · 첫 방문 기본", "3 days · first visit", 3, {1: 25, 3: 15, 4: 25, 5: 15, 6: 10, 10: 10}, False,
             "처음 한국에 오는 외국인을 위한 기본 배분 — 한국적인 곳·맛집을 중심으로 등산·체험·농어촌·함께를 섞었습니다.",
             "The default mix for a first visit: Korean heritage and food lead, with a hike, an experience, a rural village and a family stop."),
            ("1d-seoul", "1일 · 서울 하루", "1 day · one day in Seoul", 1, {1: 50, 4: 50}, False,
             "하루만 있다면 — 한국적인 곳 하나, 맛집 하나, 그리고 마지막 한 곳.", "Only one day: one Korean heritage stop, one food stop, one more."),
            ("2d-food", "2일 · 맛집 위주", "2 days · food first", 2, {4: 60, 1: 40}, False,
             "맛집 60% · 한국적인 곳 40%로 짠 이틀.", "Two days with 60% food and 40% heritage."),
            ("3d-family", "3일 · 가족과 함께", "3 days · with family", 3, {10: 50, 4: 25, 1: 25}, False,
             "함께 다니기 좋은 곳 50% · 맛집 25% · 한국적인 곳 25%.", "50% places that work for a group, 25% food, 25% heritage."),
            ("3d-date", "3일 · 데이트", "3 days · date", 3, {8: 45, 4: 30, 1: 25}, False,
             "야경·데이트 레스토랑·풀빌라 테마 45%로 짠 사흘.", "45% date-night theme (night views, date restaurants, pool villas) for three days."),
            ("3d-nature", "3일 · 산과 시골", "3 days · mountains & countryside", 3, {3: 40, 6: 40, 5: 20}, False,
             "등산 40% · 시골 농어촌 40% · 한국체험 20%.", "40% hiking, 40% rural Korea, 20% Korean experience."),
            ("5d-classic", "5일 · 고전 코스", "5 days · classic route", 5, {1: 30, 4: 25, 3: 15, 5: 20, 10: 10}, False,
             "한국적인 곳 30% · 맛집 25% · 등산 15% · 한국체험 20% · 함께 10%로 닷새.", "Five days: 30% heritage, 25% food, 15% hiking, 20% experience, 10% together."),
            ("7d-around", "7일 · 일주", "7 days · around Korea", 7, {1: 20, 3: 15, 4: 20, 5: 15, 6: 15, 8: 5, 9: 5, 10: 5}, False,
             "8가지 테마를 모두 조금씩 — 7일 동안 한국을 한 바퀴.", "A bit of all eight evidence-backed themes over seven days."),
        ]
        return P

    def build_courses(self):
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            ui = UI[lang]
            for (slug, name_ko, name_en, days, pct, avoid, desc_ko, desc_en) in self.presets():
                root = "../../" if lang == "en" else "../../../"
                alt = f"../../ko/course/{slug}/" if lang == "en" else f"../../../course/{slug}/"
                pct_full = {i: int(pct.get(i, 0)) for i in range(1, 11)}
                course = planner.build_course(days, pct_full, avoid, self.themes_raw, self.places, self.villages, self.default_pct, self.regions)
                cdays = self.course_view(course, lang)
                name = name_ko if lang == "ko" else name_en
                desc_p = desc_ko if lang == "ko" else desc_en
                preset_pcts = [{"key": t["key"], "name": t["name_ko"] if lang == "ko" else t["name_en"], "pct": pct.get(t["id"], 0)} for t in self.themes_raw if pct.get(t["id"], 0) > 0]
                title = f"{name} — {ui['site_name']} 코스" if lang == "ko" else f"{name} — {ui['site_name']} route"
                desc = f"{desc_p} " + (f"장소 {self.course_counts(cdays)}곳 · " if lang == "ko" else f"{self.course_counts(cdays)} stops · ") + "GenRank.com 2026-12-27 주 측정."
                og = self.make_og(f"og/course-{slug}-{lang}.jpg", ui["course_k"], name, desc_p[:80])
                ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}course/{slug}/"), SITE + og,
                                    preset={"name": name, "desc": desc_p, "days": days, "avoid": avoid},
                                    preset_pcts=preset_pcts, course=course, course_days=cdays, share=course["share"],
                                    planner_json=json.dumps(self.planner_payload(lang), ensure_ascii=False), body_class="page-course")
                self.write(f"{prefix}course/{slug}/index.html", self.env.get_template("course.html").render(**ctx))
                self.log_meta(f"/{prefix}course/{slug}/", title, desc, og)

    # 전화·통역 카드 ─────────────────────────────────
    def village_phrases(self, v):
        ko = f"안녕하세요, 외국인 관광객입니다. {v['name']} 체험을 예약하고 싶습니다. 영어로 이야기할 수 있으신가요?"
        rom = f"Annyeonghaseyo, oegugin gwanggaeg-imnida. {v['name']} cheheom-eul yeyak-hago sipeumnida. Yeongeoro iyagihal su isseusinkayo?"
        en = f"Hello, I'm a foreign visitor. I'd like to book an experience at {v['name']}. Do you speak English?"
        return ko, rom, en

    def build_calls(self):
        ui = UI["ko"]
        # 마을 카드
        for v in self.villages_raw:
            ko, rom, en = self.village_phrases(v)
            cards = [
                {"label": "① 전화 예약 — 체험을 예약할 때", "ko": ko, "rom": rom, "en": en},
                {"label": "② 택시 · 길 묻기 — 마을로 갈 때",
                 "ko": f"기사님, {v['name']}으로 가 주세요. 주소는 {v['address'] or (v['sido'] + ' ' + v['sigungu'])}입니다.",
                 "rom": f"Gisanim, {v['name']}-euro ga juseyo. Juso-neun {v['address'] or v['sigungu']}imnida.",
                 "en": f"Driver, please take me to {v['name']}. The address is {v['address'] or v['sigungu']}."},
            ]
            card = dict(v)
            title = f"{v['name']} 전화·통역 카드 — {v['phone']} | {ui['site_name']}"
            desc = f"공공데이터 전국농어촌체험휴양마을표준데이터의 실제 번호 {v['phone']}. 한국어 통화 문장·발음·듣기·1330 통역 연결. {v['anchor_name']}에서 {v['distance_km']}km."
            og = self.make_og(f"og/call-{v['id']}.jpg", "전화·통역 카드 · 농어촌체험휴양마을", v["name"], f"{v['phone']}")
            ctx = self.base_ctx("ko", "../../../", "../../../ko/", title, desc, self.abs(f"ko/call/{v['id']}/"), SITE + og,
                                mode="village", card=card, cards=cards,
                                back_href=(f"../../../place/{self.place_by_id[v['anchor']]['slug']}/" if v["anchor"] in self.place_by_id else "../../../theme/6/"),
                                body_class="page-call")
            self.write(f"ko/call/{v['id']}/index.html", self.env.get_template("call.html").render(**ctx))
            self.log_meta(f"/ko/call/{v['id']}/", title, desc, og)
        # 장소 카드 (GenRank AI 추천 + OpenStreetMap 로컬 장소 모두)
        for p in self.places_all_raw:
            tid = self.theme_for_place(p)
            th = self.theme(tid, "ko")
            ko_taxi = f"기사님, {p['name']}으로 가 주세요."
            cards = [
                {"label": "① 택시 — 장소를 말할 때", "ko": ko_taxi, "rom": f"Gisanim, {p['name']}-euro ga juseyo.", "en": f"Driver, please take me to {p['name']}."},
                {"label": "② 식당 — 주문할 때", "ko": "추천해 주시는 메뉴 하나 주세요.", "rom": "Chucheonhae jusineun menyu hana juseyo.", "en": "One of your recommended dishes, please."},
                {"label": "③ 예약 확인 — 예약했을 때", "ko": "예약했어요. 확인해 주세요.", "rom": "Yeyakhaesseoyo. Hwagin-hae juseyo.", "en": "I have a reservation. Could you check it, please?"},
            ]
            card = dict(p)
            card["theme"] = th
            card["sido"] = p.get("sido_ko", "") or p.get("address", "")
            card["sigungu"] = ""
            title = f"{p['name']} 전화·통역 카드 — 택시·식당 제시 문장과 1330 | {ui['site_name']}"
            desc = f"{p['name']}에서 쓸 한국어 제시 카드(택시·주문·예약 확인)와 큰 글씨 문장, 듣기, 1330 관광통역안내 연결."
            og = self.make_og(f"og/call-{p['slug']}.jpg", "전화·통역 카드 · " + th["name"], p["name"], "택시 · 주문 · 1330")
            ctx = self.base_ctx("ko", "../../../", f"../../../ko/", title, desc, self.abs(f"ko/call/{p['slug']}/"), SITE + og,
                                mode="place", card=card, cards=cards, back_href=f"../../../place/{p['slug']}/", body_class="page-call")
            self.write(f"ko/call/{p['slug']}/index.html", self.env.get_template("call.html").render(**ctx))
            self.log_meta(f"/ko/call/{p['slug']}/", title, desc, og)

    # 발견 ───────────────────────────────────────────
    def build_finding(self):
        f = self.findings
        ui = UI["ko"]
        tw = f["this_week"]
        terms_rows = [
            {"label": "통역", "answers": tw["terms"]["interpreter"]["answers"], "occurrences": tw["terms"]["interpreter"]["occurrences"]},
            {"label": "1330 (관광통역안내 번호)", "answers": tw["terms"]["tourist_help_1330"]["answers"], "occurrences": tw["terms"]["tourist_help_1330"]["occurrences"]},
            {"label": "영어 · English", "answers": tw["terms"]["english"]["answers"], "occurrences": tw["terms"]["english"]["occurrences"]},
            {"label": "한국어", "answers": tw["terms"]["korean_lang"]["answers"], "occurrences": tw["terms"]["korean_lang"]["occurrences"]},
            {"label": "외국어", "answers": tw["terms"]["foreign_language"]["answers"], "occurrences": tw["terms"]["foreign_language"]["occurrences"]},
            {"label": "외국인", "answers": tw["terms"]["foreigner"]["answers"], "occurrences": tw["terms"]["foreigner"]["occurrences"]},
            {"label": "예약", "answers": tw["terms"]["reservation"]["answers"], "occurrences": tw["terms"]["reservation"]["occurrences"]},
        ]
        examples = {}
        for k in ("foreigner", "english"):
            examples[k] = [{"snippet": e["snippet"], "model_short": short_model(e["model"]), "question": e["question"],
                            "question_text": e["question_text"]} for e in tw["examples"][k][:6]]
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            root = "../" if lang == "en" else "../../"
            alt = "../ko/finding/" if lang == "en" else "../../finding/"
            ui_l = UI[lang]
            title = (f"발견: AI 답변 {f['answers_this_week']}건 중 ‘통역’ {tw['terms']['interpreter']['answers']}건 · ‘1330’ {tw['terms']['tourist_help_1330']['answers']}건 | {ui_l['site_name']}" if lang == "ko"
                     else f"Finding: 0 of {f['answers_this_week']} AI answers mention interpretation or 1330 | {ui_l['site_name']}")
            desc = (f"GenRank.com 2026-12-27 주 질문 {f['questions_this_week']}개·AI 답변 {f['answers_this_week']}건 전수 낱말 집계. ‘통역’ 0·‘1330’ 0·‘영어’ 2·‘외국인’ {tw['terms']['foreigner']['answers']}. 재현 명령·원본 해시 포함."
                    if lang == "ko" else
                    f"Word counts over all {f['answers_this_week']} AI answers to {f['questions_this_week']} GenRank.com questions (week 2026-12-27): interpretation 0, 1330 0, English 2, foreigner {tw['terms']['foreigner']['answers']}. Reproduce and hashes included.")
            og = self.make_og(f"og/finding-{lang}.jpg", ui_l["finding_k"], ("AI 답변 348건 중 ‘통역’ 0건" if lang == "ko" else "0 of 348 AI answers mention interpretation"), "GenRank.com 2026-12-27")
            ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}finding/"), SITE + og,
                                f=f, terms_rows=terms_rows, examples=examples, body_class="page-finding")
            self.write(f"{prefix}finding/index.html", self.env.get_template("finding.html").render(**ctx))
            self.log_meta(f"/{prefix}finding/", title, desc, og)

    # 이동·교통 가이드 ─────────────────────────────────
    GUIDE_SOURCES = [
        ("T-money — Foreigner Guide", "https://pay.tmoney.co.kr/ncs/pct/ugd/ReadFrgnGd.dev",
         "카드 구입·충전·환승 30분 규칙·환불", "Card sales, top-up, 30-minute transfer rule, refund"),
        ("서울특별시 — 기후동행카드(단기권) 소개 (수정 2026-12-15)", "https://news.seoul.go.kr/traffic/archives/510651",
         "단기권 가격·이용 범위·구매·환불", "Short-term pass prices, coverage, purchase and refund"),
        ("서울 공식 관광정보 — 기후동행카드 해외카드 결제 안내 (2026-03-06)",
         "https://korean.visitseoul.net/announcements/%EA%B8%B0%ED%9B%84%EB%8F%99%ED%96%89%EC%B9%B4%EB%93%9C-%ED%95%B4%EC%99%B8%EC%B9%B4%EB%93%9C-%EA%B2%B0%EC%A0%9C-%EC%95%88%EB%82%B4%EB%AC%B8-/KOB014087",
         "2026-03-17부터 해외 발급 카드로 구매·충전", "Overseas-issued cards accepted from 17 Mar 2026"),
        ("WOWPASS — 공식 FAQ", "https://wowpass.oopy.io/en",
         "발급비 6,000원·수수료·한도·T-money 잔액", "₩6,000 issue fee, fees, limits, T-money balance"),
        ("카카오모빌리티 — k.ride", "https://www.kakaomobility.com/k-ride",
         "외국인 전용 택시 앱: 가입·해외 카드·예상 요금·번역", "Visitor taxi app: sign-up, foreign cards, fare estimate, translation"),
        ("서울시 미디어허브 — 외국인 관광객 서울교통 (2026-01-20)", "https://mediahub.seoul.go.kr/archives/2016842",
         "기후동행카드 단기권·외국인 교통 안내", "Climate Card short-term pass and visitor transit"),
        ("Uber", "https://www.uber.com/",
         "한국 Uber Taxi(법인택시)·현장 결제", "Uber Taxi in Korea and in-person payment"),
        ("NAVER Map · KakaoMap", "https://map.naver.com/",
         "영문 지도·대중교통 길찾기", "English maps and transit directions"),
    ]

    def build_guide(self):
        default_course = planner.build_course(3, self.default_pct, False, self.themes_raw, self.places, self.villages, self.default_pct, self.regions)
        stops = []
        seen = set()
        for d in default_course["itinerary"]:
            for it in d["items"]:
                pid = it.get("place_id")
                if not pid or it["key"] == "stay" or pid in seen:
                    continue
                seen.add(pid)
                if pid in self.place_m:
                    p = self.place_m[pid]
                    stops.append({"slug": p["slug"], "name": p["name"], "name_en": p.get("name_en") or p["name"]})
                else:
                    v = self.village_m.get(pid)
                    if v:
                        stops.append({"slug": v["id"], "name": v["name"], "name_en": v.get("name_en") or v["name"]})
                if len(stops) >= 8:
                    break
            if len(stops) >= 8:
                break
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            root = "../" if lang == "en" else "../../"
            alt = "../ko/guide/" if lang == "en" else "../../guide/"
            ui = UI[lang]
            title = ("이동·교통 가이드 — T-money·기후동행카드·WOWPASS·택시(k.ride·Kakao T·Uber) | 열 가지 한국" if lang == "ko"
                     else "Getting Around Korea — T-money, Climate Card, WOWPASS & taxis (k.ride, Kakao T, Uber) | Ten Flavors")
            desc = ("외국인 여행자용 교통카드 구입·충전·환승 30분 규칙, 기후동행카드 단기권·WOWPASS 비교, k.ride·Kakao T·Uber 택시 사용법과 기사님께 보여 줄 한국어 카드. 2026-12-31 공식 안내 확인." if lang == "ko"
                    else "How visitors buy and top up a T-money card, the 30-minute transfer rule, Climate Card short-term pass vs WOWPASS, k.ride, Kakao T and Uber taxis, and Korean show-to-driver cards. Checked 2026-12-31.")
            og = self.make_og(f"og/guide-{lang}.jpg", ui["guide_k"], ("교통카드·지하철·택시 가이드" if lang == "ko" else "Transit cards, subway & taxi guide"), "T-money · Climate Card · WOWPASS · k.ride · Kakao T · Uber")
            ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}guide/"), SITE + og,
                                guide_sources=self.GUIDE_SOURCES, guide_stops=stops, body_class="page-guide")
            self.write(f"{prefix}guide/index.html", self.env.get_template("guide.html").render(**ctx))
            self.log_meta(f"/{prefix}guide/", title, desc, og)

    # 안내 ───────────────────────────────────────────
    def build_about(self):
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            root = "../" if lang == "en" else "../../"
            alt = "../ko/about/" if lang == "en" else "../../about/"
            ui = UI[lang]
            title = f"{ui['nav_about']} — {ui['site_name']}" if lang == "ko" else f"About & sources — {ui['site_name']}"
            desc = ("열 가지 한국의 산식·데이터 출처·라이선스·한계(전화·통역을 대신하지 않음, 좋아요는 브라우저에만 저장, TourAPI 미사용) · AI 도구 제작 기재."
                    if lang == "ko" else "How Ten Flavors calculates routes, its data sources and licences, limits (no calls or interpretation, local-only likes, no TourAPI) and AI tool disclosure.")
            og = self.make_og(f"og/about-{lang}.jpg", ui["nav_about"], ("이 서비스는 무엇이고, 무엇을 하지 않는가" if lang == "ko" else "What this is — and what it does not do"), "Ten Flavors")
            credits = []
            for p in self.places:
                rec = self.images["places"].get(p["slug"])
                if rec:
                    credits.append({"name": (p["name_en"] if (lang == "en" and p.get("name_en")) else p["name"]),
                                    "kind": rec.get("kind"), "credit": (rec.get("author") or "Wikimedia Commons") + " · " + (rec.get("license") or ""),
                                    "source_url": rec.get("source_url", "")})
            ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}about/"), SITE + og,
                                f=self.findings, meta=self.meta, image_credits=credits, body_class="page-about")
            self.write(f"{prefix}about/index.html", self.env.get_template("about.html").render(**ctx))
            self.log_meta(f"/{prefix}about/", title, desc, og)

    def build_404(self):
        ui = UI["ko"]
        og = "/assets/og-hero.jpg"
        # GH Pages 404 는 어느 깊이에서도 열리므로 사이트 루트 절대경로(/genrank-korea-route/)를 쓴다
        ctx = self.base_ctx("en", "/genrank-korea-route/", "/genrank-korea-route/ko/", "Page not found — Ten Flavors", "The page you asked for does not exist. Go back to the start.", SITE + "/404.html", SITE + og, noindex=True, body_class="page-404")
        self.write("404.html", self.env.get_template("404.html").render(**ctx))

    # sitemap / meta / fonts ─────────────────────────
    def build_sitemap(self):
        urls = [r[0] for r in self.map_meta]
        body = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        for u in sorted(urls):
            loc = SITE + (u if u.startswith("/") else "/" + u)
            pri = "1.0" if u in ("/", "/ko/") else ("0.8" if u.startswith("/theme") or u.startswith("/ko/theme") else "0.6")
            body.append(f"  <url><loc>{loc}</loc><changefreq>weekly</changefreq><priority>{pri}</priority></url>")
        body.append("</urlset>")
        (DIST / "sitemap.xml").write_text("\n".join(body) + "\n", encoding="utf-8")
        (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")

    def build_meta_tsv(self):
        out = ROOT / "docs" / "page-meta.tsv"
        out.parent.mkdir(exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            fh.write("path\ttitle\tdescription\tog_image\n")
            for path, title, desc, og in self.map_meta:
                fh.write("\t".join(x.replace("\t", " ").replace("\n", " ") for x in (path, title, desc, og)) + "\n")

    def subset_fonts(self):
        """화면에 실제로 나온 글자만 남긴 woff2 두 굵기 (Pretendard, SIL OFL 1.1)."""
        chars = set()
        for p in DIST.rglob("*.html"):
            chars.update(p.read_text(encoding="utf-8"))
        chars.update("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ%·→←↗—–.,:;!?()[]{}<>+-=/\'\" ★")
        for jp in (ROOT / "static").glob("*.js"):
            chars.update(jp.read_text(encoding="utf-8"))
        text = "".join(sorted(chars))
        tmp = ROOT / "scratch" / "_subset_chars.txt"
        tmp.parent.mkdir(exist_ok=True)
        tmp.write_text(text, encoding="utf-8")
        for src, dst in ((FONT_REG, "pretendard-400.woff2"), (FONT_BOLD, "pretendard-700.woff2")):
            out = DIST / "assets" / "fonts" / dst
            built = ROOT / "scratch" / ("_subset_" + dst)
            try:
                subprocess.run(["pyftsubset", str(src), f"--text-file={tmp}", "--flavor=woff2", f"--output-file={built}", "--layout-features=*"],
                               check=True, timeout=180)
                shutil.copy2(built, out)
                print("font", dst, out.stat().st_size)
            except Exception as e:  # noqa: BLE001
                # pyftsubset 이 없으면(cI) 이미 복사해 둔 커밋본 assets/fonts/*.woff2 를 그대로 쓴다
                print("font subset skipped (kept prebuilt):", e)


if __name__ == "__main__":
    Site().build()
