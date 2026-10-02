"""Shironeko -- predicting which invoices will be paid late, and ordering a collections list.

Submodules follow the pipeline order:
    data     -- validated, cached loaders and their pandera schemas
    features -- known-at-time history features, for registers and for due-date ledgers
    synth    -- a synthetic B2B ledger calibrated to what the registers measure
    models   -- the calibrated late-payment model and the work list built from it

Evaluation and plotting live in scripts/, one script per pipeline stage, because each stage
writes a JSON that the documents are generated from. There is no evaluation or visualization
package: the two that existed held nothing but docstrings and were removed.
"""

__version__ = "0.1.0"

from shironeko import paths

__all__ = ["paths", "__version__"]
