"""Shared paths and constants for the PesaPap capstone."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "pesapap.db"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

# The date the data was extracted (stated in data/README.md). Later dates are impossible.
EXTRACT_DATE = "2026-10-24"

# Colours used in every chart: grey base, one accent for what matters, red only for problems
INK, MUTED, GREY, ACCENT, ALERT, GOOD = "#222222", "#6B7280", "#C4C9D0", "#1F5FA8", "#D1495B", "#2A9D8F"
