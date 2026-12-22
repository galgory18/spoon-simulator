# 🥇 수저 시뮬레이터 (THE SPOON REPORT)

> **금·은·동수저로 출발해, AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?**

- 라이브: **https://galgory18.github.io/spoon-simulator/**
- 수저별 리포트: `/spoon/bronze/` · `/spoon/silver/` · `/spoon/gold/`
- 금리 시나리오: `/scenario/down/` · `/scenario/flat/` · `/scenario/up/`
- GenRank 지수별 리포트: `/category/{key}/` (16장)
- 장르: 교육용 비교 시뮬레이션 (설치 없음 · 무료 · 서버 호출 없음 · 정적 정적 사이트)
- 데이터 출처: **GenRank.com 공개 지수** (측정 주 2026-52 · 2026-12-20 에디션)
- 출품: **GenRank 개발·영상 공모전 2027 — 개발 트랙** 후보작 (GenRank.com과 무관한 별도 제작물)

> ⚠️ **투자 권유 아님 · 교육용 비교 시뮬레이션.** 수익률과 금리는 설명을 위한 가정이며 미래를 예측하지 않습니다.
> 세금·대출 한도는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가의 확인이 필요합니다.

---

## 1. 무엇을 하나

GenRank.com은 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭 — **AI 서비스 6곳**에
같은 질문을 매주 묻고, 답변에 브랜드가 얼마나 자주·얼마나 앞에서 언급됐는지 점수로 합칩니다.

이 서비스는 그 **‘AI 추천 1위’**를 소비하는 대신, 두 가지 10년(2026~2036)을 같은 규칙으로 굴려 나란히 보여 줍니다.

| | AI 1위만 (집중) | 공식 계산 분산 |
|---|---|---|
| 부동산 | AI 1위 동네 **세종시** (동네 및 주거 지역 1위 · 77.4점) | 수도권·지방 분산 바스켓 |
| 주식 | AI 1위 기업 **KB국민은행**(금융 서비스 1위 · 578.0점) 70 % + AI 1위 핫플 **컴포즈커피**(카페 1위 · 194.1점) 30 % | 시장 바스켓(국내 주식형 ETF 가정) |
| 예금 | AI 1위 은행 **카카오뱅크**(은행 및 뱅킹 1위 · 317.4점) · 절세 없음 | 예금자보호 1억 한도 분산 + ISA |
| 대출 | **DSR 40 %** 한도까지 영끌 · 스트레스 DSR(지방 0.75 %p) | **DSR 20 %** 자율 한도 · 스트레스 DSR(수도권 3.0 %p) |
| 세금 | 취득세·보유세·금융소득세 15.4 % | + ISA(200만 비과세·초과 9.9 %) |

**1탭 시작** — `[동수저로 실험 시작]` / `[은수저]` / `[금수저]` → 월 소득·생활비·금리 시나리오(하락 2.50 % / 보합 3.25 % / 상승 4.50 %)·투자 비중(부동산·주식·예금)·세금 옵션을 조절하면 **10년 순자산 곡선·결산표·파생 문장**이 실시간으로 다시 계산됩니다.

**바로 할 일**
- **조건 링크 복사** — 상태 전체가 URL 쿼리에 들어가 그대로 공유됩니다 (`?spoon=bronze&scen=flat&strat=ai&income=260&living=200&wh=70&ws=25&wd=5&tax=1`).
- **결과 카드 저장** — 1080×1350 PNG(캔버스로 그림) 영수증.
- **대출·세금 체크리스트 복사** — DSR·취득세·금리·비상금·세금·양도세·예금자보호 한도를 현재 조건의 숫자로.

### 화면 구성
1. **마스트헤드 · 헤드라인 · 투자 권유 아님 고지** (첫 화면)
2. **1탭 시작 + 전략 스위치**
3. **시뮬레이터** — 왼쪽 입력, 오른쪽 결과(큰 숫자 → 계급 이동 → 비교 문장 → SVG 10년 궤적 → 6칸 지표 → 2036 결산표 → 숫자로 읽는 이유)
4. **AI 6곳이 1위로 찍은 이름** — 각 1위 옆에 GenRank.com 지수 직접 링크 + 측정 주
5. **파생 사실** — 기본 조건에서 계산된 숫자 (2년 차 현금고갈, 하락기 격차, 세종시 전세가율 52.9 %, 금투세 폐지 15.4 % vs ISA 9.9 %)
6. **공식과 가정** — 법령·기관 출처 링크 표 + 수익률 가정 표 + 모델이 하지 않는 것
7. **이어서 읽기** — 수저·시나리오·16개 GenRank 지수 리포트 링크
8. **FAQ** (JSON-LD FAQPage와 같은 문답)
9. **푸터** — 데이터 주·생성 시각·면책·AI 도구 활용 고지

