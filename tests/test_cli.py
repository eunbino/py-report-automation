from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SAMPLE = REPO_ROOT / "data" / "sales_2026.csv"


def run_cli(*args):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-m", "reportkit", *args],
        cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=90,
    )


def test_summary_output():
    result = run_cli("summary", "--data", str(SAMPLE))
    assert result.returncode == 0, result.stderr
    assert "매출 리포트 요약" in result.stdout
    assert "총매출" in result.stdout
    assert "상위 상품" in result.stdout


def test_anomalies_json():
    result = run_cli("anomalies", "--data", str(SAMPLE), "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    kinds = {item["kind"] for item in payload}
    assert {"revenue_spike", "revenue_drop", "duplicate", "zero_price"} <= kinds
    assert all(item["label"] in ("높음", "보통", "낮음") for item in payload)


def test_report_markdown_to_file(tmp_path):
    out = tmp_path / "report.md"
    result = run_cli("report", "--data", str(SAMPLE), "--out", str(out), "--generated-at", "2026-12-10 20:30")
    assert result.returncode == 0, result.stderr
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# 매출 리포트")
    assert "2026-12-10 20:30" in text


def test_report_html_auto_format(tmp_path):
    out = tmp_path / "report.html"
    result = run_cli("report", "--data", str(SAMPLE), "--out", str(out))
    assert result.returncode == 0, result.stderr
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")


def test_missing_file_exit_code(tmp_path):
    result = run_cli("summary", "--data", str(tmp_path / "nope.csv"))
    assert result.returncode == 2
    assert "not found" in result.stderr


def test_broken_data_exit_code(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,store\n2026-12-01,강남점\n", encoding="utf-8")
    result = run_cli("summary", "--data", str(bad))
    assert result.returncode == 2
    assert "missing required column" in result.stderr


def test_report_stdout_when_no_out():
    result = run_cli("report", "--data", str(SAMPLE), "--format", "md")
    assert result.returncode == 0
    assert result.stdout.startswith("# 매출 리포트")
