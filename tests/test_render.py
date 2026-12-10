from __future__ import annotations

from datetime import date, datetime, timedelta

from reportkit.anomalies import detect
from reportkit.models import Dataset, Sale
from reportkit.render import render_html, render_markdown

GENERATED = datetime(2026, 12, 10, 20, 30)


def dataset() -> Dataset:
    start = date(2026, 12, 1)
    sales = []
    for offset in range(10):
        day = start + timedelta(days=offset)
        sales.append(Sale(date=day, store="강남점", category="커피",
                          product="아메리카노", qty=3, unit_price=4500))
        sales.append(Sale(date=day, store="홍대점", category="디저트",
                          product="스크립트<script>", qty=1, unit_price=6500))
    return Dataset(sales=sales, source=None)


def test_markdown_sections_and_numbers():
    data = dataset()
    markdown = render_markdown(data, detect(data.sales, data.issues), GENERATED)
    assert markdown.startswith("# 매출 리포트 · 2026-12-01 ~ 2026-12-10")
    for heading in ("## 핵심 지표", "## 매장별 실적", "## 카테고리별 실적", "## 상위 상품",
                    "## 요일별 평균 매출", "## 이상 징후"):
        assert heading in markdown
    assert "총매출" in markdown
    assert "2026-12-10 20:30" in markdown


def test_html_is_standalone_and_escapes_content():
    data = dataset()
    html = render_html(data, detect(data.sales, data.issues), GENERATED)
    assert html.startswith("<!DOCTYPE html>")
    assert "<svg" in html
    assert "&lt;script&gt;" in html
    assert "<script>" not in html
    assert "http://" not in html and "https://" not in html  # no external assets


def test_html_shows_anomaly_list():
    data = dataset()
    data.sales.append(Sale(date=date(2026, 12, 2), store="강남점", category="커피",
                           product="아메리카노", qty=-1, unit_price=4500))
    html = render_html(data, detect(data.sales, data.issues), GENERATED)
    assert "이상 징후" in html
    assert "anomaly anomaly--" in html


def test_html_without_anomalies():
    data = dataset()
    html = render_html(data, [], GENERATED)
    assert "발견된 이상 징후가 없습니다." in html