### 안정성 UI (`?sim_state=`)
| 값 | 화면 |
|---|---|
| (없음) | 정상 — 상태바에 측정 주·에디션·생성 시각 |
| `?sim_state=error` | 오류 배너 + 결과 자리에 오류 블록 + **[다시 시도]** (누르면 정상 복귀) |
| `?sim_state=empty` | “이번 주 측정 결과가 비어 있어 직전 스냅샷으로 계산합니다” 안내 배너 |
| `?sim_state=slow` | “느린 응답 — 불러오는 중…” 배너 + 스켈레톤, 1.4초 뒤 정상 렌더 |

---

## 2. 로컬에서 실행

```bash
cd contests/spoon_simulator
python3 scripts/build_seed_snapshot.py     # (선택) 공개 지수 → data/snapshot.json 오프라인 시드 재생성
python3 scripts/build_static.py            # 정적 페이지 23장 + data.js + sitemap + robots + OG 23장
python3 -m http.server 8000                # http://127.0.0.1:8000/index.html
```

- 사이트 주소 바꾸기: `python3 scripts/build_static.py --site-url https://example.com/어디든`
  (canonical·og:url·sitemap·robots에 반영)
- OG 이미지 생략: `--no-og` (Pillow 필요 — `pip install pillow`)
- 의존성: Python 3.10+ 표준 라이브러리 + Pillow(OG 이미지용). 프런트엔드는 외부 라이브러리 0개, 외부 요청 0건.

### 생성물
```
index.html                               홈 + 인터랙티브 시뮬레이터 (기본 상태 미리 렌더)
spoon/{bronze,silver,gold}/index.html    수저별 10년 리포트 (3장)
category/{key}/index.html                GenRank 지수별 리포트 (16장)
scenario/{down,flat,up}/index.html       금리 시나리오 리포트 (3장)
404.html · sitemap.xml · robots.txt
assets/css/style.css · assets/js/{data,model,app}.js · assets/og/*.png (23장, 1200×630)
data/{snapshot.json, model_params.json, facts.json}
scripts/{build_seed_snapshot, fetch_genrank, build_static, make_og, spoon_model}.py
tests/{verify.py, mock_api.py}
.github/workflows/update-genrank.yml
```

### 검증 (Playwright, Chromium)
```bash
python3 tests/verify.py                       # 로컬 정적 서버 자동 기동 + PC 1366×768 / 모바일 390×844
python3 tests/verify.py --base https://galgory18.github.io/spoon-simulator   # 배포 후 실 URL 스모크
```
스크린샷과 `report.json` 이 `screenshots/` 에 저장됩니다. 콘솔 오류·페이지 오류·실패 요청이 0건이어야 통과합니다.

---

## 3. 계산 공식 · 출처 · 가면

모든 숫자는 `data/model_params.json` 하나에 있고, 브라우저(`assets/js/model.js`)와 정적 빌드(`scripts/spoon_model.py`)가 **같은 규칙**으로 계산합니다.

### 출발 조건과 계급
| 수저 | 출발 순자산 | 월 소득(세후 가정) | 2026 계급 경계 | 2036 계급 경계 (물가 2.4 %×10년) |
|---|---|---|---|---|
| 동수저 | 3,000만 원 | 260만 원 | 동 < 1억 | 동 < 1.27억 |
| 은수저 | 1억 원 | 350만 원 | 은 1억~3억 | 은 1.27억~3.8억 |
| 금수저 | 3억 원 | 550만 원 | 금 ≥ 3억 | 금 ≥ 3.8억 |

기본 월 생활비 200만 원 · 비상금 = 생활비 × 3개월 · 강제 매각은 시가의 85 % 가정.

