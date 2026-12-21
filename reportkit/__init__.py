"""reportkit — aggregate CSV/JSON sales data, flag anomalies and build reports (demo)."""

from .aggregate import kpis
from .anomalies import detect
from .loader import load_sales
from .render import render_html, render_markdown

__version__ = "1.0.0"
__all__ = ["detect", "kpis", "load_sales", "render_html", "render_markdown", "__version__"]
