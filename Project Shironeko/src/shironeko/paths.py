"""Canonical project paths.

Import these instead of hardcoding relative paths -- a script, a document builder and a test
all run from different working directories, and relative paths silently break between them.

    from shironeko.paths import RAW_DATA, PROCESSED_DATA
    df = pd.read_csv(RAW_DATA / "dataset.csv")

Every path here is one something actually writes to or reads from. Paths for directories
nothing used (configs, logs, notebooks, references) were removed rather than left as
scaffolding, because a canonical path that leads nowhere is worse than no path at all.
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

MODELS = PROJECT_ROOT / "models"  # serialised models, regenerable
REPORTS = PROJECT_ROOT / "reports"  # the JSON every document is built from
FIGURES = REPORTS / "figures"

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
]
