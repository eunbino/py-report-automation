"""Anomaly detection for sales data.

Daily revenue has a strong weekday rhythm (weekends are busy, Mondays are not), so
comparing every day to one global average mostly finds Saturdays. Instead:

1. **Weekday baseline** - the *median* revenue of each weekday is the reference.
2. **Robust z-score** - residual from that median, divided by a MAD-based sigma
   (1.4826 × median absolute residual). ``|z| >= 3.5`` is reported as an anomaly.

On top of that, row-level checks look for closed days, returns, zero prices,
duplicate entries and rows the loader could not read.
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Iterable, Sequence

from .aggregate import daily_revenue, daily_series, format_won
from .models import Issue, Sale

SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}
REVENUE_KINDS = {"revenue_spike", "revenue_drop", "revenue_outlier"}
Z_THRESHOLD = 3.5  # robust z (MAD 기준)


@dataclass(frozen=True)
class Anomaly:
    kind: str
    severity: str
    title: str
    detail: str
    date: date | None = None
    value: float | None = None

    @property
    def label(self) -> str:
        return {"high": "높음", "medium": "보통", "low": "낮음"}[self.severity]


def weekday_baseline(series: Sequence[tuple[date, int]]) -> dict[int, float]:
    """Median daily revenue for each weekday, ignoring closed days.

    A median (not a mean) keeps one huge day from lifting its own weekday's baseline.
    """
    groups: dict[int, list[int]] = defaultdict(list)
    for day, value in series:
        if value > 0:
            groups[day.weekday()].append(value)
    return {weekday: statistics.median(values) for weekday, values in groups.items()}


def robust_scale(residuals: Sequence[float]) -> float:
    """MAD-based sigma (1.4826 × median |residual|), falling back to the stdev."""
    if not residuals:
        return 0.0
    mad = statistics.median(abs(value) for value in residuals)
    if mad:
        return 1.4826 * mad
    return statistics.pstdev(residuals)


def revenue_outliers(series: Sequence[tuple[date, int]], z_threshold: float = Z_THRESHOLD) -> list[Anomaly]:
    """Days far from their own weekday's typical revenue."""
    if len(series) < 5:
        return []
    baselines = weekday_baseline(series)
    residuals = [
        (day, value - baselines[day.weekday()])
        for day, value in series
        if value > 0 and day.weekday() in baselines
    ]
    if not residuals:
        return []
    scale = robust_scale([residual for _, residual in residuals])
    if not scale:
        return []
    found: dict[date, Anomaly] = {}
    for day, residual in residuals:
        value = residual + baselines[day.weekday()]
        z = residual / scale
        if abs(z) < z_threshold:
            continue
        spike = z > 0
        baseline = baselines[day.weekday()]
        ratio = value / baseline if baseline else 1.0
        found[day] = Anomaly(
            kind="revenue_spike" if spike else "revenue_drop",
            severity="high",
            title="매출 급등" if spike else "매출 급락",
            detail=(
                f"{day.isoformat()} 매출 {format_won(value)} — 같은 요일 중간값 "
                f"{format_won(baseline)}의 {ratio:.1f}배 (이상 점수 {abs(z):.1f})"
            ),
            date=day,
            value=float(value),
        )
    return sorted(found.values(), key=lambda item: item.date or date.min)


def zero_days(sales: Sequence[Sale]) -> list[Anomaly]:
    """Days inside the period with no sales at all (closed or data missing)."""
    if not daily_revenue(sales):
        return []
    return [
        Anomaly(
            kind="zero_day",
            severity="medium",
            title="매출 없는 날",
            detail=f"{day.isoformat()} 판매 기록이 0건입니다. 휴무일인지 확인해 주세요.",
            date=day,
            value=0.0,
        )
        for day, value in daily_series(sales)
        if value == 0
    ]


