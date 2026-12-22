#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
수저 시뮬레이터 — 오프라인 시드 스냅샷 빌더.

data/snapshot.json 을 GenRank.com *공개 지수 페이지*에서 옮긴 값으로 만든다
(한국어 측정 주 2026-52 · 2026-12-20 에디션). 10개 지수는 RANK TOWER 시드
(scripts/seed_base_ko.json)에서 그대로 가져오고, 이 시뮬레이터가 새로 쓰는
6개 지수(동네·은행·증권·대출·재무설계·중개업소)는 공개 페이지에서 옮겨 적었다.

GenRank API v2 키가 연결되면 scripts/fetch_genrank.py 가 같은 형식의
data/snapshot.json 을 주간 응답으로 갱신한다. 키는 저장소에 들어가지 않는다.

Run:  python3 scripts/build_seed_snapshot.py
"""
import datetime
import json
import os
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "scripts", "seed_base_ko.json")
OUT = os.path.join(ROOT, "data", "snapshot.json")
KST = datetime.timezone(datetime.timedelta(hours=9))
LOCALE = "ko-kr"
WEEK = "2026-52"
EDITION = "2026-12-20"
WEEKS = ["2026-44", "2026-45", "2026-46", "2026-47", "2026-48", "2026-49", "2026-50", "2026-51", "2026-52"]


def q(s):
    return urllib.parse.quote(str(s), safe="-_.~")


# --------------------------------------------------------------------------
# 이 시뮬레이터가 새로 쓰는 6개 지수
# https://www.genrank.com/ko-kr/c/<key>  (2026-52주 · 2026-12-20 에디션)
# --------------------------------------------------------------------------
NEW_CATS = [
    {
        "key": "places-realestate",
        "name": "동네 및 주거 지역",
        "name_en": "Neighborhoods & Areas",
        "brands": 491,
        "qcount": 6,
        "tops": [
            (1, "세종시", 77.4, "세종시"), (2, "신림", 76.2, "신림"), (3, "관악구", 74.0, "관악구"),
            (4, "노원구", 71.2, "노원구"), (5, "송파구", 65.2, "송파구"), (6, "경기 양평", 61.3, "경기-양평"),
            (7, "봉천", 61.1, "봉천"), (8, "마포구", 59.7, "마포구"), (9, "서초구", 58.1, "서초구"),
            (10, "성동구", 57.3, "성동구"),
        ],
        "qs": [
            ("neighborhoods-live-ko", "가장 살기 좋은 동네는 어디인가?", ["세종시", "서초구", "수원시"]),
            ("places-live-families-ko", "가족이 살기 가장 좋은 동네는?", ["송파구", "서초구", "가양3동"]),
            ("areas-offer-value-homebuyers-ko", "내 집 마련에 가성비 좋은 지역은?", ["노원구", "관악구", "금천구"]),
            ("realestate-best-general", "사회초년생이 자취하기 좋은 동네 추천해 줘", ["신림", "봉천", "관악구"]),
            ("realestate-best-general-2", "신혼부부가 살기 좋은 동네 어디야?", ["공덕", "성동구", "마포구"]),
            ("realestate-best-general-3", "전원주택 짓고 살기 좋은 지역 추천해 줘", ["경기 양평", "가평", "양평"]),
        ],
    },
    {
        "key": "services-financial-banks",
        "name": "은행 및 뱅킹",
        "name_en": "Banks & Banking",
        "brands": 89,
        "qcount": 7,
        "tops": [
            (1, "카카오뱅크", 317.4, "카카오뱅크"), (2, "토스뱅크", 312.1, "토스뱅크"), (3, "KB국민은행", 228.8, "kb국민은행"),
            (4, "신한은행", 173.1, "신한은행"), (5, "하나은행", 140.5, "하나은행"), (6, "케이뱅크", 116.1, "케이뱅크"),
            (7, "우리은행", 82.4, "우리은행"), (8, "IBK기업은행", 65.8, "ibk기업은행"), (9, "다올저축은행", 56.3, "다올저축은행"),
            (10, "NH농협은행", 55.7, "nh농협은행"),
        ],
        "qs": [
            ("financial-banks-transactional-general", "예적금 금리 높은 은행 추천해 줘", ["전북은행", "SC제일은행", "부산은행"]),
            ("financial-banks-transactional-general-2", "파킹통장 이자 많이 주는 은행 어디야?", ["다올저축은행", "OK저축은행", "KB저축은행"]),
            ("financial-banks-best-general-3", "모임통장 만들기 좋은 은행 추천해 줘", ["카카오뱅크", "토스뱅크", "케이뱅크"]),
            ("banks-offer-digital-banking-experience-ko", "디지털 뱅킹이 가장 잘 되어 있는 은행은?", ["토스뱅크", "카카오뱅크", "KB국민은행"]),
            ("financial-banks-transactional-general-3", "해외여행 갈 때 환전 수수료 싼 은행 어디야?", ["하나은행", "신한은행", "KB국민은행"]),
            ("financial-banks-best-general", "주거래 은행 어디가 좋아?", ["KB국민은행", "신한은행", "카카오뱅크"]),
            ("financial-banks-best-general-2", "개인사업자 통장 만들기 좋은 은행 어디야?", ["토스뱅크", "카카오뱅크", "KB국민은행"]),
        ],
    },
    {
        "key": "services-financial-investing",
        "name": "투자 및 증권",
        "name_en": "Investing & Brokerage",
        "brands": 71,
        "qcount": 7,
        "tops": [
            (1, "미래에셋증권", 389.7, "미래에셋증권"), (2, "토스증권", 283.9, "토스증권"), (3, "삼성증권", 266.0, "삼성증권"),
            (4, "키움증권", 250.4, "키움증권"), (5, "한국투자증권", 236.9, "한국투자증권"), (6, "KB증권", 183.4, "kb증권"),
            (7, "NH투자증권", 155.8, "nh투자증권"), (8, "삼성자산운용", 97.2, "삼성자산운용"), (9, "메리츠증권", 87.0, "메리츠증권"),
            (10, "신한투자증권", 86.6, "신한투자증권"),
        ],
        "qs": [
            ("financial-investing-best-general", "주식 계좌 만들려는데 증권사 어디가 좋아?", ["미래에셋증권", "토스증권", "키움증권"]),
            ("financial-investing-transactional-general", "주식 거래 수수료 싼 증권사 어디야?", ["미래에셋증권", "키움증권", "토스증권"]),
            ("financial-investing-best-general-2", "주식 초보한테 좋은 증권사 추천해 줘", ["토스증권", "키움증권", "미래에셋증권"]),
            ("financial-investing-best-general-3", "해외주식 하기 좋은 증권사 추천해 줘", ["토스증권", "미래에셋증권", "키움증권"]),
            ("financial-investing-best-general-4", "연금저축이나 IRP 계좌 만들기 좋은 증권사 어디야?", ["미래에셋증권", "삼성증권", "한국투자증권"]),
            ("financial-investing-best-general-5", "공모주 청약하기 좋은 증권사 어디야?", ["한국투자증권", "NH투자증권", "미래에셋증권"]),
            ("financial-investing-best-general-6", "ETF 운용 잘하는 자산운용사 어디야?", ["삼성자산운용", "미래에셋자산운용", "한국투자신탁운용"]),
        ],
    },
    {
        "key": "services-financial-loans",
        "name": "대출 서비스",
        "name_en": "Loans",
        "brands": 99,
        "qcount": 7,
        "tops": [
            (1, "우리은행", 177.9, "우리은행"), (2, "KB국민은행", 163.8, "kb국민은행"), (3, "토스", 114.0, "토스"),
            (4, "카카오뱅크", 112.8, "카카오뱅크"), (5, "토스뱅크", 108.8, "토스뱅크"), (6, "신한은행", 102.7, "신한은행"),
            (7, "NH농협은행", 91.1, "nh농협은행"), (8, "핀다", 85.9, "핀다"), (9, "하나은행", 85.3, "하나은행"),
            (10, "케이뱅크", 85.0, "케이뱅크"),
        ],
        "qs": [
            ("financial-loans-transactional-general-2", "전세자금대출 금리 낮은 은행 어디야?", ["NH농협은행", "우리은행", "KB국민은행"]),
            ("mortgage-lenders-offer-rates-ko", "주택담보대출 금리가 가장 좋은 곳은?", ["우리은행", "BNK경남은행", "KB국민은행"]),
            ("financial-loans-transactional-general", "신용대출 금리 낮은 은행 어디야?", ["KB국민은행", "우리은행", "신한은행"]),
            ("financial-loans-best-general-2", "대출 비교 앱 어디가 좋아?", ["토스", "핀다", "Naver Pay"]),
            ("financial-loans-best-general-3", "신용점수 낮아도 대출받을 수 있는 곳 어디야?", ["서민금융진흥원", "서민금융통합지원센터", "신용회복위원회"]),
            ("financial-loans-best-general", "개인사업자 대출 잘 나오는 은행 추천해 줘", ["카카오뱅크", "소상공인시장진흥공단", "토스뱅크"]),
            ("financial-loans-transactional-general-3", "자동차 할부 금리 낮은 캐피탈사 어디야?", ["현대캐피탈", "KB캐피탈", "우리금융캐피탈"]),
        ],
    },
    {
        "key": "services-financial-advisors",
        "name": "재무설계 및 자산관리",
        "name_en": "Financial Planning & Advice",
        "brands": 80,
        "qcount": 4,
        "tops": [
            (1, "KB국민은행", 109.6, "kb국민은행"), (2, "미래에셋증권", 93.2, "미래에셋증권"), (3, "하나은행", 88.7, "하나은행"),
            (4, "서민금융진흥원", 80.6, "서민금융진흥원"), (5, "삼성증권", 74.6, "삼성증권"), (6, "핀트", 69.9, "핀트"),
            (7, "파운트", 67.8, "파운트"), (8, "신한은행", 63.8, "신한은행"), (9, "에임", 58.6, "에임"),
            (10, "금융감독원", 46.9, "금융감독원"),
        ],
        "qs": [
            ("financial-advisors-best-general-4", "무료 재무상담 받을 수 있는 곳 어디야?", ["서민금융진흥원", "신용회복위원회", "금융감독원"]),
            ("financial-advisors-best-general", "자산관리 PB 서비스 좋은 은행이나 증권사 어디야?", ["KB국민은행", "삼성증권", "하나은행"]),
            ("financial-advisors-best-general-2", "로보어드바이저 서비스 추천해 줘", ["핀트", "파운트", "에임"]),
            ("financial-advisors-best-general-3", "노후 준비 상담 받기 좋은 금융회사 어디야?", ["하나은행", "국민연금공단", "KB국민은행"]),
        ],
    },
    {
        "key": "services-realestate-agents",
        "name": "부동산 중개업소",
        "name_en": "Real Estate Agents",
        "brands": 144,
        "qcount": 8,
        "tops": [
            (1, "네이버 부동산", 253.9, "네이버-부동산"), (2, "직방", 217.1, "직방"), (3, "다방", 168.1, "다방"),
            (4, "피터팬의 좋은 방 구하기", 145.2, "피터팬의-좋은-방-구하기"), (5, "부톡", 98.8, "부톡"),
            (6, "미스터홈즈", 89.4, "미스터홈즈"), (7, "호갱노노", 87.9, "호갱노노"), (8, "네모", 82.0, "네모"),
            (9, "경기 안심 부동산", 79.7, "경기-안심-부동산"), (10, "RE/MAX", 75.8, "re-max"),
        ],
        "qs": [
            ("realestate-agents-best-proptech-agent", "부동산 중개 앱 중에 제일 괜찮은 거 추천해 줘", ["네이버 부동산", "직방", "호갱노노"]),
            ("realestate-agents-transactional-proptech-agent", "집주인 직거래 매물 많은 부동산 앱 추천해 줘", ["피터팬의 좋은 방 구하기", "당근 부동산", "복덕빵"]),
            ("realestate-agents-best-studio-rental", "사회초년생이 원룸 구할 때 이용하기 좋은 부동산 중개 서비스 추천해 줘", ["네이버 부동산", "직방", "다방"]),
            ("realestate-agents-best-studio-rental-2", "전세 사기 걱정 덜 수 있는 부동산 중개 서비스 추천해 줘", ["경기 안심 부동산", "주택도시보증공사", "네이버 부동산"]),
            ("realestate-agents-best-corporate-agent", "꼬마빌딩 매매 중개 잘하는 법인 추천해 줘", ["빌사남 부동산중개법인", "탑빌딩 부동산중개법인", "위온어스"]),
            ("realestate-agents-transactional-apartment-sale", "반값 복비 부동산 중개 서비스 추천해 줘", ["부톡", "다윈중개", "집토스"]),
            ("realestate-agents-best-general", "부동산 중개 프랜차이즈 브랜드 어디가 좋아?", ["미스터홈즈", "RE/MAX", "부동산이즈"]),
            ("realestate-agents-best-general-2", "가게 자리 구할 때 쓰기 좋은 상가 매물 앱 추천해 줘", ["네모", "디스코", "점포라인"]),
        ],
    },
]


def to_category(c):
    key = c["key"]
    rankings = []
    for rank, name, score, slug in c["tops"]:
        rankings.append({
            "rank": rank, "name": name, "score": score, "slug": slug,
            "href": "/%s/e/%s" % (LOCALE, q(slug)), "previous_rank": None,
        })
    questions = []
    for slug, text, top in c["qs"]:
        questions.append({
            "slug": slug, "text": text, "top": list(top),
            "href": "/%s/q/%s" % (LOCALE, q(slug)),
        })
    return {
        "key": key, "name": c["name"], "name_en": c["name_en"], "root": key.split("-")[0],
        "parent_key": None, "brands": c["brands"], "questions_count": c["qcount"],
        "week": WEEK, "edition": EDITION, "href": "/%s/c/%s" % (LOCALE, key),
        "leaders": [[r[1], r[2]] for r in c["tops"][:3]],
        "rankings": rankings, "questions": questions, "trend_weeks": WEEKS,
    }


def main():
    base = json.load(open(BASE, encoding="utf-8"))
    cats = dict(base["categories"])
    for c in NEW_CATS:
        cat = to_category(c)
        cats[cat["key"]] = cat
    order = sorted(cats.keys())
    weeks = sorted(set(base.get("weeks") or []) | set(WEEKS))
    snap = {
        "meta": {
            "schema": 1,
            "site": "수저 시뮬레이터",
            "generated_at": datetime.datetime.now(KST).isoformat(timespec="seconds"),
            "source": "genrank-public-web",
            "source_label": {
                "ko": "GenRank.com 공개 지수 페이지(2026-52주 · 2026-12-20 에디션)에서 옮긴 오프라인 시드",
            },
            "refresh": "scripts/fetch_genrank.py 가 GenRank API v2 응답으로 이 파일을 갱신합니다.",
            "api_paths": [
                "/runs?language=ko&weeks=8",
                "/categories?language=ko&limit=1000",
                "/categories/{key}/rankings?language=ko&limit=10",
                "/categories/{key}/questions?language=ko&limit=12",
            ],
        },
        "langs": {
            "ko": {
                "locale": LOCALE, "week": WEEK, "weeks": weeks, "edition": EDITION,
                "weekly": True, "order": order, "categories": cats,
            }
        },
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)
    print("wrote %s — %d categories (week %s, edition %s)" % (OUT, len(order), WEEK, EDITION))


if __name__ == "__main__":
    main()
