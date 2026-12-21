"""Aggregations used by the report: KPIs, breakdowns and daily series."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Sequence

from .models import Sale

WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")


@dataclass(frozen=True)
class Kpis:
    revenue: int
    transactions: int
    items: int
    avg_order: float
    days: int
    first_day: date
    last_day: date
    change_pct: float | None


@dataclass(frozen=True)
class Breakdown:
    name: str
    revenue: int
    items: int
    transactions: int
    share: float


def total_revenue(sales: Iterable[Sale]) -> int:
    return sum(sale.amount for sale in sales)


def daily_revenue(sales: Iterable[Sale]) -> dict[date, int]:
    totals: dict[date, int] = defaultdict(int)
    for sale in sales:
        totals[sale.date] += sale.amount
    return dict(totals)


def daily_series(sales: Sequence[Sale], fill_missing: bool = True) -> list[tuple[date, int]]:
    """Revenue per day, optionally filling closed days with 0."""
    totals = daily_revenue(sales)
    if not totals:
        return []
    if not fill_missing:
        return sorted(totals.items())
    current = min(totals)
    last = max(totals)
    series: list[tuple[date, int]] = []
    while current <= last:
        series.append((current, totals.get(current, 0)))
        current += timedelta(days=1)
    return series


def period_change(sales: Sequence[Sale]) -> float | None:
    """Revenue change between the first and second half of the covered period."""
    if not sales:
        return None
    first_day, last_day = min(s.date for s in sales), max(s.date for s in sales)
    span = (last_day - first_day).days + 1
    if span < 4:
        return None
    mid = first_day + timedelta(days=span // 2)
    first_half = sum(s.amount for s in sales if s.date < mid)
    second_half = sum(s.amount for s in sales if s.date >= mid)
    if first_half == 0:
        return None
    return (second_half - first_half) / first_half * 100


def kpis(sales: Sequence[Sale]) -> Kpis:
    if not sales:
        raise ValueError("no sales data to aggregate.")
    revenue = total_revenue(sales)
    transactions = len(sales)
    items = sum(sale.qty for sale in sales)
    days = (max(s.date for s in sales) - min(s.date for s in sales)).days + 1
    return Kpis(
        revenue=revenue,
        transactions=transactions,
        items=items,
        avg_order=revenue / transactions if transactions else 0.0,
        days=days,
        first_day=min(s.date for s in sales),
        last_day=max(s.date for s in sales),
        change_pct=period_change(sales),
    )


def breakdown(sales: Sequence[Sale], key: str = "store") -> list[Breakdown]:
    """Revenue by ``store``, ``category`` or ``product``, largest first."""
    if key not in ("store", "category", "product"):
        raise ValueError(f"unsupported dimension: {key}")
    revenue: dict[str, int] = defaultdict(int)
    items: dict[str, int] = defaultdict(int)
    counts: dict[str, int] = defaultdict(int)
    for sale in sales:
        name = getattr(sale, key)
        revenue[name] += sale.amount
        items[name] += sale.qty
        counts[name] += 1
    total = sum(revenue.values()) or 1
    rows = [
        Breakdown(name=name, revenue=value, items=items[name],
                  transactions=counts[name], share=value / total)
        for name, value in revenue.items()
    ]
    rows.sort(key=lambda row: (-row.revenue, row.name))
    return rows


def weekday_profile(sales: Sequence[Sale]) -> list[tuple[str, float]]:
    """Average revenue per weekday (Monday first)."""
    per_day = daily_revenue(sales)
    by_weekday: dict[int, list[int]] = defaultdict(list)
    for day, revenue in per_day.items():
        by_weekday[day.weekday()].append(revenue)
    return [
        (WEEKDAYS[index], sum(values) / len(values))
        for index, values in sorted(by_weekday.items())
    ]


def top_products(sales: Sequence[Sale], limit: int = 5) -> list[Breakdown]:
    return breakdown(sales, "product")[:limit]


def store_of(sales: Sequence[Sale]) -> str:
    stores = {sale.store for sale in sales}
    return stores.pop() if len(stores) == 1 else "전체 매장"


def format_won(value: float) -> str:
    return f"{int(round(value)):,}원"


def format_pct(value: float, digits: int = 1) -> str:
    sign = "+" if value > 0 else ""
    return f"{sign}{value:.{digits}f}%"
