"""``reportkit`` command line: summary, anomalies, report."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Sequence

from . import loader
from .aggregate import breakdown, format_pct, format_won, kpis, top_products, weekday_profile
from .anomalies import Anomaly, detect
from .loader import DataError
from .models import Dataset
from .render import render_html, render_markdown

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = REPO_ROOT / "data" / "sales_2026.csv"


def parse_generated_at(value: str) -> datetime:
    if not value:
        return datetime.now().replace(second=0, microsecond=0)
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def load_dataset(path: str) -> Dataset:
    try:
        return loader.load_sales(path)
    except DataError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        raise SystemExit(2)


def _anomaly_json(anomaly: Anomaly) -> dict[str, object]:
    return {
        "kind": anomaly.kind,
        "severity": anomaly.severity,
        "label": anomaly.label,
        "title": anomaly.title,
        "detail": anomaly.detail,
        "date": anomaly.date.isoformat() if anomaly.date else None,
        "value": anomaly.value,
    }


def cmd_summary(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.data)
    summary = kpis(dataset.sales)
    change = "—" if summary.change_pct is None else format_pct(summary.change_pct)

    print(f"\n매출 리포트 요약 · {summary.first_day} ~ {summary.last_day} ({summary.days}일)")
    print(f"데이터: {dataset.source} · 판매 {len(dataset.sales):,}행 · 오류 {len(dataset.issues)}행\n")
    rows = [
        ("총매출", format_won(summary.revenue)),
        ("판매 건수", f"{summary.transactions:,}건"),
        ("판매 수량", f"{summary.items:,}개"),
        ("객단가", format_won(summary.avg_order)),
        ("전·후반 변화", change),
    ]
    width = max(len(label) for label, _ in rows)
    for label, value in rows:
        print(f"  {label.ljust(width)}  {value}")

    print("\n  매장별")
    for row in breakdown(dataset.sales, "store"):
        print(f"    {row.name:<10} {format_won(row.revenue):>14}  {row.share * 100:5.1f}%")

    print("\n  상위 상품")
    for index, row in enumerate(top_products(dataset.sales, args.top), start=1):
        print(f"    {index}. {row.name:<14} {format_won(row.revenue):>14}  {row.share * 100:5.1f}%")

    print("\n  요일별 평균")
    print("    " + " · ".join(f"{day} {format_won(value)}" for day, value in weekday_profile(dataset.sales)))
    print()
    return 0


def cmd_anomalies(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.data)
    found = detect(dataset.sales, dataset.issues)
    if args.json:
        print(json.dumps([_anomaly_json(item) for item in found], ensure_ascii=False, indent=2))
        return 0
    print(f"\n이상 징후 {len(found)}건 · {dataset.start} ~ {dataset.end}\n")
    if not found:
        print("  발견된 이상 징후가 없습니다.\n")
        return 0
    for anomaly in found:
        mark = {"high": "!!", "medium": "!", "low": "·"}[anomaly.severity]
        print(f"  {mark} [{anomaly.label}] {anomaly.title}")
        print(f"     {anomaly.detail}")
    print()
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.data)
    found = detect(dataset.sales, dataset.issues)
    generated_at = args.generated_at or datetime.now().replace(second=0, microsecond=0)

    fmt = args.format
    if fmt == "auto":
        fmt = "html" if args.out and str(args.out).lower().endswith((".html", ".htm")) else "md"

    content = render_html(dataset, found, generated_at) if fmt == "html" else render_markdown(dataset, found, generated_at)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(content, encoding="utf-8")
        print(f"{fmt.upper()} 리포트를 {out} 에 저장했습니다. (이상 징후 {len(found)}건)")
    else:
        print(content)
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", default=str(DEFAULT_DATA), help="path to the sales CSV/JSON file")
    common.add_argument("--top", type=int, default=5, help="number of top products (default 5)")

    parser = argparse.ArgumentParser(
        prog="reportkit",
        description="Aggregate CSV/JSON sales data, detect anomalies and render a Markdown/HTML report (demo)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_summary = sub.add_parser("summary", parents=[common], help="print KPIs to the terminal")
    p_summary.set_defaults(func=cmd_summary)

    p_anomalies = sub.add_parser("anomalies", parents=[common], help="list detected anomalies")
    p_anomalies.add_argument("--json", action="store_true", help="print JSON")
    p_anomalies.set_defaults(func=cmd_anomalies)

    p_report = sub.add_parser("report", parents=[common], help="render a Markdown or HTML report")
    p_report.add_argument("--out", help="output path (.md/.html)")
    p_report.add_argument("--format", choices=["auto", "md", "html"], default="auto", help="output format")
    p_report.add_argument("--generated-at", type=parse_generated_at, help="generated-at timestamp (e.g. '2026-12-10 20:30')")
    p_report.set_defaults(func=cmd_report)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
