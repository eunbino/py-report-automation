"""Read sales data from CSV or JSON and collect data-quality issues.

Supported columns (Korean or English aliases):

======================  =====================================
canonical               accepted headers
======================  =====================================
date                    date, 날짜, 일자, 판매일
store                   store, 매장, 지점, 매장명
category                category, 카테고리, 분류, 품목분류
product                 product, 상품, 품목, 메뉴
qty                     qty, quantity, 수량, 판매수량
unit_price              unit_price, price, 단가, 판매가
======================  =====================================

Any row that cannot be read becomes an :class:`Issue` with its line number instead of
silently disappearing.
"""

from __future__ import annotations

import csv
import json
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .models import DataError, Dataset, Issue, Sale

ALIASES: dict[str, tuple[str, ...]] = {
    "date": ("date", "날짜", "일자", "판매일", "거래일"),
    "store": ("store", "매장", "지점", "매장명"),
    "category": ("category", "카테고리", "분류", "품목분류"),
    "product": ("product", "상품", "품목", "메뉴", "상품명"),
    "qty": ("qty", "quantity", "수량", "판매수량"),
    "unit_price": ("unit_price", "price", "단가", "판매가", "금액"),
}

REQUIRED = ("date", "store", "product", "qty", "unit_price")
DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d", "%Y-%m-%d %H:%M:%S", "%Y%m%d")


def parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"could not parse date: {text!r}")


def parse_int(value: Any, field_name: str) -> int:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{field_name} value is empty.")
    text = str(value).strip().replace(",", "").replace("원", "")
    try:
        number = float(text)
    except ValueError as exc:
        raise ValueError(f"{field_name} value is not a number: {value!r}") from exc
    if number != int(number):
        raise ValueError(f"{field_name} value is not an integer: {value!r}")
    return int(number)


def _pick(row: dict[str, Any], canonical: str) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for alias in ALIASES[canonical]:
        if alias.lower() in lowered:
            return lowered[alias.lower()]
    return None


def _check_columns(columns: set[str]) -> None:
    missing = [
        name for name in REQUIRED
        if not any(alias.lower() in columns for alias in ALIASES[name])
    ]
    if missing:
        raise DataError("missing required column(s): " + ", ".join(missing))


def build_sale(row: dict[str, Any], row_number: int) -> Sale:
    sale_date = parse_date(_pick(row, "date"))
    store = str(_pick(row, "store") or "").strip()
    if not store:
        raise ValueError("store name is empty.")
    product = str(_pick(row, "product") or "").strip()
    if not product:
        raise ValueError("product name is empty.")
    category = str(_pick(row, "category") or "").strip() or "기타"
    qty = parse_int(_pick(row, "qty"), "수량")
    unit_price = parse_int(_pick(row, "unit_price"), "단가")
    return Sale(date=sale_date, store=store, category=category, product=product,
                qty=qty, unit_price=unit_price)


def load_csv(path: Path) -> Dataset:
    dataset = Dataset(source=path)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise DataError("CSV has no header row.")
        _check_columns({name.strip().lower() for name in reader.fieldnames})
        for offset, row in enumerate(reader, start=2):
            if all((value or "").strip() == "" for value in row.values() if isinstance(value, str)):
                continue
            try:
                dataset.sales.append(build_sale(row, offset))
            except ValueError as exc:
                dataset.issues.append(Issue(row=offset, message=str(exc), severity="error"))
    return dataset


def load_json(path: Path) -> Dataset:
    dataset = Dataset(source=path)
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise DataError(f"JSON parse failed: {exc}") from exc
    rows = payload.get("sales") if isinstance(payload, dict) else payload
    if rows is None and isinstance(payload, dict):
        rows = [payload]
    if not isinstance(rows, list):
        raise DataError("JSON must be an array of objects or {\"sales\": [...]}.")
    if rows:
        _check_columns({str(key).strip().lower() for key in rows[0]})

    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            dataset.issues.append(Issue(row=index, message="row is not an object.", severity="error"))
            continue
        try:
            dataset.sales.append(build_sale(row, index))
        except ValueError as exc:
            dataset.issues.append(Issue(row=index, message=str(exc), severity="error"))
    return dataset


def load_sales(path: str | Path) -> Dataset:
    path = Path(path)
    if not path.exists():
        raise DataError(f"file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        dataset = load_csv(path)
    elif suffix == ".json":
        dataset = load_json(path)
    else:
        raise DataError(f"unsupported format: {suffix} (.csv or .json)")

    if not dataset.sales:
        raise DataError("no readable sales rows found. Check the column names and values.")
    dataset.sales.sort(key=lambda sale: (sale.date, sale.store, sale.product))
    return dataset