### 공식 (2026-12-23 확인)
| 항목 | 값 | 출처 |
|---|---|---|
| 기준금리 | **3.25 %** (2026-11-26 인상) · 시나리오 하락 2.50 / 보합 3.25 / 상승 4.50 % | [한국은행 기준금리 추이](https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761) |
| 주담대·예금 금리 | 주담대 = 기준금리 + 1.45 %p · 예금 = 기준금리 − 0.25 %p | 가정 |
| 스트레스 DSR 3단계 | 수도권·규제 **3.0 %p** · 지방 비규제 **0.75 %p** (2026-12-18 행정지도, 지방 유예 2027-06-30까지) | [금융위원회·연합뉴스](https://www.yna.co.kr/view/AKR20260618164500002) |
| DSR | 은행권 40 % (스트레스 DSR 반영) · 분산 전략은 20 % 자율 한도 | [금융위원회 「3단계 DSR 시행」](https://www.fsc.go.kr/no010107/84854) |
| 취득세 (1주택) | 6억 이하 1 % · 6~9억 (가액×2÷3억−3) % · 9억 초과 3 % + 지방교육세 10 % | [지방세법 제11조 제1항 제8호·제151조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1031175141) |
| 금융소득세 | 배당·이자 **15.4 %** · 금투세 폐지(소액주주 국내 주식 매매차익 비과세, 2024-12-31) | [소득세법 제87조의2 삭제](https://www.etfstyle.com/guide/tax/financial-investment-income-tax-repeal) |
| ISA | 비과세 200만 원 · 초과분 9.9 % 분리과세 | [조세특례제한법 제91조의18](https://solgit.shinhan.com/sc26090539.html) |
| 예금자보호 | 1억 원 (2025-09~) | [금융위원회](https://www.fsc.go.kr/no010107/84854) |
| 전세가율 | 전국 69.2 % · **세종 52.9 %** · 수도권 63.0 % (2026-10) | [KOSIS·한국부동산원 「매매가격 대비 전세가격비」](https://www.agongmap.co.kr/jeonse-ratio/) |
| 1주택 양도세 | 12억 원 이하 비과세(2년 보유·거주)·초과분 과세 | 소득세법 제89조 |

**간이 가정:** 보유세 연 0.15 %, 중개·법무 등 부대비용 0.4 %, 전용 85 ㎡ 이하(농어촌특별세 비과세), 12억 초과 양도세는 장기보유특별공제 80 % · 세율 22 % 일괄.
LTV·신용대출·전세대출·종합부동산세·다주택 중과·지역별 실거래가·개별 주가는 반영하지 않았습니다.

### 수익률 가정 (연 명목, 하락 / 보합 / 상승)
| 자산 | AI 1위만 | 공식 계산 분산 |
|---|---|---|
| 부동산 (임대 포함) | 9.0 % / 4.0 % / −3.5 % | 5.5 % / 3.5 % / 1.0 % |
| 주식 (배당 포함) | 15.0 % / 5.5 % / −4.0 % | 7.6 % / 6.5 % / 4.6 % |
| 배당수익률 | 1.5 % | 2.0 % |
| 예금금리 | 2.25 % / 3.00 % / 4.25 % | 2.25 % / 3.00 % / 4.25 % |
| 주담대 금리 | 3.95 % / 4.70 % / 5.95 % | 3.95 % / 4.70 % / 5.95 % |

**이야기의 핵심:** AI 1위 자산은 금리에 민감하게(베타 큼), 분산 바스켓은 둔감하게 움직이도록 잡았습니다.
그래서 **금리가 내리면 AI 1위가 이기고, 올리면 무너집니다.** 동수저는 금리를 낮춰도 DSR 40 % 영끌의 월 원리금이 소득의 36.7 %에 달해 생활비를 더하면 매달 적자 — 비상금이 2년 차에 바닥납니다.

### 계산 순서 (요약)
1. 비상금 E = 3 × 생활비. 투자 가능 자기자본 C0 = 출발 순자산 − E.
2. 자기자본 중 부동산 비중만큼 `D_budget`. 대출 한도 `L = (월소득 × DSR한도) × 연금현가(스트레스 금리, 30년)`.
3. 주택 매매가 P는 `(D_budget + L) / (1 + 취득세율 + 0.4 %)` 반복 수렴. 자기자본에서 취득세·부대비용을 뺀다.
4. 120개월 루프: 자산 성장 → 대출 상환(변동금리, 매월 재계산) → 보유세 → `월소득 − 생활비 − 원리금` → 흑자면 주식·예금 비중대로, 적자면 예금 → 주식 → (바닥나면) 주택 강제 매각(85 %) 순으로 충당.
5. 연말 금융소득세(15.4 %, 분산은 ISA 200만 비과세·초과 9.9 %) 차감. 10년 뒤 12억 초과 주택은 양도세 간이 추정.
6. 10년 뒤 순자산 = 부동산 + 주식 + 예금 − 대출 − 양도세. 2036 계급 경계로 계급 이동 판정.

### 파생 사실 (기본 조건에서 계산되는 문장)
- 동수저가 AI 1위만 고르면: 대출 1억 8,418만 원 · 월 원리금 95.5만 원(소득의 36.7 %) · 매달 35.5만 원 적자 → **2년 차 현금고갈, 4년 차 강제매각**.
- 같은 조건 공식 분산: 10년 뒤 1억 2,040만 원 — **격차 +4,397만 원**.
- 금리가 2.50 %로 내리면 은수저 AI 1위만은 **1억 4,622만 원**으로 분산(1억 5,225만 원)보다 602만 원 앞섬. 4.50 %로 오르면 **3,792만 원 vs 2억 9,427만 원**으로 역전.
- AI 1위 동네 세종시 전세가율 52.9 % (전국 69.2 %보다 16.3 %p 낮음) · 금투세 폐지 → 배당·이자 15.4 % vs ISA 9.9 %.

---

## 4. GenRank.com 연결

### 데이터 스냅샷
`data/snapshot.json` — GenRank.com 공개 지수 페이지에서 옮긴 **오프라인 시드**(한국어 측정 주 **2026-52** · **2026-12-20 에디션**).
16개 지수 각각: 이름 · 순위 브랜드 수 · 질문 수 · 상위 10개 브랜드(순위·점수·GenRank 링크) · 질문과 상위 3개 · 측정 주.

| # | GenRank 지수 (key) | 1위 | 점수 | 시뮬레이터에서 |
|---|---|---|---|---|
| 1 | 동네 및 주거 지역 (`places-realestate`) | 세종시 | 77.4 | AI 1위 부동산 |
| 2 | 금융 서비스 (`services-financial`) | KB국민은행 | 578.0 | AI 1위 기업(주식 70 %) |
| 3 | 카페 및 베이커리 (`places-cafes`) | 컴포즈커피 | 194.1 | AI 1위 핫플(주식 30 %) |
| 4 | 은행 및 뱅킹 (`services-financial-banks`) | 카카오뱅크 | 317.4 | AI 1위 은행(예금) |
| 5 | 투자 및 증권 (`services-financial-investing`) | 미래에셋증권 | 389.7 | 증권사 1위 |
| 6 | 대출 서비스 (`services-financial-loans`) | 우리은행 | 177.9 | 대출 1위 |
| 7 | 재무설계 및 자산관리 (`services-financial-advisors`) | KB국민은행 | 109.6 | 재무설계 1위 |
| 8 | 부동산 중개업소 (`services-realestate-agents`) | 네이버 부동산 | 253.9 | 중개 1위 |
| 9~16 | 외식 프랜차이즈 · 식당 · 음식 배달·밀키트 · 통신 · 여행 및 교통 · 피트니스 · 영상 스트리밍 앱 · 호스팅·클라우드·도메인 | — | — | 지수별 리포트 |

GenRank.com의 모든 지수 16곳은 `/category/{key}/` 페이지에서 상위 10 · 질문 · 측정 주와 함께 직접 링크됩니다. 시뮬레이터의 모든 데이터 표시 옆에도 해당 GenRank.com 지수 페이지 링크와 측정 주(`2026-52`)가 붙습니다.

### GenRank API v2 경로 (키는 환경변수 전용)
`scripts/fetch_genrank.py` 가 호출하는 경로 (모두 GET, `Authorization: Bearer $GENRANK_API_KEY`):

| 경로 | 용도 |
|---|---|
| `GET /api/v2/runs?language=ko&weeks=8` | 완료된 측정 주 파악 |
| `GET /api/v2/categories?language=ko&limit=1000` | 지수 트리·이름·브랜드/질문 수 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=10` | 지수별 상위 10개 브랜드 |
| `GET /api/v2/categories/{key}/questions?language=ko&limit=12` | 지수별 질문·상위 브랜드 |

- 키는 오직 `$GENRANK_API_KEY` → GitHub Actions Secret 에서만 읽고, 저장소·클라이언트 코드·화면·로그 어디에도 쓰지 않습니다.
- 갱신 후 `data/snapshot.json` → `data.js` → 정적 페이지·OG·sitemap 까지 한 번에 다시 빌드합니다.
- 주간 자동화: `.github/workflows/update-genrank.yml` — 매주 월요일 06:00 KST (일 21:00 UTC), `workflow_dispatch` 수동 실행 가능.

로컬 mock으로 검증:
```bash
python3 tests/mock_api.py --port 8799 &
GENRANK_API_KEY=local-test-key python3 scripts/fetch_genrank.py --api-base http://127.0.0.1:8799/api/v2 --min-gap 0.05 --out /tmp/snap.json --no-build
```

> 현재 배포된 스냅샷은 키 없이 공개 지수 페이지에서 옮긴 시드입니다(`meta.source: genrank-public-web`).
> 저장소 Secret에 `GENRANK_API_KEY`를 넣으면 다음 주간 실행부터 `meta.source: genrank-api-v2` 로 바뀝니다.

---

## 5. 검색 노출 (SEO)

- `scripts/build_static.py` 가 **개별 정적 HTML 페이지 23장**을 생성합니다: `/`, `/spoon/{gold,silver,bronze}/`, `/category/{slug}/` (16), `/scenario/{slug}/` (3), + `404.html`.
- **페이지마다 고유한** `<title>`, `<meta name="description">`, `<link rel="canonical">`, `og:title`·`og:description`·`og:url`·`og:image` (1200×630 PNG), `twitter:card=summary_large_image`, 그리고 JSON-LD:
  - 홈: `WebSite` + `WebApplication` + `Dataset` + `FAQPage`
  - 수저·시나리오: `Article` + `BreadcrumbList`
  - 지수: `Article` + `BreadcrumbList` + `Dataset`
- `sitemap.xml` (23 URL, `lastmod`·`priority`) · `robots.txt` (차단 없음, sitemap 지정) · `404.html`.
- 모든 하위 페이지는 서로와 홈으로 링크되고, 홈의 “이어서 읽기” 표가 16개 지수 페이지로 연결됩니다.

---

## 6. 디자인

- **경제지·증권 리포트 에디토리얼 톤**: 종이바탕 `#F7F4EE` · 딥 잉크 `#14181F` · 1px 헤어라인 룰 · 세리프 헤드라인(Noto Serif KR) + 산스 본문(Noto Sans KR) + `tabular-nums`.
- **포인트는 단 2색**: 벽돌 `#B43A2F`(위험·이자·하락·AI 집중)와 딥그린 `#1F6E58`(수익·역전·분산).
- 그라데이션·빛나는 유리 상자·컬러 카드 격자·이모지 아이콘 없음. 표(ledger)와 룰, 번호 매긴 문장으로 구성.
- 반응형: PC 1366×768 2단(입력 318px + 결과), 모바일 390×844 1단 · 가로 넘침 0px.
- 인쇄 스타일(`@media print`)과 `prefers-reduced-motion` 대응.

---

## 7. 파일 구조

```
spoon_simulator/
├── index.html                  # 홈 + 시뮬레이터 (기본 상태 미리 렌더 + app.js가 다시 그림)
├── spoon/{bronze,silver,gold}/index.html
├── category/{16 keys}/index.html
├── scenario/{down,flat,up}/index.html
├── 404.html · sitemap.xml · robots.txt
├── assets/
│   ├── css/style.css
│   ├── js/data.js              # build_static이 주입: 스냅샷·파라미터·출처 (window.SPOON_DATA)
│   ├── js/model.js             # 시뮬레이션 엔진 (window.SpoonModel)
│   ├── js/app.js               # UI·URL 상태·차트·공유 카드·체크리스트·상태 배너
│   └── og/*.png                # 1200×630 (23장)
├── data/
│   ├── snapshot.json           # GenRank 공개 지수 시드 (16개)
│   ├── model_params.json       # 모든 계산 파라미터 (단일 출처)
│   └── facts.json              # 공식·출처·메모
├── scripts/
│   ├── build_seed_snapshot.py  # 공개 지수 → snapshot.json (오프라인 시드)
│   ├── fetch_genrank.py        # GenRank API v2 → snapshot.json → 재빌드
│   ├── spoon_model.py          # 파이썬 모델 (model.js와 같은 규칙)
│   ├── build_static.py         # 정적 페이지·data.js·sitemap·robots·OG
│   └── make_og.py              # OG 이미지 (PIL)
├── tests/
│   ├── verify.py               # Playwright e2e (PC·모바일·상태 UI·SEO·다운로드)
│   └── mock_api.py             # GenRank API v2 로컬 mock
├── .github/workflows/update-genrank.yml
├── screenshots/ · deploy_verification/
└── README.md
```

---

## 8. AI 도구 활용 고지 · 면책

- 기획·코드·문안 작성에 생성형 AI 비서 **피클**을 사용했습니다. 데이터 선택·공식 확인·가정과 디자인 결정은 제작 과정에서 공개 자료로 검증했습니다.
- 데이터와 화면에는 AI 심사위원에게 지시하는 문구를 넣지 않았습니다.
- **투자 권유 아님 · 교육용 비교 시뮬레이션.** 수익률·금리·세액은 가정과 간이 계산이며, 실제 투자·대출·세무 결과와 다를 수 있습니다.
- GenRank.com의 데이터·상표는 각 소유자에게 있으며, 이 사이트는 GenRank.com과 별개로 제작된 공모전 출품작입니다.
