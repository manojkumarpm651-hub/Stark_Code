# ruff: noqa: E501
"""The cycle store: what each cycle used and said, kept where the team chooses (component C-8).

The project's run ledger (shironeko.runs) records what each pipeline run produced. A team running
the tool needs the same for its own cycles, and one thing more: months later, whether the
invoices on each list were in fact paid late. That join is the only way a team can see whether
the list works on its own book, and the only way the trial (C-9) can be analysed at all.

A store is a folder the team keeps wherever they choose, never inside this repository, so a
team's ledger cannot be committed by accident:

  store.json                      the settings in force: thresholds with their sources, the objective, retention
  model/                          the current trees and calibrator, with when each was fitted and on what
  cycles/<cycle_id>/cycle.json    the sealed record of one cycle
  cycles/<cycle_id>/list.parquet  every row the team was given that cycle
  contacts/                       the contact logs the team adds, one per cycle
  outputs/<cycle_id>/             worklist.csv, worklist.xlsx, run_report.txt, run_report.json

Append-only. A cycle's record and list are written once and sealed. The same export run twice is
refused rather than recorded as a second cycle (FL-6), and a list is deleted only once it is past
the retention period and every outcome on it has joined (FL-10).

    from shironeko.cycles import CycleStore
    store = CycleStore(Path("D:/collections/store"))
    cycle = store.begin(as_of, export_path)
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from shironeko.data.guards import matured_outcomes
from shironeko.models.late_payment import LatePaymentModel
from shironeko.paths import PARQUET_COMPRESSION, PROJECT_ROOT
from shironeko.schedule import default_settings, settings_in_force

STORE_FILE = "store.json"
LOCK_FILE = "LOCK"
# A lock older than this is reported as stale, never cleared by the tool itself.
STALE_LOCK_HOURS = 24
LIST_FILE = "list.parquet"
CYCLE_FILE = "cycle.json"
JOINED_FILE = "joined.json"


class StoreError(RuntimeError):
    """The store refused something, and says why."""


class SealedCycleError(StoreError):
    """Something tried to write to a cycle that is already sealed."""


class StoreBusyError(StoreError):
    """A cycle is already running on this store (FL-19): a second is refused, naming the first."""

    def __init__(self, holder: dict[str, Any], stale: bool) -> None:
        self.holder = holder
        self.stale = stale
        since = holder.get("since", "an unknown time")
        what = holder.get("cycle") or "a cycle"
        super().__init__(
            f"{what} has held this store since {since}"
            + (
                " -- over a day, so it is stale: a run that stopped part-way left it. Only the store's administrator should remove LOCK from the store's folder, once sure no cycle is running."
                if stale
                else ". Wait for it to finish; two cycles at once would seal records neither could untangle."
            )
        )


class DuplicateExportError(StoreError):
    """The store already holds a cycle for an export with this digest."""

    def __init__(self, cycle_id: str, digest: str):
        self.cycle_id, self.digest = cycle_id, digest
        super().__init__(
            f"this export (sha256 {digest[:12]}...) was already run as cycle {cycle_id}. Running "
            "it again would record its invoices twice; that cycle's outputs are written again "
            "instead."
        )


def repository_root() -> Path:
    """The repository this package was installed from, if it was; the project folder otherwise."""
    for p in (PROJECT_ROOT, *PROJECT_ROOT.parents):
        if (p / ".git").exists():
            return p
    return PROJECT_ROOT


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _write_json(path: Path, doc: dict[str, Any]) -> None:
    path.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")


@dataclass
class Cycle:
    """One run of the tool on one export, open until it is closed and sealed for good."""

    store: CycleStore
    cycle_id: str
    as_of: pd.Timestamp
    ledger_sha256: str
    ledger_name: str
    opened_at: str = field(default_factory=_now)
    sealed: bool = False
    _record: dict[str, Any] = field(default_factory=dict)

    @property
    def dir(self) -> Path:
        return self.store.root / "cycles" / self.cycle_id

    def _open(self) -> None:
        if self.sealed:
            raise SealedCycleError(f"cycle {self.cycle_id} is sealed and is never rewritten")

    def record(
        self,
        decision: dict[str, Any],
        monitor: dict[str, Any] | None,
        model_id: str | None,
        calibrator_cohort: dict[str, Any] | None,
        **extra: Any,
    ) -> None:
        """What this cycle used: C-10's decision, the checks' readings, the model and calibrator."""
        self._open()
        self._record.update(
            decision=decision,
            monitor=monitor,
            model_id=model_id,
            calibrator_cohort=calibrator_cohort,
            **extra,
        )

    def save_list(self, worklist: pd.DataFrame) -> Path:
        """Every row the team was given. Written once."""
        self._open()
        p = self.dir / LIST_FILE
        if p.exists():
            raise SealedCycleError(f"cycle {self.cycle_id} already holds its list")
        worklist.to_parquet(p, index=False, compression=PARQUET_COMPRESSION)
        self._record["list_rows"] = int(len(worklist))
        return p

    def close(self) -> dict[str, Any]:
        """Seal the cycle. From here on it is read, never written."""
        self._open()
        rec = {
            "cycle_id": self.cycle_id,
            "as_of": str(pd.Timestamp(self.as_of).date()),
            "ledger_sha256": self.ledger_sha256,
            "ledger_name": self.ledger_name,
            "opened_at": self.opened_at,
            "sealed_at": _now(),
            "sealed": True,
            "list_rows": self._record.pop("list_rows", 0),
            **self._record,
        }
        _write_json(self.dir / CYCLE_FILE, rec)
        self.sealed = True
        self.store._records = None  # a new sealed record: the store reads its records again
        return rec


class CycleStore:
    """A store the team keeps wherever they choose, outside this repository."""

    def __init__(self, root: Path | str, *, settings: dict[str, Any] | None = None):
        root = Path(root).expanduser().resolve()
        repo = repository_root().resolve()
        if root == repo or repo in root.parents:
            raise StoreError(
                f"{root} is inside the repository at {repo}. A store holds a team's ledger, and "
                "inside the repository it could be committed by accident; choose a folder outside it."
            )
        self.root = root
        for sub in ("model", "cycles", "contacts", "outputs"):
            (root / sub).mkdir(parents=True, exist_ok=True)
        f = root / STORE_FILE
        if not f.exists():
            defaults = default_settings()
            for k, v in (settings or {}).items():
                defaults[k] = {**defaults[k], "value": v.get("value") if isinstance(v, dict) else v}
            _write_json(f, {"created": _now(), "settings": defaults})
        elif settings:
            raise StoreError("this store already has its settings; change them in store.json")
        self.settings = settings_in_force(self._stored_settings())
        # the sealed records' text, read once: a cycle consults them five times, and a sealed
        # record is never rewritten, so the only change is a new one -- which close() announces
        self._records: list[str] | None = None

    # ---------------------------------------------------------------- settings
    def _stored_settings(self) -> dict[str, Any]:
        doc = json.loads((self.root / STORE_FILE).read_text(encoding="utf-8"))
        return {k: v for k, v in doc.get("settings", {}).items()}

    def value(self, name: str) -> Any:
        return self.settings[name]["value"]

    # ---------------------------------------------------------------- the lock (FL-19)
    def lock_holder(self) -> dict[str, Any] | None:
        """Who holds the store's lock, and since when -- or None when no cycle is running."""
        f = self.root / LOCK_FILE
        if not f.exists():
            return None
        try:
            holder = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            holder = {"cycle": "an unreadable lock", "since": ""}
        try:
            age = datetime.now(UTC) - datetime.fromisoformat(str(holder.get("since")))
            holder["stale"] = age.total_seconds() > STALE_LOCK_HOURS * 3600
        except (TypeError, ValueError):
            holder["stale"] = False
        return holder

    @contextmanager
    def lock(self, what: str):
        """Hold the store for one cycle, from its start until it is sealed or fails. A second
        cycle meanwhile is refused, naming the first; the lock is released however the cycle ends."""
        f = self.root / LOCK_FILE
        try:
            fd = os.open(f, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            holder = self.lock_holder() or {}
            raise StoreBusyError(holder, bool(holder.get("stale"))) from None
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"cycle": what, "since": _now(), "pid": os.getpid()}, fh)
        try:
            yield
        finally:
            f.unlink(missing_ok=True)

    # ---------------------------------------------------------------- cycles
    def begin(
        self,
        as_of: pd.Timestamp,
        ledger_path: Path | str | None = None,
        *,
        digest: str | None = None,
        name: str | None = None,
    ) -> Cycle:
        """Open a cycle named by its date and the export's digest; refuse an export already run.

        The digest is the export file's sha256, or -- for a replay that has no file per cycle --
        one the caller computed from what it replayed.
        """
        if digest is None:
            if ledger_path is None:
                raise StoreError("a cycle needs the export it read, or that export's digest")
            digest = sha256_of(Path(ledger_path))
        name = name or (Path(ledger_path).name if ledger_path is not None else "replayed")
        held = self.find_digest(digest)
        if held:
            raise DuplicateExportError(held, digest)
        as_of = pd.Timestamp(as_of)
        cycle_id = f"{as_of:%Y-%m-%d}-{digest[:8]}"
        d = self.root / "cycles" / cycle_id
        if d.exists():
            # an unsealed folder is what a crashed run leaves; it recorded nothing
            shutil.rmtree(d)
        d.mkdir(parents=True)
        return Cycle(self, cycle_id, as_of, digest, name)

    def cycles(self) -> list[dict[str, Any]]:
        """Every sealed cycle's record, oldest first."""
        if self._records is None:
            texts = [
                f.read_text(encoding="utf-8")
                for f in (self.root / "cycles").glob(f"*/{CYCLE_FILE}")
            ]
            keys = [(r["as_of"], r["sealed_at"]) for r in map(json.loads, texts)]
            self._records = [texts[i] for i in sorted(range(len(texts)), key=keys.__getitem__)]
        # Parsed afresh on every call, exactly as reading the files was, so a caller that edits
        # what it is given cannot edit what the next one reads. A deep copy of parsed records did
        # the same at 1.8 times the cost, and in a 43-cycle replay it is read some 250 times.
        return [json.loads(t) for t in self._records]

    def find_digest(self, digest: str) -> str | None:
        return next((r["cycle_id"] for r in self.cycles() if r["ledger_sha256"] == digest), None)

    def record_of(self, cycle_id: str) -> dict[str, Any]:
        return json.loads(
            (self.root / "cycles" / cycle_id / CYCLE_FILE).read_text(encoding="utf-8")
        )

    def list_of(self, cycle_id: str) -> pd.DataFrame | None:
        p = self.root / "cycles" / cycle_id / LIST_FILE
        return pd.read_parquet(p) if p.exists() else None

    def last_decision(self) -> dict[str, Any] | None:
        recs = [r for r in self.cycles() if r.get("decision")]
        return recs[-1]["decision"] if recs else None

    def outputs_dir(self, name: str) -> Path:
        d = self.root / "outputs" / name
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ---------------------------------------------------------------- the model
    def save_model(self, model: LatePaymentModel, info: dict[str, Any]) -> None:
        model.save(self.root / "model" / "model.joblib")
        _write_json(self.root / "model" / "model.json", info)

    def latest_model(self) -> tuple[LatePaymentModel, dict[str, Any]] | None:
        """The model and calibrator the next cycle starts from, or None before the first."""
        p = self.root / "model" / "model.joblib"
        if not p.exists():
            return None
        info = json.loads((self.root / "model" / "model.json").read_text(encoding="utf-8"))
        return LatePaymentModel.load(p), info

    # ---------------------------------------------------------------- outcomes
    def join_outcomes(
        self, ledger: pd.DataFrame, maturity_days: int, *, as_of: pd.Timestamp | None = None
    ) -> pd.DataFrame:
        """Every past list's rows with the outcomes that have matured since.

        An outcome joins only once its invoice is ``maturity_days`` past its due date; before
        that it is unknown, not on time. An invoice the export no longer carries stays unknown.
        A cycle whose every row has an outcome is marked as fully joined, which is what lets
        retention prune its list.
        """
        if as_of is None:
            as_of = pd.to_datetime(pd.Series([ledger.pay_dt.max(), ledger.inv_dt.max()])).max()
        as_of = pd.Timestamp(as_of)
        frames = []
        for rec in self.cycles():
            lst = self.list_of(rec["cycle_id"])
            if lst is None or lst.empty:
                continue
            frames.append(
                lst.assign(cycle_id=rec["cycle_id"], cycle_as_of=pd.Timestamp(rec["as_of"]))
            )
        if not frames:
            return pd.DataFrame(
                columns=[
                    "cycle_id",
                    "cycle_as_of",
                    "invoice_id",
                    "customer_id",
                    "rank",
                    "p_late",
                    "outcome",
                    "late",
                    "days_late",
                ]
            )
        lists = pd.concat(frames, ignore_index=True)
        known = matured_outcomes(ledger, as_of, maturity_days)[["invoice_id", "late", "days_late"]]
        present = set(ledger.invoice_id.astype(str))
        out = lists.drop(columns=[c for c in ("late", "days_late") if c in lists.columns]).merge(
            known, on="invoice_id", how="left"
        )
        out["outcome"] = np.select(
            [out.late == 1, out.late == 0], ["late", "paid"], default="unknown"
        )
        out["in_export"] = out.invoice_id.astype(str).isin(present)
        for cid, g in out.groupby("cycle_id"):
            if (g.outcome != "unknown").all():
                f = self.root / "cycles" / cid / JOINED_FILE
                if not f.exists():
                    _write_json(
                        f,
                        {
                            "fully_joined_as_of": str(as_of.date()),
                            "rows": int(len(g)),
                            "late": int((g.outcome == "late").sum()),
                            "maturity_days": int(maturity_days),
                        },
                    )
        return out

    def prune(self, as_of: pd.Timestamp) -> list[str]:
        """Delete lists past retention whose outcomes have all joined; return their cycle ids."""
        keep = int(self.value("retention_days"))
        pruned = []
        for rec in self.cycles():
            d = self.root / "cycles" / rec["cycle_id"]
            if not (d / LIST_FILE).exists() or not (d / JOINED_FILE).exists():
                continue
            if (pd.Timestamp(as_of) - pd.Timestamp(rec["as_of"])).days <= keep:
                continue
            (d / LIST_FILE).unlink()
            joined = json.loads((d / JOINED_FILE).read_text(encoding="utf-8"))
            _write_json(
                d / JOINED_FILE, {**joined, "list_pruned_as_of": str(pd.Timestamp(as_of).date())}
            )
            out_dir = self.root / "outputs" / rec["cycle_id"]
            if out_dir.exists():
                shutil.rmtree(out_dir)
            pruned.append(rec["cycle_id"])
        return pruned

    # ---------------------------------------------------------------- housekeeping
    def contact_logs(self) -> list[Path]:
        return sorted(
            p for p in (self.root / "contacts").iterdir() if p.suffix.lower() in (".csv", ".xlsx")
        )

    def size_bytes(self) -> int:
        return sum(p.stat().st_size for p in self.root.rglob("*") if p.is_file())

    def describe(self) -> dict[str, Any]:
        """Where the store is and how large: every run report states both (FL-10)."""
        size = self.size_bytes()
        return {
            "location": str(self.root),
            "size_bytes": size,
            "size": f"{size / 1e6:.1f} MB" if size >= 1e5 else f"{size / 1e3:.0f} kB",
            "cycles": len(self.cycles()),
            "lists_held": sum(1 for _ in (self.root / "cycles").glob(f"*/{LIST_FILE}")),
            "retention_days": self.value("retention_days"),
        }


__all__ = [
    "CycleStore",
    "Cycle",
    "DuplicateExportError",
    "LOCK_FILE",
    "StoreBusyError",
    "SealedCycleError",
    "StoreError",
    "repository_root",
    "sha256_of",
]
