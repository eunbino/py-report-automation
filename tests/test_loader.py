from __future__ import annotations

from pathlib import Path

import pytest

from reportkit import loader
from reportkit.loader import DataError, load_sales, parse_date, parse_int

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE = REPO_ROOT / "data" / "sales_2026.csv"


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_load_sample_file():
    dataset = load_sales(SAMPLE)
    assert len(dataset.sales) == 1296
    assert len(dataset.issues) == 1
    assert dataset.start.isoformat() == "2026-09-01"
    assert dataset.end.isoformat() == "2026-11-30"
    assert dataset.stores == ["강남점", "홍대점"]


def test_parse_date_formats():
    assert parse_date("2026-12-10").isoformat() == "2026-12-10"
    assert parse_date("2026/12/10").isoformat() == "2026-12-10"
    assert parse_date("2026.12.10").isoformat() == "2026-12-10"
    with pytest.raises(ValueError):
        parse_date("12월 10일")


def test_parse_int_handles_separators_and_won():
    assert parse_int("1,200", "수량") == 1200
    assert parse_int("4500원", "단가") == 4500
    with pytest.raises(ValueError):
        parse_int("1.5", "수량")
    with pytest.raises(ValueError):
        parse_int("", "수량")


def test_korean_headers(tmp_path):
    path = write(
        tmp_path,
        "sales.csv",
        "날짜,매장,카테고리,상품,수량,단가\n"
        "2026-12-01,강남점,커피,아메리카노,3,4500\n",
    )
    dataset = load_sales(path)
    assert dataset.ok
    sale = dataset.sales[0]
    assert sale.amount == 13500
    assert sale.category == "커피"


def test_bad_rows_become_issues(tmp_path):
    path = write(
        tmp_path,
        "sales.csv",
        "date,store,category,product,qty,unit_price\n"
        "2026-12-01,강남점,커피,아메리카노,3,4500\n"
        "2026-12-02,강남점,커피,라떼,,5000\n"
        "어제,홍대점,커피,라떼,2,5000\n",
    )
    dataset = load_sales(path)
    assert len(dataset.sales) == 1
    assert len(dataset.issues) == 2
    assert dataset.issues[0].row == 3
    assert "수량" in dataset.issues[0].message
    assert dataset.issues[1].row == 4


def test_missing_columns_rejected(tmp_path):
    path = write(tmp_path, "sales.csv", "date,store\n2026-12-01,강남점\n")
    with pytest.raises(DataError) as excinfo:
        load_sales(path)
    assert "missing required column" in str(excinfo.value)


def test_json_input(tmp_path):
    path = write(
        tmp_path,
        "sales.json",
        '{"sales": [{"date": "2026-12-01", "store": "강남점", "category": "커피",'
        ' "product": "라떼", "qty": 2, "unit_price": 5000}]}',
    )
    dataset = load_sales(path)
    assert dataset.sales[0].amount == 10000


def test_missing_file_and_extension(tmp_path):
    with pytest.raises(DataError):
        load_sales(tmp_path / "nope.csv")
    path = write(tmp_path, "sales.txt", "hello")
    with pytest.raises(DataError):
        load_sales(path)


def test_file_without_usable_rows(tmp_path):
    path = write(tmp_path, "sales.csv", "date,store,category,product,qty,unit_price\n")
    with pytest.raises(DataError) as excinfo:
        load_sales(path)
    assert "no readable sales rows" in str(excinfo.value)
