from __future__ import annotations

from datetime import date, timedelta

import pytest

from reportkit import anomalies
from reportkit.anomalies import Anomaly, detect
from reportkit.aggregate import daily_series
from reportkit.models import Issue, Sale


def sales_from_values(start: date, values: list[int]) -> list[Sale]:
    """One row per day; amount == value (qty 1, price = value)."""
    return [
        Sale(date=start + timedelta(days=index), store="강남점", category="커피",
             product="아메리카노", qty=1, unit_price=value)
        for index, value in enumerate(values)
    ]


def test_weekday_baseline_ignores_closed_days():
    start = date(2026, 9, 1)
    values = [100000] * 14
    series = daily_series(sales_from_values(start, values))
    baseline = anomalies.weekday_baseline(series)
    assert set(baseline) == {0, 1, 2, 3, 4, 5, 6}
    assert all(value == 100000 for value in baseline.values())


def test_robust_scale_falls_back_to_stdev():
    assert anomalies.robust_scale([0, 0, 0]) == 0
    assert anomalies.robust_scale([]) == 0
    assert anomalies.robust_scale([1, -1, 3, -3]) > 0


def test_spike_is_detected_as_high():
    start = date(2026, 9, 1)
    values = [100000] * 40
    values[20] = 300000
    found = anomalies.revenue_outliers(daily_series(sales_from_values(start, values)))
    spike = [item for item in found if item.kind == "revenue_spike"]
    assert len(spike) == 1
    assert spike[0].date == start + timedelta(days=20)
    assert spike[0].severity == "high"
    assert "급등" in spike[0].title


def test_dip_is_detected_as_high():
    start = date(2026, 9, 1)
    values = [100000] * 40
    values[20] = 12000
    found = anomalies.revenue_outliers(daily_series(sales_from_values(start, values)))
    dip = [item for item in found if item.kind == "revenue_drop"]
    assert len(dip) == 1
    assert dip[0].date == start + timedelta(days=20)
    assert dip[0].title == "매출 급락"


def test_weekend_rhythm_is_not_flagged():
    # Four weeks where Saturday/Sunday are double the weekday revenue: that is a
    # pattern, not an anomaly, once the baseline is per weekday.
    start = date(2026, 9, 1)
    values = []
    for week in range(4):
        for weekday in range(7):
            values.append(200000 if weekday >= 5 else 100000)
    found = anomalies.revenue_outliers(daily_series(sales_from_values(start, values)))
    assert found == []


def test_zero_day_is_reported():
    start = date(2026, 9, 1)
    values = [100000, 100000, 0, 100000, 100000]
    found = anomalies.zero_days(sales_from_values(start, values))
    assert len(found) == 1
    assert found[0].date == start + timedelta(days=2)
    assert found[0].title == "매출 없는 날"


def test_row_level_anomalies():
    start = date(2026, 9, 1)
    sales = sales_from_values(start, [100000] * 10)
    sales.append(Sale(date=start, store="강남점", category="커피", product="아메리카노",
                      qty=-2, unit_price=4500))
    sales.append(Sale(date=start + timedelta(days=1), store="강남점", category="커피",
                      product="라떼", qty=3, unit_price=0))
    sales.append(sales[0])  # duplicate of an existing row

    found = {item.kind for item in anomalies.row_anomalies(sales)}
    assert {"negative_qty", "zero_price", "duplicate"} <= found


def test_extreme_quantity_needs_enough_rows():
    start = date(2026, 9, 1)
    sales = sales_from_values(start, [100000] * 200)
    sales.append(Sale(date=start, store="홍대점", category="굿즈", product="텀블러",
                      qty=200, unit_price=25000))
    found = {item.kind for item in anomalies.row_anomalies(sales)}
    assert "extreme_qty" in found


def test_loader_issues_become_anomaly():
    found = anomalies.loader_anomalies([Issue(row=7, message="수량 값이 비어 있습니다.", severity="error")])
    assert found[0].severity == "high"
    assert "7행" in found[0].detail
    assert anomalies.loader_anomalies([]) == []


def test_detect_sorts_by_severity_and_merges_revenue_stories():
    start = date(2026, 9, 1)
    values = [100000] * 30
    values[15] = 400000
    sales = sales_from_values(start, values)
    found = detect(sales, [Issue(row=2, message="날짜 형식을 읽을 수 없습니다.", severity="error")])
    severities = [anomaly.severity for anomaly in found]
    assert severities == sorted(severities, key=lambda s: anomalies.SEVERITY_ORDER[s])
    spike_days = [a for a in found if a.kind in anomalies.REVENUE_KINDS]
    assert len(spike_days) == 1


def test_detect_on_empty_dataset():
    assert detect([]) == []


def test_anomaly_labels():
    anomaly = Anomaly(kind="x", severity="medium", title="t", detail="d")
    assert anomaly.label == "보통"
    with pytest.raises(KeyError):
        Anomaly(kind="x", severity="urgent", title="t", detail="d").label
