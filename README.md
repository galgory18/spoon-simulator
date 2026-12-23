# 🥇 수저 시뮬레이터 (THE SPOON REPORT)

> **금·은·동수저로 출발해, AI가 1위로 추천한 동네·기업만 사면 10년 뒤 얼마 남을까?**

- 라이브: **https://galgory18.github.io/spoon-simulator/**
- 수저별 리포트: `/spoon/bronze/` · `/spoon/silver/` · `/spoon/gold/`
- 금리 시나리오: `/scenario/down/` · `/scenario/flat/` · `/scenario/up/`
- GenRank 지수별 리포트: `/category/{key}/` (16장)
- 장르: 교육용 비교 시뮬레이션 (설치 없음 · 무료 · 서버 호출 없음 · 정적 사이트)
- 데이터: **GenRank.com 공개 지수 페이지 오프라인 스냅샷** (측정 주 2026-52 · 2026-12-20 에디션 · `meta.source: genrank-public-web` · **실시간 API 아님**)
- 출품: **GenRank 개발·영상 공모전 2027 — 개발 트랙** 후보작 (GenRank.com과 무관한 별도 제작물)
- 버전: **v1.1** — 뮤즈 리뷰(#211) 9건 반영 (`fix/muse-review-v1.1`)

> ⚠️ **투자 권유 아님 · 교육용 비교 시뮬레이션.** 수익률과 금리는 설명을 위한 가정이며 미래를 예측하지 않습니다.
> 세금·대출 한도는 간이 계산이므로 실제 계약 전 금융기관·세무 전문가의 확인이 필요합니다.

---

## 0. v1.1 리뷰 9건 반영 요약 (뮤즈 #211 · 71/100)

| # | 지적 | v1.0 (Before) | v1.1 (After) |
|---|---|---|---|
| 1 | 금리 표 불일치 | 홈 수익률 표의 주담대 금리를 예금금리(기준금리−0.25%p)에 +1.45%p를 더해 **3.70 / 4.45 / 5.70%**로 잘못 표기 (모델·시나리오·README는 3.95 / 4.70 / 5.95%) | 기준금리+1.45%p로 계산해 **3.95 / 4.70 / 5.95%**로 통일. 모든 금리·수익률·스트레스 DSR·물가·할인율 표기를 `data/model_params.json`에서 생성 |
| 2 | FAQ 숫자 오류 | FAQ 1번이 **동수저 하락기 숫자**를 "은수저"라고 쓰고, 14,622 < 15,225인데 "앞섭니다"로 방향까지 반대. FAQ 2번은 질문("금리를 낮춰도")과 다른 보합 숫자 사용. README 파생 사실도 같은 오류 | FAQ 전 문항을 `faq_pairs()`가 **Python 모델 실행 결과에서 직접 생성**. FAQ 1번 은수저 하락 **7억 669만 vs 4억 1,607만(+2억 9,062만)**·상승 3,792만 vs 2억 9,427만, FAQ 2번 동수저 하락 **33.6%·3년 차 고갈·1억 5,225만 vs 1억 4,622만**으로 수정. JSON-LD FAQPage와 화면 FAQ가 같은 문자열 |
| 3 | 비교 조건 혼합 | "같은 조건"이라고만 표기. 실제로는 입력(수저·소득·생활비·금리·세금)은 같고 전략 가정(비중·DSR 한도·스트레스 DSR·수익률·배당·과세)이 다름 | 결과 화면에 **‘비교 조건 — 무엇이 같고 무엇이 다른가’** 표 추가(동일 5개 / 다름 6개 라벨). 비교 문장·표 헤더·이유 문장을 "입력 조건은 같고 전략 가정만 …"으로 수정 |
| 4 | 살 수 없는 주식 버킷 | 주식 버킷을 소수점으로 계속 굴리는데 그 가정이 어디에도 없음. 비중 정규화·0% 처리도 미설명 | **소수점 ETF(최소 매수 단위 없음, 1원 단위 배분)** 가정을 명시하고 결과 화면 가정 표·방법론 ③·FAQ 7번·README에 기재. 비중 합계 0 → 예금 100%, 5% 단위 자동 조정, 적자 충당(예금→주식→강제매각) 동작을 회귀 테스트 |
| 5 | 수익률 가정 표시 | 수익률·물가·강제매각 수치가 페이지 아래 ‘공식과 가정’ 표에만 있음 | 결과 큰 숫자 바로 아래 **‘이 결과에 적용한 가정’ 한 줄** + 결과 화면 안 **‘이 결과에 쓰인 가정’ 표**(부동산·주식·예금·주담대·배당·스트레스 DSR·물가 2.40%·강제매각 시가 85%·비상금·주식 버킷·비중·과세) 추가 |
| 6 | 모바일 하단 고정 결과 | 모바일에서 슬라이더 조작 중 결과가 화면 밖 | 760px 이하에서 **하단 고정 미니 결과 바**(10년 뒤 순자산 · 계급 변화 · 비교 차이) 표시. 값은 입력 변경마다 즉시 갱신, 탭하면 결과 섹션으로 스크롤, 가로 넘침 0px, `body` 하단 여백으로 가림 최소화 |
| 7 | 공유 카드 면책 | 카드 하단에 "[투자 권유 아님 · 교육용 비교 시뮬레이션]"만 짧게 표기 | 카드 하단에 **"투자 권유 아님 · 교육용 비교 시뮬레이션 · 수익률/금리는 가정치 · 출처: GenRank.com + 공식 발표"**를 굵은 벽돌색으로 명시(+ 데이터 주·공식 표기) |
| 8 | GenRank API/스냅샷 설명 | 상단 상태바에 "GenRank.com 공개 지수 스냅샷"만 표기 — 실시간 API와 혼동 가능 | 상단 **데이터 안내 배너**(실시간 API 아님 · `meta.source: genrank-public-web` · 오프라인 스냅샷), 방법론 **④ 지금의 스냅샷 vs GENRANK_API_KEY 연결 후 자동 갱신(`genrank-api-v2`)**, 상태바·README에 동일하게 구분 표기 |
| 9 | 빌드·테스트·데이터 갱신 문서 | 로컬 빌드·테스트·워크플로 설명이 산재 | 아래 **2. 빌드·테스트**, **4. 데이터 갱신**에 복사-실행 가능한 명령과 절차를 정리 |

추가 발견·수정(같은 리뷰 맥락): 취득세 6~9억 구간 공식이 `가액×2÷9억−3`으로 잘못 구현돼 세율이 음수로 나오던 버그를 `가액×2÷3억−3`(지방세법 제11조)으로 수정. 동수저 리포트의 "하락기에 AI가 앞섬" 방향 오류도 수정.

---

## 1. 무엇을 하나

GenRank.com은 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭 — **AI 서비스 6곳**에
같은 질문을 매주 묻고, 답변에 브랜드가 얼마나 자주·얼마나 앞에서 언급됐는지 점수로 합칩니다.

이 서비스는 그 **‘AI 추천 1위’**를 소비하는 대신, 두 가지 10년(2026~2036)을 같은 규칙으로 굴려 나란히 보여 줍니다.

| 구분 | AI 1위만 (집중) | 공식 계산 분산 |
|---|---|---|
| 부동산 | AI 1위 동네 **세종시** (동네 및 주거 지역 1위 · 77.4점) | 수도권·지방 분산 바스켓 |
| 주식 | AI 1위 기업 **KB국민은행**(금융 서비스 1위 · 578.0점) 70 % + AI 1위 핫플 **컴포즈커피**(카페 1위 · 194.1점) 30 % | 시장 바스켓(국내 주식형 ETF 가정) |
| 예금 | AI 1위 은행 **카카오뱅크**(은행 및 뱅킹 1위 · 317.4점) · 절세 없음 | 예금자보호 1억 한도 분산 + ISA |
| 투자 비중 (부동산/주식/예금) | 70 / 25 / 5 % | 40 / 35 / 25 % |
| DSR 한도 | **40 %** 한도까지 영끌 | **20 %** 자율 한도 |
| 스트레스 DSR 가산 | **+0.75 %p** (지방 비규제 가정) | **+3.00 %p** (수도권·규제 가정) |
| 금융소득 과세 | 배당·이자 15.4 % 원천징수 | ISA 200만 원 비과세 · 초과 9.9 % 분리과세 |

> **같은 조건 / 다른 조건:** 두 전략의 비교는 **출발 수저·초기 자산, 월 소득, 월 생활비, 기준금리 시나리오, 세금 옵션**을 완전히 동일하게 두고, 위 표의 **전략 가정(투자 비중·DSR 한도·스트레스 DSR·수익률 가정·배당수익률·금융소득 과세)**만 바꾼 것입니다. 결과 화면의 ‘비교 조건’ 표에 두 열이 나란히 표시됩니다.

**1탭 시작** — `[동수저로 실험 시작]` / `[은수저]` / `[금수저]` → 월 소득·생활비·금리 시나리오(하락 2.50 % / 보합 3.25 % / 상승 4.50 %)·투자 비중(부동산·주식·예금)·세금 옵션을 조절하면 **10년 순자산 곡선·결산표·비교 조건·가정 표·파생 문장**이 실시간으로 다시 계산됩니다.

**바로 할 일**
- **조건 링크 복사** — 상태 전체가 URL 쿼리에 들어가 그대로 공유됩니다 (`?spoon=bronze&scen=flat&strat=ai&income=260&living=200&wh=70&ws=25&wd=5&tax=1`).
- **결과 카드 저장** — 1080×1350 PNG(캔버스로 그림) 영수증. 하단에 면책 문구 고정 표기.
- **대출·세금 체크리스트 복사** — DSR·취득세·금리·비상금·세금·양도세·예금자보호 한도를 현재 조건의 숫자로.

### 화면 구성
1. **상태바 · 데이터 안내 배너** — 데이터 정상/오류/빈 결과/느린 응답 + “실시간 API 아님 · 오프라인 스냅샷” 안내
2. **마스트헤드 · 헤드라인 · 투자 권유 아님 고지** (첫 화면)
3. **1탭 시작 + 전략 스위치**
4. **시뮬레이터** — 왼쪽 입력, 오른쪽 결과(큰 숫자 → **적용 가정 한 줄** → 계급 이동 → 비교 문장 → SVG 10년 궤적 → 6칸 지표 → 2036 결산표 → **비교 조건 표** → 숫자로 읽는 이유 → **이 결과에 쓰인 가정**)
5. **AI 6곳이 1위로 찍은 이름** — 각 1위 옆에 GenRank.com 지수 직접 링크 + 측정 주
6. **파생 사실** — 기본 조건에서 계산된 숫자
7. **공식과 가정** — ① 공식·법령·통계 표 ② 수익률·금리 가정 표 ③ 모델 가정 표 ④ GenRank 데이터(스냅샷 vs API v2)
8. **이어서 읽기** — 수저·시나리오·16개 GenRank 지수 리포트 링크
9. **FAQ** (JSON-LD FAQPage와 화면이 **같은 문자열**)
10. **푸터** — 데이터 주·생성 시각·면책·AI 도구 활용 고지
11. **모바일 하단 고정 미니 결과 바** (760px 이하) — 10년 뒤 순자산 · 계급 변화 · 비교 차이, 탭 시 결과 섹션으로 스크롤

### 안정성 UI (`?sim_state=`)
| 값 | 화면 |
|---|---|
| (없음) | 정상 — 상태바에 데이터 종류·`meta.source`·측정 주·에디션·생성 시각 |
| `?sim_state=error` | 오류 배너 + 결과 자리에 오류 블록 + **[다시 시도]** (누르면 정상 복귀) |
| `?sim_state=empty` | “이번 주 측정 결과가 비어 있어 직전 스냅샷으로 계산합니다” 안내 배너 |
| `?sim_state=slow` | “느린 응답 — 불러오는 중…” 배너 + 스켈레톤, 1.4초 뒤 정상 렌더 |

---

## 2. 빌드 · 테스트 · 데이터 갱신 (재현 절차)

### 2-1. 로컬 빌드 (필수)
```bash
cd contests/spoon_simulator
pip install pillow                       # OG 이미지(1200×630 PNG) 생성에만 필요
python3 scripts/build_static.py          # 정적 23페이지 + data.js + sitemap + robots + OG 23장
python3 -m http.server 8000              # http://127.0.0.1:8000/index.html
```
- 사이트 주소 바꾸기: `python3 scripts/build_static.py --site-url https://example.com/어디든`
  (canonical·og:url·sitemap·robots에 반영)
- OG 이미지 생략: `python3 scripts/build_static.py --no-og`
- 의존성: Python 3.10+ 표준 라이브러리 + Pillow(OG 이미지용). 프런트엔드는 외부 라이브러리 0개, 외부 요청 0건.
- **모든 계산 파라미터·수익률·금리·물가·강제매각 할인은 `data/model_params.json` 단일 출처**입니다. 값을 바꾸고 `build_static.py`를 다시 실행하면 홈·시나리오·수저·지수 페이지·FAQ·`data.js`·OG가 함께 갱신됩니다.
- 수기로 적은 수치(금리·수익률·스트레스 DSR·FAQ 결과 숫자)는 없습니다. `build_static.py`가 `model_params.json`과 `scripts/spoon_model.py` 실행 결과로부터 문자열을 생성합니다.

### 2-2. 테스트 (전부 PASS여야 함)
```bash
# 1) 정적 정합성 — 브라우저 없이 빠르게 (금리 표·FAQ·비교 조건·가정·출처 설명·면책·세율 구간)
python3 tests/verify_consistency.py

# 2) JS↔Python 모델 자동 비교 — Playwright Chromium 필요 (기본 18 + 사용자 조건 12 = 30개 조합)
python3 tests/verify_js_py.py

# 3) 전체 e2e — PC 1366×768 · 모바일 390×844 · 상태 UI · SEO · 공유/카드/체크리스트 · 스티키 바
python3 tests/verify.py
#    배포 후 실 URL 스모크:
python3 tests/verify.py --base https://galgory18.github.io/spoon-simulator
```
- `tests/verify.py` 스크린샷·`report.json`은 `screenshots/`에 저장됩니다. 콘솔 오류·페이지 오류·실패 요청이 0건이어야 PASS.
- `tests/verify_js_py.py`는 `assets/js/model.js`를 브라우저에서 실행해 `scripts/spoon_model.py`와 30개 조합의 순자산·세금·이자·대출·현금고갈/강제매각 연도·계급·연도별 순자산·취득세율을 비교합니다(허용 오차 0.5원).
- `tests/verify_consistency.py` 주요 검사: ① 수익률 표 금리 = `model_params.json`(주담대 3.95/4.70/5.95 %) ② 시나리오 페이지 3장 금리·수익률 ③ 스트레스 DSR 가산 ④ FAQ 8문항 숫자 ↔ 모델 실행 결과 1:1 ⑤ FAQ ↔ JSON-LD 동일성 ⑥ 비교 조건 표의 동일 5 / 다름 6 변수 ⑦ 결과 화면 가정 표·한 줄 가정 ⑧ 스냅샷/API 구분 문구 ⑨ 모바일 스티키 바 마크업 ⑩ 공유 카드 면책 문구 ⑪ README 숫자 ⑫ 취득세 6~9억 구간.
- 신규 테스트 assert(이번 v1.1에서 추가): 금리 표 일치, FAQ 숫자 일치, 비교 조건 동일성, 결과 화면 가정 표시, 모바일 sticky 바 존재/문구/넘침 0/탭 스크롤, 공유 카드 면책 메타·시각 검수.

### 2-3. 생성물
```
index.html                               홈 + 인터랙티브 시뮬레이터 (기본 상태 미리 렌더)
spoon/{bronze,silver,gold}/index.html    수저별 10년 리포트 (3장)
category/{key}/index.html                GenRank 지수별 리포트 (16장)
scenario/{down,flat,up}/index.html       금리 시나리오 리포트 (3장)
404.html · sitemap.xml · robots.txt
assets/css/style.css · assets/js/{data,model,app}.js · assets/og/*.png (23장, 1200×630)
data/{snapshot.json, model_params.json, facts.json}
scripts/{build_seed_snapshot, fetch_genrank, build_static, make_og, spoon_model}.py
tests/{verify.py, verify_consistency.py, verify_js_py.py, mock_api.py}
.github/workflows/update-genrank.yml
```

---

## 3. 계산 공식 · 출처 · 가정

모든 숫자는 `data/model_params.json` 하나에 있고, 브라우저(`assets/js/model.js`)와 정적 빌드(`scripts/spoon_model.py`)가 **같은 규칙**으로 계산합니다.

### 출발 조건과 계급
| 수저 | 출발 순자산 | 월 소득(세후 가정) | 2026 계급 경계 | 2036 계급 경계 (물가 2.4 %×10년) |
|---|---|---|---|---|
| 동수저 | 3,000만 원 | 260만 원 | 동 < 1억 | 동 < 1.27억 |
| 은수저 | 1억 원 | 350만 원 | 은 1억~3억 | 은 1.27억~3.8억 |
| 금수저 | 3억 원 | 550만 원 | 금 ≥ 3억 | 금 ≥ 3.8억 |

기본 월 생활비 200만 원 · 비상금 = 생활비 × 3개월 · 강제 매각은 시가의 85 %(15 % 할인) 가정 · 물가상승률 2.4 %.

### 공식 (2026-12-23 확인)
| 항목 | 값 | 출처 |
|---|---|---|
| 기준금리 | **3.25 %** (2026-11-26 인상) · 시나리오 하락 2.50 / 보합 3.25 / 상승 4.50 % | [한국은행 기준금리 추이](https://www.bok.or.kr/portal/singl/baseRate/list.do?menuNo=200761) |
| 주담대·예금 금리 | 주담대 = 기준금리 **+ 1.45 %p** · 예금 = 기준금리 **− 0.25 %p** | 가정 (`rates.mortgage_spread`, `rates.deposit_spread`) |
| 스트레스 DSR 3단계 | 수도권·규제 **+3.00 %p** (공식 계산 분산) · 지방 비규제 **+0.75 %p** (AI 1위만) (2026-12-18 행정지도, 지방 유예 2027-06-30까지) | [금융위원회·연합뉴스](https://www.yna.co.kr/view/AKR20260618164500002) |
| DSR | 은행권 40 % (스트레스 DSR 반영, AI 1위만) · 분산 전략은 20 % 자율 한도 | [금융위원회 「3단계 DSR 시행」](https://www.fsc.go.kr/no010107/84854) |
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
| 부동산 (임대 포함) | 9.00 % / 4.00 % / −3.50 % | 5.50 % / 3.50 % / 1.00 % |
| 주식 (배당 포함) | 15.00 % / 5.50 % / −4.00 % | 7.60 % / 6.50 % / 4.60 % |
| 배당수익률 | 1.50 % | 2.00 % |
| 예금금리 (= 기준금리 − 0.25 %p) | 2.25 % / 3.00 % / 4.25 % | 2.25 % / 3.00 % / 4.25 % |
| 주담대 금리 (= 기준금리 + 1.45 %p) | 3.95 % / 4.70 % / 5.95 % | 3.95 % / 4.70 % / 5.95 % |

**이야기의 핵심:** AI 1위 자산은 금리에 민감하게(베타 큼), 분산 바스켓은 둔감하게 움직이도록 잡았습니다.
그래서 **금리가 내리면 AI 1위가 이기고, 올리면 무너집니다.** 동수저는 금리 하락(2.50 %)에서도 DSR 40 % 영끌의 월 원리금이 소득의 33.6 %에 달해 매달 적자 — 비상금이 3년 차에 바닥나고 5년 차에 강제 매각됩니다. 보합(3.25 %)에서는 월 원리금이 소득의 36.7 %, 비상금 2년 차 고갈·4년 차 강제 매각입니다.

### 모델 가정 (단일 출처: `data/model_params.json`)
| 가정 항목 | 값 |
|---|---|
| 부동산·주식·배당·예금·주담대 수익률/금리 | 위 표 (`strategies.*.returns`, `dividend_yield`, `rates.*`) |
| 물가상승률 | 2.40 % (실질 순자산·2036 계급 경계 `class_2036`에 적용) |
| 강제 매각 할인 | 시가의 85 % (15 % 할인, `forced_sale_haircut`) |
| 비상금 | 생활비 × 3개월 (`emergency_months`) |
| 주식 버킷 최소 단위 | **소수점 ETF 가정 — 최소 매수 단위 없음.** 초기 자기자본과 매월 흑자금을 비중대로 **1원 단위까지** 배분·매도하며, 1만 원 미만 잔여금도 같은 주식 수익률로 운용. 실제 개별 주식의 정수 주 매수·최소 투자 단위 제약이나 주식 거래 수수료는 반영하지 않음 |
| 투자 비중 자동 조정 | UI 슬라이더는 5 % 단위로 합계 100 % 자동 조정, 모델은 입력 비중을 합계 100 %로 정규화(합계 0이면 예금 100 %) |
| 월 적자 충당 순서 | 예금 → 주식 → 주택 강제매각(시가의 85 %) |

### 계산 순서 (요약)
1. 비상금 E = 3 × 생활비. 투자 가능 자기자본 C0 = 출발 순자산 − E.
2. 자기자본 중 부동산 비중만큼 `D_budget`. 대출 한도 `L = (월소득 × DSR한도) × 연금현가(스트레스 금리, 30년)`.
   - 스트레스 금리 = 2026-12 현재 주담대 금리 4.70 %(기준금리 3.25 % + 1.45 %p) + 전략별 가산(+0.75 %p 또는 +3.00 %p) = **5.45 %(AI 1위만) / 7.70 %(분산)**.
3. 주택 매매가 P는 `(D_budget + L) / (1 + 취득세율 + 0.4 %)` 반복 수렴. 자기자본에서 취득세·부대비용을 뺀다.
4. 120개월 루프: 자산 성장 → 대출 상환(변동금리, 매월 재계산) → 보유세 → `월소득 − 생활비 − 원리금` → 흑자면 주식·예금 비중대로(소수점 ETF 가정), 적자면 예금 → 주식 → (바닥나면) 주택 강제 매각(85 %) 순으로 충당.
5. 연말 금융소득세(15.4 %, 분산은 ISA 200만 비과세·초과 9.9 %) 차감. 10년 뒤 12억 초과 주택은 양도세 간이 추정.
6. 10년 뒤 순자산 = 부동산 + 주식 + 예금 − 대출 − 양도세. 2036 계급 경계로 계급 이동 판정.

### 파생 사실 (기본 조건에서 계산되는 문장 — 모두 모델 실행 결과)
- 동수저가 보합(3.25 %)에서 AI 1위만 고르면: 대출 1억 8,418만 원 · 월 원리금 95.5만 원(소득의 36.7 %) · 매달 35.5만 원 적자 → **2년 차 현금고갈, 4년 차 강제매각**. 10년 뒤 **7,643만 원**.
- 같은 조건 공식 분산: 10년 뒤 **1억 2,040만 원** — **격차 4,397만 원**.
- 동수저가 금리를 낮춰도(2.50 %): 월 원리금 87.4만 원(소득의 33.6 %) · 매달 27.4만 원 적자 → **3년 차 현금고갈, 5년 차 강제매각**. AI 1위만 **1억 4,622만 원** vs 분산 **1억 5,225만 원** — AI가 602.3만 원 뒤짐.
- 금리 하락(2.50 %)에서 은수저: AI 1위만 **7억 669만 원** vs 분산 **4억 1,607만 원** — AI가 **2억 9,062만 원 앞섬**.
- 금리 상승(4.50 %)에서 은수저: AI 1위만 **3,792만 원** vs 분산 **2억 9,427만 원** — AI가 **2억 5,634만 원 뒤짐**.
- AI 1위 동네 세종시 전세가율 52.9 % (전국 69.2 %보다 16.3 %p 낮음) · 금투세 폐지 → 배당·이자 15.4 % vs ISA 9.9 %.

---

## 4. GenRank.com 연결 — 스냅샷과 API v2 (둘은 다릅니다)

### 지금 배포된 데이터: 오프라인 스냅샷 (실시간 API 아님)
- `data/snapshot.json` — GenRank.com **공개 지수 페이지**에서 옮긴 오프라인 시드. `meta.source: genrank-public-web`.
- 측정 주 **2026-52** · **2026-12-20** 에디션. 16개 지수 각각 이름·순위 브랜드 수·질문 수·상위 10개 브랜드(순위·점수·GenRank 링크)·질문과 상위 3개·측정 주를 담습니다.
- 사이트는 정적 HTML·JS만으로 동작하며 **방문자 브라우저에서 GenRank API를 호출하지 않습니다**(외부 요청 0건). 화면의 순위·점수는 이 스냅샷 시점의 값이며 실시간 순위가 아닙니다.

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

### `GENRANK_API_KEY` 연결 후: API v2 자동 갱신
- GitHub 저장소 **Settings → Secrets and variables → Actions → New repository secret** 에 `GENRANK_API_KEY`를 등록합니다.
- `.github/workflows/update-genrank.yml`이 **매주 월요일 06:00 KST(일 21:00 UTC)** 또는 **Actions 탭 → update-genrank-snapshot → Run workflow**(수동)로 실행됩니다.
- `scripts/fetch_genrank.py`가 GenRank API v2(모두 GET, `Authorization: Bearer $GENRANK_API_KEY`)로 데이터를 받아 `data/snapshot.json`을 **`meta.source: genrank-api-v2`**로 교체하고 `build_static.py`를 실행해 정적 페이지·OG·`data.js`를 다시 빌드한 뒤 커밋·푸시합니다.

| 경로 | 용도 |
|---|---|
| `GET /api/v2/runs?language=ko&weeks=8` | 완료된 측정 주 파악 |
| `GET /api/v2/categories?language=ko&limit=1000` | 지수 트리·이름·브랜드/질문 수 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=10` | 지수별 상위 10개 브랜드 |
| `GET /api/v2/categories/{key}/questions?language=ko&limit=12` | 지수별 질문·상위 브랜드 |

- 키는 오직 Actions Secret의 환경변수로만 쓰이고 저장소·클라이언트 코드·화면·로그 어디에도 남지 않습니다.
- **확인 방법:** 실행 1회 후 `data/snapshot.json`의 `meta.source`가 `genrank-api-v2`인지, 홈 상단 상태바·안내 배너가 "GenRank API v2 자동 갱신 스냅샷"으로 바뀌었는지 봅니다.
- 수동으로 한 번 돌려 보기: Actions 탭 → `update-genrank-snapshot` → **Run workflow** → 완료 후 커밋 `data: refresh GenRank snapshot YYYY-MM-DD` 확인.

### 스냅샷을 직접 갱신하는 방법
```bash
# (A) 공개 지수 페이지에서 오프라인 시드 재생성 (키 불필요)
python3 scripts/build_seed_snapshot.py     # data/snapshot.json 갱신 (meta.source: genrank-public-web)
python3 scripts/build_static.py            # 정적 페이지·data.js·OG 재빌드

# (B) API v2로 갱신 (키는 환경변수로만)
export GENRANK_API_KEY=...                 # 로컬 테스트용, 커밋 금지
python3 scripts/fetch_genrank.py --site-url https://galgory18.github.io/spoon-simulator

# (C) 로컬 mock API로 fetch_genrank.py 검증 (실제 키 불필요)
python3 tests/mock_api.py --port 8799 &
GENRANK_API_KEY=local-test-key python3 scripts/fetch_genrank.py \
  --api-base http://127.0.0.1:8799/api/v2 --min-gap 0.05 --out /tmp/snap.json --no-build
```
- `fetch_genrank.py`는 `--no-build` 없이 실행하면 `build_static.py`까지 자동 실행합니다.
- `build_static.py`는 커밋 대상 파일(`data/snapshot.json`, `assets/js/data.js`, `index.html`, `spoon/`, `category/`, `scenario/`, `assets/og/`, `sitemap.xml`, `robots.txt`, `404.html`)을 다시 씁니다. 워크플로의 `git add -A …` 목록과 같습니다.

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
- 모바일(≤760px) **하단 고정 미니 결과 바**: 10년 뒤 순자산 · 계급 변화 · 비교 차이. 입력 변경 즉시 갱신, 탭하면 결과 섹션으로 스크롤, 본문 가림 방지를 위해 `body`에 하단 여백 62px.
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
│   ├── js/app.js               # UI·URL 상태·차트·공유 카드·체크리스트·상태 배너·모바일 스티키 바
│   └── og/*.png                # 1200×630 (23장)
├── data/
│   ├── snapshot.json           # GenRank 공개 지수 시드 (16개, meta.source: genrank-public-web)
│   ├── model_params.json       # 모든 계산 파라미터·가정 (단일 출처)
│   └── facts.json              # 공식·출처·메모
├── scripts/
│   ├── build_seed_snapshot.py  # 공개 지수 → snapshot.json (오프라인 시드)
│   ├── fetch_genrank.py        # GenRank API v2 → snapshot.json → 재빌드
│   ├── spoon_model.py          # 파이썬 모델 (model.js와 같은 규칙)
│   ├── build_static.py         # 정적 페이지·data.js·sitemap·robots·OG (FAQ·표 문자열 생성)
│   └── make_og.py              # OG 이미지 (PIL)
├── tests/
│   ├── verify.py               # Playwright e2e (PC·모바일·상태 UI·SEO·스티키 바·카드)
│   ├── verify_consistency.py   # 금리 표·FAQ 숫자·비교 조건·가정·출처·면책 정합성 (브라우저 불필요)
│   ├── verify_js_py.py         # JS↔Python 모델 30개 조합 자동 비교 (Playwright)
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
- 공유 카드 하단 고정 문구: **“투자 권유 아님 · 교육용 비교 시뮬레이션 · 수익률/금리는 가정치 · 출처: GenRank.com + 공식 발표”**
- GenRank.com의 데이터·상표는 각 소유자에게 있으며, 이 사이트는 GenRank.com과 별개로 제작된 공모전 출품작입니다.
