from __future__ import annotations

from datetime import date, timedelta

import pytest

from reportkit import aggregate
from reportkit.models import Sale


def sale(day: date, store="강남점", category="커피", product="아메리카노", qty=1, price=4500) -> Sale:
    return Sale(date=day, store=store, category=category, product=product,
                qty=qty, unit_price=price)


def make_sales():
    base = date(2026, 12, 1)
    rows = []
    for offset in range(6):
        day = base + timedelta(days=offset)
        rows.append(sale(day, qty=offset + 1))
        if offset % 2 == 0:
            rows.append(sale(day, store="홍대점", qty=2, product="라떼", price=5000))
    return rows


def test_daily_series_fills_closed_days():
    sales = [sale(date(2026, 12, 1)), sale(date(2026, 12, 4))]
    series = aggregate.daily_series(sales)
    assert len(series) == 4
    assert series[1][1] == 0
    assert [value for _, value in aggregate.daily_series(sales, fill_missing=False)] == [4500, 4500]


def test_kpis_and_average_order():
    sales = make_sales()
    summary = aggregate.kpis(sales)
    assert summary.revenue == sum(s.amount for s in sales)
    assert summary.transactions == len(sales)
    assert summary.items == sum(s.qty for s in sales)
    assert summary.avg_order == pytest.approx(summary.revenue / len(sales))
    assert summary.days == 6


def test_period_change_direction():
    sales = [sale(date(2026, 12, 1), qty=1), sale(date(2026, 12, 2), qty=1),
             sale(date(2026, 12, 3), qty=4), sale(date(2026, 12, 4), qty=4)]
    assert aggregate.period_change(sales) == pytest.approx(300.0)
    assert aggregate.period_change([sale(date(2026, 12, 1))]) is None


def test_breakdown_shares_and_order():
    sales = make_sales()
    rows = aggregate.breakdown(sales, "store")
    assert [row.name for row in rows] == ["강남점", "홍대점"]
    assert sum(row.share for row in rows) == pytest.approx(1.0)
    assert rows[0].revenue > rows[1].revenue


def test_breakdown_rejects_unknown_dimension():
    with pytest.raises(ValueError):
        aggregate.breakdown(make_sales(), "customer")


def test_weekday_profile_returns_averages():
    sales = make_sales()
    profile = dict(aggregate.weekday_profile(sales))
    assert set(profile) == {"화", "수", "목", "금", "토", "일"}
    assert profile["화"] > 0


def test_top_products_limit():
    sales = make_sales()
    assert len(aggregate.top_products(sales, limit=1)) == 1


def test_format_helpers():
    assert aggregate.format_won(1234567) == "1,234,567원"
    assert aggregate.format_pct(12.34) == "+12.3%"
    assert aggregate.format_pct(-3.5) == "-3.5%"
