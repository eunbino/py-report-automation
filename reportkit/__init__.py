"""reportkit — CSV/JSON 매출 데이터 집계·이상치 탐지·리포트 자동 생성 툴킷 (데모)."""

from .aggregate import kpis
from .anomalies import detect
from .loader import load_sales
from .render import render_html, render_markdown

__version__ = "1.0.0"
__all__ = ["detect", "kpis", "load_sales", "render_html", "render_markdown", "__version__"]
