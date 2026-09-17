"""Shironeko -- machine learning project.

Topic and industry are not yet chosen; this package is the skeleton they will fill.

Submodules follow the pipeline order:
    data          -- loading, ingestion, splitting
    features      -- feature engineering and transforms
    models        -- training, prediction, persistence
    evaluation    -- metrics, validation, error analysis
    visualization -- plots and figures
"""

__version__ = "0.1.0"

from shironeko import paths

__all__ = ["paths", "__version__"]
