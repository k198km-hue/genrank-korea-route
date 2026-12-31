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
 "about_how_2": "사용자 배분 pct(10테마, 합계 100%로 환산)로 슬롯(days×3)을 최대잔여법으로 배정합니다. 하루 3칸은 테마가 겹치지 않게 라운드로빈으로 펼칩니다.",
 "about_how_3": "하루 안에서 장소를 고를 때는 그날 이미 고른 곳과의 직선거리(35km 이내 그대로, 90km 이내 0.35배, 밖 0.12배)로 가깝고 근거가 강한 곳을 먼저 고릅니다.",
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
 "about_limit_6": "농어촌 마을의 대표전화번호·프로그램은 공공데이터 기준일(2026-09-22)의 값이라 바뀌었을 수 있습니다. 전화 전에 마을 페이지에서 확인하세요.",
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
 "about_how_2": "Your percentages pct (rescaled to 100%) fill days×3 slots by the largest-remainder method; each day's three slots are dealt round-robin so themes do not pile up on one day.",
 "about_how_3": "Within a day, places are picked with a distance factor to the places already chosen (within 35 km ×1, within 90 km ×0.35, beyond ×0.12): close and well-evidenced first.",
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
 "about_limit_6": "Rural village phone numbers and programmes come from public data with a reference date of 2026-09-22 and may have changed — check before calling.",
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
        self.place_by_id = {p["id"]: p for p in self.places_raw}
        self.place_by_slug = {p["slug"]: p for p in self.places_raw}
        self.q_by_slug = {q["slug"]: q for q in self.questions_raw}
        self.village_by_id = {v["id"]: v for v in self.villages_raw}
        # 동선 엔진(2026-12-31 재설계): 권역·구역·영업시간 메타
        self.regions, self.place_meta = planner.load_config(ROOT)
        self.places, self.villages = planner.enrich(self.places_raw, self.villages_raw, self.regions, self.place_meta)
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
        return max(p["theme_ids"], key=lambda tid: p["w"].get(str(tid), 0))

    def course_view(self, course: dict, lang: str):
        """동선 코스 → 템플릿용 일차별 타임라인 뷰 (장소 카드 + 노트 + 이동 줄)."""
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
                        "km": it["km"], "mode": it["mode"], "minutes": it["minutes"], "text": None, "place": None, "village": None}
                if it.get("place_id"):
                    if it["place_id"] in self.place_m:
                        p = self.place_m[it["place_id"]]
                        tid = self.theme_for_place(p)
                        base["place"] = p
                        base["theme"] = tmap[tid]
                        base["hit"] = p["theme_hits"].get(str(tid))
                        base["quote_model_short"] = short_model(p.get("quote_model", ""))
                    else:
                        v = self.village_m[it["place_id"]]
                        base["village"] = v
                    base["kind"] = "village" if base["village"] else "place"
                else:
                    base["kind"] = "note"
                    if it["key"] == "transfer":
                        tr = self.regions["regions"][d["region"]]["transfer"]
                        base["text"] = tr[lang]
                    else:
                        base["text"] = notes.get(it.get("text_key") or "", "")
                base["mode_text"] = ui["mode"].get(it["mode"] or "", "")
                items.append(base)
            out.append({
                "day": d["day"], "region": d["region"], "zone": d["zone"], "role": d["role"],
                "region_name": reg["name_" + lang], "zone_name": zn.get("name_" + lang, ""),
                "transit": reg.get("transit_" + lang, ""),
                "transfer": ({"mode": d["transfer"]["mode"], "minutes": d["transfer"]["minutes"],
                              "text": reg["transfer"][lang]} if d.get("transfer") else None),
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
            "ui": {k: ui[k] for k in ("notes", "mode", "role", "hp", "village_tag", "village_public", "call_card_link", "call_now", "open_call_card", "unanimous_badge", "evidence_k", "evidence_k2", "day_n", "week_short", "default_course_note", "hero_cap")},
            "week_start": self.week_start,
            "default_pct": {str(k): v for k, v in self.default_pct.items()},
            "themes": [
                {"id": t["id"], "key": t["key"], "name_ko": t["name_ko"], "name_en": t["name_en"],
                 "status": t["status"], "placeable": t["placeable"]}
                for t in self.themes_raw
            ],
            "places": [
                {k: p.get(k) for k in ("id", "slug", "name", "name_en", "theme_ids", "w", "unanimous", "mention_answers",
                                       "rank", "rank_category", "theme_hits", "genrank_url", "quote", "quote_model",
                                       "lat", "lon", "sido_ko", "sido_en", "zone", "kind", "duration", "hours",
                                       "hours_note_ko", "hours_note_en")}
                for p in self.places
            ],
            "villages": [
                {k: v.get(k) for k in ("id", "name", "name_en", "phone", "phone_tel", "program", "distance_km",
                                       "sido", "sigungu", "anchor", "anchor_name", "zone", "lat", "lon")}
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
        for name in ("hero.webm", "hero.mp4", "hero-480.webm", "hero-480.mp4", "hero-poster.webp", "hero-poster-480.webp"):
            shutil.copy2(ROOT / "assets" / name, out / name)
        for n in (2, 3, 4):   # 히어로 회전 클립(서울 야경 · 설악산 · 야시장)
            for suf in (".webm", ".mp4", "-480.webm", "-480.mp4", "-poster.webp", "-poster-480.webp"):
                shutil.copy2(ROOT / "assets" / f"hero{n}{suf}", out / f"hero{n}{suf}")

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
                    h = st["hit"]
                    why_rows.append({
                        "slug": p["slug"], "name": p["name"], "theme": st["theme"]["name"],
                        "evidence": (f"{h['answers']}/{h['of']} 답변 · {h['pct']}%" if lang == "ko" else f"{h['answers']}/{h['of']} answers · {h['pct']}%"),
                        "genrank_url": p["genrank_url"],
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
                ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}theme/{tid}/"), SITE + og,
                                    theme=th, places=places, questions=qs, categories=cats,
                                    products=self.products if tid == 7 else None, body_class="page-theme")
                ctx["jsonld"] = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": th["name"],
                                            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": p["name"], "url": self.abs(f"place/{p['slug']}/")} for i, p in enumerate(places[:10])]}, ensure_ascii=False)
                self.write(f"{prefix}theme/{tid}/index.html", self.env.get_template("theme.html").render(**ctx))
                self.log_meta(f"/{prefix}theme/{tid}/", title, desc, og)

    # 장소 ───────────────────────────────────────────
    def build_places(self):
        for lang in ("ko", "en"):
            prefix = "" if lang == "en" else "ko/"
            for p in self.places_raw:
                tid = self.theme_for_place(p)
                th = self.theme(tid, lang)
                ui = UI[lang]
                root = "../../" if lang == "en" else "../../../"
                alt = f"../../ko/place/{p['slug']}/" if lang == "en" else f"../../../place/{p['slug']}/"
                hit = p["theme_hits"][str(tid)]
                hits = []
                for h in p["hits"]:
                    q = self.q_by_slug[h["q"]]
                    hits.append({"q": h["q"], "text": q["text"], "answers": h["answers"], "of": h["of"], "week": q["week_start"], "this_week": q["this_week"]})
                p2 = dict(p)
                p2["hits"] = hits
                p2["quote_model_short"] = short_model(p.get("quote_model", ""))
                villages = self.villages_by_anchor.get(p["id"], []) if tid == 6 else []
                cat_name = ""
                if p.get("rank_category") and p["rank_category"] in self.categories:
                    c = self.categories[p["rank_category"]]
                    cat_name = c["name_ko"] if lang == "ko" else (c["name_en"] or c["name_ko"])
                nm = p["name"] + (f" ({p['name_en']})" if lang == "en" and p["name_en"] else "")
                title = (f"{p['name']}{' — ' + p['name_en'] if p['name_en'] else ''} — {th['name']} · AI 답변 {hit['answers']}/{hit['of']} | {ui['site_name']}" if lang == "ko"
                         else f"{p['name_en'] or p['name']} — {th['name']} · {hit['answers']}/{hit['of']} AI answers | {ui['site_name']}")
                desc = (f"GenRank.com 2026-12-27 주 측정. {th['name']} 테마에서 AI 답변 {hit['answers']}/{hit['of']}건({hit['pct']}%)이 꼽은 {p['name']}. 근거 질문·원문·지도·전화·1330 카드. 출처: GenRank.com" if lang == "ko"
                        else f"GenRank.com week 2026-12-27: {p['name_en'] or p['name']} named in {hit['answers']}/{hit['of']} AI answers ({hit['pct']}%) for {th['name']}. Evidence, maps, call card.")
                og = self.make_og(f"og/place-{p['slug']}-{lang}.jpg", f"{th['name']} · {ui['evidence_k']} {hit['answers']}/{hit['of']}", nm, f"{hit['pct']}% · GenRank.com 2026-12-27")
                ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}place/{p['slug']}/"), SITE + og,
                                    place=p2, theme=th, hit=hit, villages=villages, category_name=cat_name,
                                    qurl=lambda slug: f"https://www.genrank.com/ko-kr/q/{slug}", body_class="page-place")
                ctx["jsonld"] = json.dumps({"@context": "https://schema.org", "@type": "TouristAttraction", "name": p["name"],
                                            "address": p.get("display_name", ""), "url": self.abs(f"{prefix}place/{p['slug']}/"),
                                            "geo": ({"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lon"]} if p.get("lat") is not None else None)}, ensure_ascii=False)
                self.write(f"{prefix}place/{p['slug']}/index.html", self.env.get_template("place.html").render(**ctx))
                self.log_meta(f"/{prefix}place/{p['slug']}/", title, desc, og)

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
        # 장소 카드
        for p in self.places_raw:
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
            card["sido"] = p.get("sido_ko", "")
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
            ctx = self.base_ctx(lang, root, alt, title, desc, self.abs(f"{prefix}about/"), SITE + og,
                                f=self.findings, meta=self.meta, body_class="page-about")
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