def row_anomalies(sales: Sequence[Sale]) -> list[Anomaly]:
    anomalies: list[Anomaly] = []

    returns = [sale for sale in sales if sale.qty < 0]
    if returns:
        anomalies.append(
            Anomaly(
                kind="negative_qty",
                severity="low",
                title="반품·환불로 보이는 음수 수량",
                detail=(
                    f"{len(returns)}건, 합계 {format_won(sum(s.amount for s in returns))}. "
                    "수량이 음수인 행은 반품으로 집계되어 매출을 줄입니다."
                ),
                value=float(sum(s.amount for s in returns)),
            )
        )

    zero_price = [sale for sale in sales if sale.unit_price <= 0]
    if zero_price:
        anomalies.append(
            Anomaly(
                kind="zero_price",
                severity="medium",
                title="단가가 0원 이하인 행",
                detail=f"{len(zero_price)}건 — 서비스 증정인지 입력 오류인지 확인이 필요합니다.",
                value=float(len(zero_price)),
            )
        )

    counts = Counter(sale.key() for sale in sales)
    duplicates = [key for key, count in counts.items() if count > 1]
    if duplicates:
        extra_rows = sum(counts[key] - 1 for key in duplicates)
        anomalies.append(
            Anomaly(
                kind="duplicate",
                severity="medium",
                title="중복 입력 의심 행",
                detail=f"{len(duplicates)}종, 중복 {extra_rows}행 — 같은 날짜·상품·수량·단가가 여러 번 있습니다.",
                value=float(extra_rows),
            )
        )

    qty_values = [sale.qty for sale in sales]
    if len(qty_values) >= 10:
        mean = statistics.mean(qty_values)
        stdev = statistics.pstdev(qty_values)
        if stdev:
            extreme = [sale for sale in sales if sale.qty > mean + 4 * stdev]
            if extreme:
                worst = max(extreme, key=lambda sale: sale.qty)
                anomalies.append(
                    Anomaly(
                        kind="extreme_qty",
                        severity="low",
                        title="비정상적으로 큰 수량",
                        detail=(
                            f"{len(extreme)}건 — 최대 {worst.qty}개 ({worst.date.isoformat()} "
                            f"{worst.store} {worst.product}). 대량 주문인지 입력 오류인지 확인하세요."
                        ),
                        date=worst.date,
                        value=float(worst.qty),
                    )
                )
    return anomalies


def loader_anomalies(issues: Iterable[Issue]) -> list[Anomaly]:
    issues = list(issues)
    if not issues:
        return []
    errors = [issue for issue in issues if issue.severity == "error"]
    first = issues[0]
    where = f" ({first.row}행)" if first.row else ""
    return [
        Anomaly(
            kind="bad_rows",
            severity="high" if errors else "medium",
            title="읽지 못한 행",
            detail=f"{len(issues)}건의 행을 건너뛰었습니다. 첫 사례: {first.message}{where}",
            value=float(len(issues)),
        )
    ]


def detect(sales: Sequence[Sale], issues: Iterable[Issue] = ()) -> list[Anomaly]:
    """All anomalies, most severe first; one entry per date when they overlap."""
    if not sales:
        return []
    found: list[Anomaly] = []
    found.extend(revenue_outliers(daily_series(sales)))
    found.extend(zero_days(sales))
    found.extend(row_anomalies(sales))
    found.extend(loader_anomalies(issues))

    unique: dict[tuple, Anomaly] = {}
    for anomaly in found:
        key = (anomaly.kind, anomaly.date)
        current = unique.get(key)
        if current is None or SEVERITY_ORDER[anomaly.severity] < SEVERITY_ORDER[current.severity]:
            unique[key] = anomaly

    # One revenue story per day: if the z-score and the IQR check both fire on the
    # same date, keep the more severe one. Row-level findings stay separate.
    merged: list[Anomaly] = []
    best_revenue: dict[date, Anomaly] = {}
    for anomaly in unique.values():
        if anomaly.kind in REVENUE_KINDS and anomaly.date is not None:
            existing = best_revenue.get(anomaly.date)
            if existing is None or SEVERITY_ORDER[anomaly.severity] < SEVERITY_ORDER[existing.severity]:
                best_revenue[anomaly.date] = anomaly
        else:
            merged.append(anomaly)
    merged.extend(best_revenue.values())

    return sorted(
        merged,
        key=lambda item: (SEVERITY_ORDER.get(item.severity, 9), item.date or date.min, item.title),
    )
