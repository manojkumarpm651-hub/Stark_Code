"""Canonical project paths.

Import these instead of hardcoding relative paths -- notebooks run from a different
working directory than scripts, and relative paths silently break between the two.

    from shironeko.paths import RAW_DATA, PROCESSED_DATA
    df = pd.read_csv(RAW_DATA / "dataset.csv")
"""

from __future__ import annotations

from pathlib import Path

# paths.py -> shironeko/ -> src/ -> project root
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DATA = PROJECT_ROOT / "data"
RAW_DATA = DATA / "raw"  # immutable -- never write here
INTERIM_DATA = DATA / "interim"  # partially processed, regenerable
PROCESSED_DATA = DATA / "processed"  # model-ready, regenerable
EXTERNAL_DATA = DATA / "external"  # third-party sources

MODELS = PROJECT_ROOT / "models"
REPORTS = PROJECT_ROOT / "reports"
FIGURES = REPORTS / "figures"
CONFIGS = PROJECT_ROOT / "configs"
LOGS = PROJECT_ROOT / "logs"
NOTEBOOKS = PROJECT_ROOT / "notebooks"
REFERENCES = PROJECT_ROOT / "references"

__all__ = [
    "PROJECT_ROOT",
    "DATA",
    "RAW_DATA",
    "INTERIM_DATA",
    "PROCESSED_DATA",
    "EXTERNAL_DATA",
    "MODELS",
    "REPORTS",
    "FIGURES",
    "CONFIGS",
    "LOGS",
    "NOTEBOOKS",
    "REFERENCES",
]
