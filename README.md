# py-report-automation

매출 CSV/JSON을 읽어 집계하고, 이상한 날을 찾아 Markdown·HTML 리포트를 만드는 Python CLI입니다.

## 문제

매주 엑셀을 열어 피벗을 다시 돌리고 숫자를 손으로 옮겨 적는 작업을 줄이기 위해 만들었습니다.
POS나 온라인몰 관리자 화면에서 내려받은 파일을 그대로 넣으면 핵심 지표, 매장별·카테고리별 실적,
상위 상품, 요일별 평균과 이상 징후를 한 번에 정리합니다.

## 동작

- Python 3.9 이상 표준 라이브러리만 사용합니다. pandas 같은 외부 의존성은 없습니다.
- 출력은 터미널 요약, Markdown, 단독 HTML(외부 CSS·JS 없이 인라인 SVG 차트) 세 가지입니다.
- 이상치 탐지는 요일별 중간값을 기준선으로 한 robust z-score(MAD 기반)와
  행 단위 검사(반품·중복·0원 단가 등)를 함께 사용합니다.
- 읽지 못한 행은 줄 번호와 이유를 남기고 리포트에 표시합니다.

> 데모 데이터입니다. 카페 2개 지점·91일치 데이터는 가상이며, 이상치 탐지 결과를 확인할 수 있도록
> 오류·급등·급락을 일부러 넣었습니다.

## 미리보기

![매출 리포트 HTML](docs/preview.jpg)

- HTML 리포트 데모: https://eunbino.github.io/py-report-automation/
- Markdown 예시: [`docs/report.md`](docs/report.md)

## 실행

```bash
git clone https://github.com/eunbino/py-report-automation.git
cd py-report-automation

python3 -m reportkit summary          # 핵심 지표를 터미널에
python3 -m reportkit anomalies        # 이상 징후 목록
python3 -m reportkit report --out report.html   # 확장자에 따라 HTML/Markdown 자동 선택
```

`summary` 출력 예시:

```
매출 리포트 요약 · 2026-09-01 ~ 2026-11-30 (91일)
데이터: data/sales_2026.csv · 판매 1,296행 · 오류 1행

  총매출      15,556,100원
  판매 건수    1,296건
  판매 수량    2,306개
  객단가      12,003원
  전·후반 변화  -4.6%

  매장별
    강남점            8,970,500원   57.7%
    홍대점            6,585,600원   42.3%

  요일별 평균
    월 155,031원 · 화 137,777원 · 수 148,023원 · 목 134,592원 · 금 170,783원 · 토 257,115원 · 일 206,438원
```

`anomalies` 출력 예시:

```
이상 징후 8건 · 2026-09-01 ~ 2026-11-30

  !! [높음] 읽지 못한 행
     1건의 행을 건너뛰었습니다. 첫 사례: 수량 값이 비어 있습니다. (205행)
  !! [높음] 매출 급등
     2026-10-05 매출 423,900원 — 같은 요일 중간값 131,800원의 3.2배 (이상 점수 12.5)
  !! [높음] 매출 급락
     2026-11-12 매출 35,300원 — 같은 요일 중간값 131,400원의 0.3배 (이상 점수 4.1)
  !  [보통] 단가가 0원 이하인 행 / 중복 입력 의심 행 / 매출 없는 날
  ·  [낮음] 반품·환불로 보이는 음수 수량 · 비정상적으로 큰 수량
```

## 데이터 형식

CSV(권장) 또는 JSON. 한글·영문 헤더를 모두 인정합니다.

```csv
date,store,category,product,qty,unit_price
2026-09-01,강남점,커피,아메리카노,2,4500
2026-09-01,강남점,브런치,에그베네딕트,2,13000
```

| 컬럼 | 필수 | 별칭 예시 |
| --- | --- | --- |
| `date` | 예 | 날짜, 일자, 판매일 (`2026-09-01`, `2026.09.01`, `2026/09/01`) |
| `store` | 예 | 매장, 지점 |
| `category` | | 카테고리, 분류 (없으면 `기타`) |
| `product` | 예 | 상품, 품목, 메뉴 |
| `qty` | 예 | 수량, 판매수량 (음수 = 반품) |
| `unit_price` | 예 | 단가, 판매가 (`4500`, `4,500`, `4500원`) |

매출은 `qty × unit_price`로 계산합니다.

## 리포트에 담기는 것

| 구분 | 내용 |
| --- | --- |
| 핵심 지표 | 총매출 · 판매 건수 · 판매 수량 · 객단가 · 기간 · 전·후반 매출 변화 |
| 매장별 / 카테고리별 | 매출, 비중, 판매 수량 |
| 상위 상품 | 매출 상위 5개 (`--top`으로 조정) |
| 요일별 평균 매출 | 요일별 매출 평균 |
| 이상 징후 | 급등·급락, 휴무일, 반품, 0원 단가, 중복 입력, 읽지 못한 행 |
| 데이터 품질 | 건너뛴 행의 위치와 이유 |

