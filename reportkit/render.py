"""Render a report as Markdown or a standalone HTML page (no external assets)."""

from __future__ import annotations

from datetime import date, datetime
from html import escape
from pathlib import Path
from typing import Iterable, Sequence

from .aggregate import (
    Breakdown,
    Kpis,
    breakdown,
    daily_series,
    format_pct,
    format_won,
    kpis,
    top_products,
    weekday_profile,
)
from .anomalies import Anomaly
from .models import Dataset

SEVERITY_COLORS = {"high": "#c0392b", "medium": "#b7791f", "low": "#5a6b85"}


# ------------------------------------------------------------------ helpers
def display_path(dataset: Dataset) -> str:
    """A short, portable path for the report header."""
    source = dataset.source
    if source is None:
        return "(알 수 없음)"
    try:
        return str(Path(source).resolve().relative_to(Path.cwd().resolve()))
    except ValueError:
        return Path(source).name


def _md_table(headers: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _share(value: float) -> str:
    return f"{value * 100:.1f}%"


def _kpi_rows(summary: Kpis) -> list[tuple[str, str]]:
    change = "—" if summary.change_pct is None else format_pct(summary.change_pct)
    return [
        ("총매출", format_won(summary.revenue)),
        ("판매 건수", f"{summary.transactions:,}건"),
        ("판매 수량", f"{summary.items:,}개"),
        ("객단가", format_won(summary.avg_order)),
        ("기간", f"{summary.first_day:%Y-%m-%d} ~ {summary.last_day:%m-%d} ({summary.days}일)"),
        ("전·후반 매출 변화", change),
    ]


def _breakdown_rows(rows: Sequence[Breakdown]) -> list[tuple[str, str, str, str]]:
    return [(row.name, format_won(row.revenue), _share(row.share), f"{row.items:,}") for row in rows]


# ------------------------------------------------------------------ Markdown
def render_markdown(dataset: Dataset, anomalies: Sequence[Anomaly], generated_at: datetime | None = None) -> str:
    generated_at = generated_at or datetime.now()
    summary = kpis(dataset.sales)
    lines: list[str] = []
    lines.append(f"# 매출 리포트 · {dataset.start} ~ {dataset.end}")
    lines.append("")
    lines.append(
        f"> 자동 생성 {generated_at:%Y-%m-%d %H:%M} · 데이터 `{display_path(dataset)}` · "
        f"판매 {len(dataset.sales):,}행 · 데이터 오류 {len(dataset.issues)}행"
    )
    lines.append("")
    lines.append("## 핵심 지표")
    lines.append("")
    lines.append(_md_table(("지표", "값"), _kpi_rows(summary)))
    lines.append("")

    lines.append("## 매장별 실적")
    lines.append("")
    lines.append(_md_table(("매장", "매출", "비중", "판매 수량"), _breakdown_rows(breakdown(dataset.sales, "store"))))
    lines.append("")

    lines.append("## 카테고리별 실적")
    lines.append("")
    lines.append(
        _md_table(("카테고리", "매출", "비중", "판매 수량"), _breakdown_rows(breakdown(dataset.sales, "category")))
    )
    lines.append("")

    lines.append("## 상위 상품")
    lines.append("")
    lines.append(_md_table(("상품", "매출", "비중", "판매 수량"), _breakdown_rows(top_products(dataset.sales, 5))))
    lines.append("")

    lines.append("## 요일별 평균 매출")
    lines.append("")
    lines.append(_md_table(("요일", "평균 매출"), [(day, format_won(value)) for day, value in weekday_profile(dataset.sales)]))
    lines.append("")

    lines.append(f"## 이상 징후 ({len(anomalies)}건)")
    lines.append("")
    if anomalies:
        for anomaly in anomalies:
            lines.append(f"- **[{anomaly.label}] {anomaly.title}** — {anomaly.detail}")
    else:
        lines.append("- 발견된 이상 징후가 없습니다.")
    lines.append("")

    if dataset.issues:
        lines.append("## 데이터 품질 경고")
        lines.append("")
        for issue in dataset.issues[:10]:
            location = f"{issue.row}행" if issue.row else "파일"
            lines.append(f"- {location}: {issue.message}")
        if len(dataset.issues) > 10:
            lines.append(f"- … 외 {len(dataset.issues) - 10}건")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("_이 리포트는 `reportkit`이 원본 데이터에서 자동 생성했습니다. 숫자를 손으로 옮겨 적지 않아 오류가 없습니다._")
    return "\n".join(lines)


# ------------------------------------------------------------------ HTML
def _bar_chart(series: Sequence[tuple[date, int]], anomalies: Sequence[Anomaly]) -> str:
    if not series:
        return ""
    width, height = 920, 260
    pad_left, pad_right, pad_top, pad_bottom = 56, 16, 18, 34
    plot_w = width - pad_left - pad_right
    plot_h = height - pad_top - pad_bottom
    max_value = max(value for _, value in series) or 1

    severity_rank = {"high": 0, "medium": 1, "low": 2}
    severity_by_day: dict[date, str] = {}
    for anomaly in anomalies:
        if anomaly.date is None:
            continue
        current = severity_by_day.get(anomaly.date)
        if current is None or severity_rank[anomaly.severity] < severity_rank[current]:
            severity_by_day[anomaly.date] = anomaly.severity
    bar_step = plot_w / len(series)
    bar_width = max(2.0, bar_step * 0.68)

    parts: list[str] = []
    parts.append(f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="일별 매출 막대 그래프">')

    for fraction in (0, 0.5, 1):
        value = max_value * fraction
        y = pad_top + plot_h - plot_h * fraction
        parts.append(
            f'<line x1="{pad_left}" y1="{y:.1f}" x2="{width - pad_right}" y2="{y:.1f}" '
            f'stroke="var(--chart-grid)" stroke-width="1" />'
        )
        parts.append(
            f'<text x="{pad_left - 8}" y="{y + 4:.1f}" text-anchor="end" class="chart__axis">'
            f'{value / 10000:.0f}만</text>'
        )

    for index, (day, value) in enumerate(series):
        bar_h = plot_h * value / max_value
        x = pad_left + index * bar_step + (bar_step - bar_width) / 2
        y = pad_top + plot_h - bar_h
        severity = severity_by_day.get(day)
        css_class = f"bar bar--{severity}" if severity else "bar"
        parts.append(
            f'<rect class="{css_class}" x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" '
            f'height="{max(bar_h, 1):.1f}" rx="1.5"><title>{day.isoformat()} · {format_won(value)}</title></rect>'
        )

    parts.append(
        f'<text x="{pad_left}" y="{height - 10}" class="chart__axis">{series[0][0].isoformat()}</text>'
    )
    parts.append(
        f'<text x="{width - pad_right}" y="{height - 10}" text-anchor="end" class="chart__axis">'
        f"{series[-1][0].isoformat()}</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def _md_to_html_paragraph(text: str) -> str:
    return escape(text)


def render_html(dataset: Dataset, anomalies: Sequence[Anomaly], generated_at: datetime | None = None) -> str:
    generated_at = generated_at or datetime.now()
    summary = kpis(dataset.sales)
    stores = breakdown(dataset.sales, "store")
    categories = breakdown(dataset.sales, "category")
    products = top_products(dataset.sales, 5)
    weekdays = weekday_profile(dataset.sales)
    series = daily_series(dataset.sales)
    change = summary.change_pct
    change_text = "—" if change is None else format_pct(change)
    change_class = "kpi__delta--up" if (change or 0) > 0 else "kpi__delta--down"

    def table(headers: Sequence[str], rows: Sequence[Sequence[str]], numeric: Sequence[bool]) -> str:
        head = "".join(f'<th class="{"num" if numeric[i] else ""}">{escape(h)}</th>' for i, h in enumerate(headers))
        body = "".join(
            "<tr>" + "".join(
                f'<td class="{"num" if numeric[i] else ""}">{escape(str(cell))}</td>' for i, cell in enumerate(row)
            ) + "</tr>"
            for row in rows
        )
        return f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'

    store_rows = _breakdown_rows(stores)
    category_rows = _breakdown_rows(categories)
    product_rows = _breakdown_rows(products)

    anomaly_html = ""
    if anomalies:
        items = "".join(
            f'<li class="anomaly anomaly--{a.severity}">'
            f'<span class="anomaly__badge">{escape(a.label)}</span>'
            f'<div><strong>{escape(a.title)}</strong><p>{escape(a.detail)}</p></div>'
            "</li>"
            for a in anomalies
        )
        anomaly_html = f'<ul class="anomalies">{items}</ul>'
    else:
        anomaly_html = '<p class="empty">발견된 이상 징후가 없습니다.</p>'

    quality_html = ""
    if dataset.issues:
        rows = [
            (f"{issue.row}행" if issue.row else "파일", issue.message,
             "오류" if issue.severity == "error" else "경고")
            for issue in dataset.issues[:12]
        ]
        quality_html = (
            "<section class=\"card\"><h2>데이터 품질 경고</h2>"
            + table(("위치", "내용", "수준"), rows, (False, False, True))
            + "</section>"
        )

    kpi_cards = "".join(
        f'<article class="kpi"><p class="kpi__label">{escape(label)}</p>'
        f'<p class="kpi__value">{escape(value)}</p></article>'
        for label, value in _kpi_rows(summary)
    )

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>매출 리포트 · {dataset.start} ~ {dataset.end}</title>
<style>
:root {{
  --bg: #f4f6fa; --surface: #ffffff; --text: #182031; --text-soft: #4d5668; --muted: #8a93a5;
  --line: #e3e8f0; --accent: #2f6f5e; --accent-soft: #e6f2ee;
  --chart-grid: #e6ebf3; --up: #2f855a; --down: #c0392b;
  --sans: -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Pretendard", "Malgun Gothic", "Noto Sans KR", sans-serif;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--text); font-family: var(--sans); font-size: 15px; line-height: 1.62; letter-spacing: -.01em; }}
.page {{ max-width: 1080px; margin: 0 auto; padding: 40px 24px 64px; display: grid; gap: 20px; }}
header.report {{
  padding: 28px 30px; border-radius: 22px; color: #f4fbf8;
  background: linear-gradient(135deg, #23493f, #2f6f5e 55%, #3d8a74);
  box-shadow: 0 18px 40px rgba(20, 60, 50, .18);
}}
.report__eyebrow {{ margin: 0 0 6px; font-size: .74rem; letter-spacing: .14em; text-transform: uppercase; opacity: .8; }}
header.report h1 {{ margin: 0; font-size: clamp(1.5rem, 3vw, 2.1rem); letter-spacing: -.03em; }}
.report__meta {{ margin: 10px 0 0; font-size: .82rem; opacity: .82; }}
.card {{ background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 22px 24px; box-shadow: 0 1px 2px rgba(20,30,50,.04), 0 6px 18px rgba(20,30,50,.05); }}
.card h2 {{ margin: 0 0 14px; font-size: 1.02rem; letter-spacing: -.02em; }}
.kpis {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }}
.kpi {{ padding: 16px 18px; border: 1px solid var(--line); border-radius: 14px; background: var(--surface); }}
.kpi__label {{ margin: 0; font-size: .76rem; color: var(--muted); font-weight: 650; }}
.kpi__value {{ margin: 4px 0 0; font-size: 1.2rem; font-weight: 750; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }}
table {{ width: 100%; border-collapse: collapse; font-size: .88rem; }}
th, td {{ padding: 9px 8px; border-bottom: 1px solid var(--line); text-align: left; }}
th {{ font-size: .74rem; color: var(--muted); font-weight: 700; letter-spacing: .02em; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
tbody tr:last-child td {{ border-bottom: 0; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
.chart {{ width: 100%; height: auto; display: block; }}
.bar {{ fill: #7fb9a8; }}
.bar--high {{ fill: var(--down); }}
.bar--medium {{ fill: #d9a441; }}
.bar--low {{ fill: #6a87b6; }}
.chart__axis {{ fill: var(--muted); font-size: 11px; font-family: var(--sans); }}
.legend {{ display: flex; gap: 16px; flex-wrap: wrap; font-size: .76rem; color: var(--muted); margin-top: 8px; }}
.legend span::before {{ content: ""; display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; background: #7fb9a8; vertical-align: -1px; }}
.legend .l-high::before {{ background: var(--down); }}
.legend .l-medium::before {{ background: #d9a441; }}
.anomalies {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }}
.anomaly {{ display: flex; gap: 12px; padding: 12px 14px; border-radius: 12px; background: #fbfcfe; border: 1px solid var(--line); border-left: 3px solid var(--muted); }}
.anomaly--high {{ border-left-color: var(--down); }}
.anomaly--medium {{ border-left-color: #d9a441; }}
.anomaly__badge {{ align-self: flex-start; padding: 2px 8px; border-radius: 999px; font-size: .7rem; font-weight: 700; background: var(--accent-soft); color: var(--accent); white-space: nowrap; }}
.anomaly--high .anomaly__badge {{ background: #fdecea; color: var(--down); }}
.anomaly--medium .anomaly__badge {{ background: #fdf3e2; color: #9a6412; }}
.anomaly strong {{ font-size: .88rem; }}
.anomaly p {{ margin: 2px 0 0; font-size: .82rem; color: var(--text-soft); }}
.empty {{ color: var(--muted); font-size: .86rem; }}
footer {{ color: var(--muted); font-size: .76rem; text-align: center; }}
@media (max-width: 760px) {{
  .kpis, .grid2 {{ grid-template-columns: 1fr; }}
  .page {{ padding: 24px 16px 48px; }}
}}
</style>
</head>
<body>
<main class="page">
  <header class="report">
    <p class="report__eyebrow">Monthly Sales Report · 자동 생성</p>
    <h1>매출 리포트 · {dataset.start} ~ {dataset.end}</h1>
    <p class="report__meta">
      생성 {generated_at:%Y-%m-%d %H:%M} · 데이터 {escape(display_path(dataset))} ·
      판매 {len(dataset.sales):,}행 · 이상 징후 {len(anomalies)}건
    </p>
  </header>

  <section class="kpis">{kpi_cards}</section>

  <section class="card">
    <h2>일별 매출</h2>
    {_bar_chart(series, anomalies)}
    <div class="legend">
      <span>정상</span><span class="l-high">이상 징후(급등·급락) 발생일</span>
    </div>
  </section>

  <div class="grid2">
    <section class="card">
      <h2>매장별 실적</h2>
      {table(("매장", "매출", "비중", "판매 수량"), store_rows, (False, True, True, True))}
    </section>
    <section class="card">
      <h2>카테고리별 실적</h2>
      {table(("카테고리", "매출", "비중", "판매 수량"), category_rows, (False, True, True, True))}
    </section>
  </div>

  <div class="grid2">
    <section class="card">
      <h2>상위 상품</h2>
      {table(("상품", "매출", "비중", "판매 수량"), product_rows, (False, True, True, True))}
    </section>
    <section class="card">
      <h2>요일별 평균 매출</h2>
      {table(("요일", "평균 매출"), [(day, format_won(value)) for day, value in weekdays], (False, True))}
    </section>
  </div>

  <section class="card">
    <h2>이상 징후 · 확인 필요 항목</h2>
    {anomaly_html}
  </section>

  {quality_html}

  <footer>
    <p>이 리포트는 <code>reportkit</code> CLI가 원본 판매 데이터에서 자동 생성했습니다. · 데모 데이터</p>
  </footer>
</main>
</body>
</html>
"""
