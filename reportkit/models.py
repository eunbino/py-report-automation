"""Data types shared by the report toolkit."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path


@dataclass(frozen=True)
class Sale:
    """One sales row, already validated and normalised."""

    date: date
    store: str
    category: str
    product: str
    qty: int
    unit_price: int

    @property
    def amount(self) -> int:
        return self.qty * self.unit_price

    @property
    def is_return(self) -> bool:
        return self.qty < 0

    def key(self) -> tuple:
        return (self.date, self.store, self.category, self.product, self.qty, self.unit_price)


@dataclass(frozen=True)
class Issue:
    """A data quality problem found while reading the file."""

    row: int | None
    message: str
    severity: str = "warning"  # warning | error

    def __str__(self) -> str:  # pragma: no cover - display helper
        location = f"{self.row}행" if self.row else "파일 전체"
        return f"[{self.severity}] {location}: {self.message}"


@dataclass
class Dataset:
    sales: list[Sale] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    source: Path | None = None

    @property
    def ok(self) -> bool:
        return bool(self.sales)

    @property
    def start(self) -> date | None:
        return min((sale.date for sale in self.sales), default=None)

    @property
    def end(self) -> date | None:
        return max((sale.date for sale in self.sales), default=None)

    @property
    def stores(self) -> list[str]:
        return sorted({sale.store for sale in self.sales})


class DataError(ValueError):
    """The file cannot be used at all (missing columns, unreadable JSON)."""
