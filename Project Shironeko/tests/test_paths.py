"""The paths module is the one thing every other module depends on -- test it."""

from __future__ import annotations

from shironeko import paths


def test_project_root_resolves() -> None:
    """PROJECT_ROOT must point at the folder holding data/ and src/, not src/ itself."""
    assert (paths.PROJECT_ROOT / "src").is_dir()
    assert (paths.PROJECT_ROOT / "data").is_dir()


def test_data_dirs_exist() -> None:
    for d in (paths.RAW_DATA, paths.INTERIM_DATA, paths.PROCESSED_DATA, paths.EXTERNAL_DATA):
        assert d.is_dir(), f"missing: {d}"


def test_output_dirs_exist() -> None:
    for d in (paths.MODELS, paths.FIGURES, paths.CONFIGS, paths.LOGS):
        assert d.is_dir(), f"missing: {d}"
