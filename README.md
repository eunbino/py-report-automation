# py-report-automation

[Korean](README.ko.md)

A Python CLI that reads a sales CSV/JSON export and turns it into a readable
report: KPIs, per-store and per-category breakdowns, top products, a weekday
profile, and anomaly detection. Output is Markdown or a single HTML file.
Standard library only — no pandas.

![Sales report HTML](docs/preview.jpg)

HTML report demo: <https://eunbino.github.io/py-report-automation/> · Markdown example: [`docs/report.md`](docs/report.md)

> Demo data: the two-café, 91-day dataset is fictional, with a few bad rows
> and spikes/drops planted so the anomaly output can be checked.

## Quick start

```bash
git clone https://github.com/eunbino/py-report-automation.git
cd py-report-automation

python3 -m reportkit summary                    # KPIs in the terminal
python3 -m reportkit anomalies                  # anomaly list
python3 -m reportkit report --out report.html   # HTML or Markdown by extension
```

After `pip install .` the `reportkit` command works the same way.

`summary` output (Korean CLI text):

```
매출 리포트 요약 · 2026-09-01 ~ 2026-11-30 (91일)
데이터: data/sales_2026.csv · 판매 1,296행 · 오류 1행

  총매출      15,556,100원
  판매 건수    1,296건
  ...
  매장별
    강남점            8,970,500원   57.7%
    홍대점            6,585,600원   42.3%
```

`anomalies` output:

```
이상 징후 8건 · 2026-09-01 ~ 2026-11-30

  !! [높음] 매출 급등
     2026-10-05 매출 423,900원 — 같은 요일 중간값 131,800원의 3.2배 (이상 점수 12.5)
  !! [높음] 매출 급락
     2026-11-12 매출 35,300원 — 같은 요일 중간값 131,400원의 0.3배 (이상 점수 4.1)
```

The full sample is in the [Korean README](README.ko.md#빠르게-돌려보기).

## Input format

CSV (preferred) or JSON. Korean and English headers are both accepted.

```csv
date,store,category,product,qty,unit_price
2026-09-01,강남점,커피,아메리카노,2,4500
2026-09-01,강남점,브런치,에그베네딕트,2,13000
```

| Column | Required | Alias examples |
| --- | --- | --- |
| `date` | yes | 날짜, 일자, 판매일 (`2026-09-01`, `2026.09.01`, `2026/09/01`) |
| `store` | yes | 매장, 지점 |
| `category` | | 카테고리, 분류 (defaults to `기타`) |
| `product` | yes | 상품, 품목, 메뉴 |
| `qty` | yes | 수량, 판매수량 (negative = return) |
| `unit_price` | yes | 단가, 판매가 (`4500`, `4,500`, `4500원`) |

Revenue is `qty × unit_price`. Unreadable rows are skipped and reported with
line number and reason.

## What the report contains

| Section | Content |
| --- | --- |
| KPIs | Revenue, sales count, units, average ticket, period, second-half change |
| By store / category | Revenue, share, units |
| Top products | Top 5 by revenue (`--top` to change) |
| Weekday profile | Average revenue per weekday |
| Anomalies | Spikes/drops, closed days, returns, zero prices, duplicates, bad rows |
| Data quality | Where skipped rows are and why |

- Markdown pastes directly into Notion, Slack or email.
- HTML is one self-contained file with an inline SVG bar chart; anomaly days
  are coloured.

## CLI

| Command | Purpose |
| --- | --- |
| `summary` | KPIs, per-store, top products and weekday profile to stdout |
| `anomalies` | Anomaly list (`--json`) |
| `report` | Build a report (`--out`, `--format auto\|md\|html`, `--generated-at`) |

Common options: `--data` (default `data/sales_2026.csv`), `--top` (default 5).

### Scheduled reports

```bash
# Mondays 09:00 — build an HTML report from last week's export
0 9 * * 1 cd /srv/reports && /usr/bin/python3 -m reportkit report \
  --data /srv/reports/exports/weekly.csv --out /srv/reports/out/weekly.html
```

Automating the CSV download (POS or store-admin export) removes the last
manual step.

## How anomalies are detected

Revenue depends on the weekday (weekends high, Mondays low), so comparing
every day against the overall mean flags every Saturday. Instead:

1. Take the weekday median as the baseline.
2. Score the deviation from it with a robust z-score using MAD
   (`1.4826 × median absolute deviation`); `|z| ≥ 3.5` is a spike or drop.
3. Median and MAD are used because one huge day would pull the mean and
   standard deviation up and hide the very day worth finding.

Row-level checks run alongside: negative quantity (return), zero or negative
price, exact duplicate rows, unusually large quantity, zero-revenue days in
the period, unreadable rows.

## Code layout

```
py-report-automation/
├── reportkit/
│   ├── loader.py     # CSV/JSON parsing, header aliases, row-level errors
│   ├── aggregate.py  # KPIs, daily series, dimension aggregates, weekday profile
│   ├── anomalies.py  # weekday-adjusted robust z-score + row-level checks
│   ├── render.py     # Markdown / standalone HTML (SVG chart)
│   └── cli.py        # argparse CLI
├── data/
│   ├── sales_2026.csv      # 1,296 demo rows (one bad row included)
│   └── generate_sample.py  # seeded regeneration script
├── docs/                   # HTML report demo (GitHub Pages)
└── tests/                  # 40 pytest tests
```

## Tests

```bash
python3 -m pip install -r requirements-dev.txt
python3 -m pytest     # 40 passed
```

Covered: date/number formats and Korean headers, line numbers for broken
rows, filling missing days, KPI/share/weekday maths, weekday rhythm not being
misread as anomalies, planted spikes/drops/closed days/returns/duplicates/zero
prices, HTML escaping (XSS), CLI exit codes (0 ok / 2 error).

GitHub Actions (`.github/workflows/ci.yml`) runs the same tests on Python
3.10–3.13.

## Out of scope

- Revenue is `qty × unit_price`; discounts, VAT and payment-method settlement
  are not modelled.
- Fewer than 5 days of data skips anomaly detection (no baseline possible).
- Six-figure row counts and up are better served by pandas or a database; this
  tool targets a spreadsheet-sized export.

MIT License · [Issues](https://github.com/eunbino/py-report-automation/issues) · Contact: bidscope.kr@gmail.com