- Markdown: 노션·슬랙·이메일에 그대로 붙여 넣을 수 있는 형태입니다.
- HTML: 외부 CSS/JS/차트 라이브러리 없이 한 파일로 완결됩니다. 일별 매출 막대 그래프(SVG)에
  이상치 날짜가 색으로 표시됩니다.

## 이상치 탐지 방식

매출은 요일마다 다릅니다(주말이 높고 월요일이 낮음). 전체 평균과 비교하면 토요일만 계속 이상치로 잡히기 때문에:

1. 요일별 중간값을 기준선으로 잡고,
2. 기준선에서의 편차를 MAD 기반 표준편차(1.4826 × 중간 절대 편차)로 나눠 robust z-score를 계산합니다.
   `|z| ≥ 3.5`인 날을 급등/급락으로 보고합니다.
3. 평균·표준편차 대신 중간값·MAD를 쓰는 이유는, 하루의 거대한 매출이 평균을 끌어올려
   정작 찾아야 할 그날을 가리기 때문입니다.

행 단위 검사도 함께 수행합니다: 음수 수량(반품), 0원 이하 단가, 완전 중복 행,
비정상적으로 큰 수량, 기간 안의 매출 0일, 읽지 못한 행.

## CLI

| 명령 | 설명 |
| --- | --- |
| `summary` | 핵심 지표·매장별·상위 상품·요일 프로필을 터미널에 출력 |
| `anomalies` | 이상 징후 목록 (`--json`) |
| `report` | 리포트 생성 (`--out`, `--format auto\|md\|html`, `--generated-at`) |

공통 옵션: `--data` (기본 `data/sales_2026.csv`), `--top` (기본 5)

### 정기 리포트 자동화

```bash
# 매주 월요일 9시, 지난주 데이터로 HTML 리포트 생성
0 9 * * 1 cd /srv/reports && /usr/bin/python3 -m reportkit report \
  --data /srv/reports/exports/weekly.csv --out /srv/reports/out/weekly.html
```

CSV를 내려받는 단계만 자동화하면(예: POS·쇼핑몰 관리자 엑셀 내보내기) 리포트까지 사람 손이 필요 없습니다.

## 구조

```
py-report-automation/
├── reportkit/
│   ├── loader.py     # CSV/JSON 파싱, 헤더 별칭, 행 단위 오류 수집
│   ├── aggregate.py  # KPI·일별 시계열·차원별 집계·요일 프로필
│   ├── anomalies.py  # 요일 보정 robust z-score + 행 단위 검사
│   ├── render.py     # Markdown / 단독 HTML(SVG 차트)
│   └── cli.py        # argparse CLI
├── data/
│   ├── sales_2026.csv      # 1,296행 데모 데이터 (오류 1행 포함)
│   └── generate_sample.py  # 씨드 고정 재생성 스크립트
├── docs/                   # HTML 리포트 데모 (GitHub Pages)
└── tests/                  # pytest 40개
```

## 테스트

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest
```

```
40 passed
```

테스트가 확인하는 것: 날짜·숫자 형식과 한글 헤더, 깨진 행의 줄 번호 보고,
일별 시계열의 빈 날 채우기, KPI·비중·요일 프로필 계산, 요일 리듬이 이상치로 오인되지 않는지,
주입한 급등·급락·휴무일·반품·중복·0원 단가 탐지, HTML 이스케이프(XSS), CLI 종료 코드(정상 0 / 오류 2).

## 제한사항

- 매출 = 수량 × 단가로 계산합니다. 할인·부가세·결제수단별 정산은 다루지 않습니다.
- 데이터가 5일 미만이면 이상치 탐지를 건너뜁니다(기준선을 만들 수 없음).
- 대용량(수십만 행 이상)에는 pandas나 DB 집계가 더 적합합니다. 이 툴은 엑셀 한 장 규모에 맞춰져 있습니다.

## 라이선스

MIT © eunbino

---

### English summary

A dependency-free Python CLI that turns a sales CSV/JSON export into a readable report:
KPIs, per-store and per-category breakdowns, top products, a weekday profile, and anomaly
detection using a weekday-median baseline with a robust MAD-based z-score, plus row-level
checks for returns, zero prices, duplicates and unreadable rows. Output is Markdown or a
single self-contained HTML file with an inline SVG chart. 40 pytest tests cover parsing,
aggregation, detection and the CLI. The dataset and shop are fictional demo content.
