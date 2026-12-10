"""Generate the demo sales file (deterministic, seed 42).

The dataset is fictional: two cafés over 2026-09-01 ~ 2026-11-30 with a few
deliberately injected problems so the anomaly detection has something to find.

    python3 data/generate_sample.py > data/sales_2026.csv
"""

from __future__ import annotations

import csv
import random
import sys
from datetime import date, timedelta

SEED = 42
START = date(2026, 9, 1)
DAYS = 91
CLOSED_DAY = date(2026, 9, 25)       # 추석 연휴 - no sales at all
SPIKE_DAY = date(2026, 10, 5)        # 지역 축제
DIP_DAY = date(2026, 11, 12)         # 폭우

STORES = {"강남점": 1.18, "홍대점": 0.92}

PRODUCTS = [
    ("커피", "아메리카노", 4500, 0.9),
    ("커피", "카페라떼", 5000, 1.0),
    ("커피", "콜드브루", 5500, 0.7),
    ("디저트", "크루아상", 4800, 0.55),
    ("디저트", "티라미수", 6500, 0.45),
    ("디저트", "스콘", 4200, 0.4),
    ("브런치", "에그베네딕트", 13000, 0.35),
    ("브런치", "아보카도 토스트", 11500, 0.3),
    ("브런치", "프렌치 토스트", 12000, 0.28),
    ("굿즈", "원두 200g", 18000, 0.12),
    ("굿즈", "텀블러", 25000, 0.05),
    ("굿즈", "드립백 6입", 12000, 0.09),
]

WEEKDAY_FACTOR = {0: 0.92, 1: 0.95, 2: 1.0, 3: 1.05, 4: 1.18, 5: 1.32, 6: 1.22}
BRUNCH_BOOST = {5: 1.5, 6: 1.4}


def qty_for(rng: random.Random, weight: float, day_factor: float) -> int:
    base = rng.choices([0, 1, 2, 3, 4, 5, 6], weights=[12, 26, 27, 18, 10, 5, 2])[0]
    return max(0, round(base * weight * day_factor))


def build_rows() -> list[dict[str, object]]:
    rng = random.Random(SEED)
    rows: list[dict[str, object]] = []
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        if day == CLOSED_DAY:
            continue
        factor = WEEKDAY_FACTOR[day.weekday()]
        if day == SPIKE_DAY:
            factor *= 2.7
        if day == DIP_DAY:
            factor *= 0.32
        for store, store_weight in STORES.items():
            for category, product, price, weight in PRODUCTS:
                boost = BRUNCH_BOOST.get(day.weekday(), 1.0) if category == "브런치" else 1.0
                qty = qty_for(rng, weight * store_weight * boost, factor)
                if qty <= 0:
                    continue
                rows.append(
                    {
                        "date": day.isoformat(),
                        "store": store,
                        "category": category,
                        "product": product,
                        "qty": qty,
                        "unit_price": price,
                    }
                )
    return rows


def inject_problems(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    rng = random.Random(SEED + 1)

    # 1) 중복 입력: 같은 행이 두 번 저장된 상황
    duplicate = dict(rng.choice([row for row in rows if row["date"] == "2026-10-20"]))
    rows.append(duplicate)

    # 2) 반품: 음수 수량
    rows.append({"date": "2026-11-03", "store": "강남점", "category": "굿즈",
                 "product": "텀블러", "qty": -2, "unit_price": 25000})

    # 3) 단가 누락(0원): 입력 오류
    rows.append({"date": "2026-11-18", "store": "홍대점", "category": "디저트",
                 "product": "스콘", "qty": 3, "unit_price": 0})

    # 4) 수량 누락: 읽지 못하는 행 (리포트의 '데이터 품질' 항목)
    rows.append({"date": "2026-09-15", "store": "강남점", "category": "커피",
                 "product": "아메리카노", "qty": "", "unit_price": 4500})

    def sort_key(row):
        return (row["date"], row["store"], row["product"])

    return sorted(rows, key=sort_key)


def main() -> None:
    writer = csv.DictWriter(
        sys.stdout,
        fieldnames=["date", "store", "category", "product", "qty", "unit_price"],
        lineterminator="\n",
    )
    writer.writeheader()
    for row in inject_problems(build_rows()):
        writer.writerow(row)


if __name__ == "__main__":
    main()
