"""Measure host resources without starting or stopping jobs."""

import shutil
from dataclasses import dataclass
from typing import Literal

import psutil

from .config import Settings


@dataclass(frozen=True)
class Snapshot:
    total_bytes: int | None
    available_bytes: int | None
    memory_percent: float | None
    disk_free_bytes: int | None
    logical_cpus: int | None
    physical_cpus: int | None
    cpu_percent: float | None


def inspect_resources(settings: Settings, *, measure_cpu: bool = False) -> Snapshot:
    """Only sample CPU over a blocking interval when requested."""
    unavailable = (OSError, psutil.Error, NotImplementedError)
    disk: int | None
    total: int | None
    available: int | None
    percent: float | None
    try:
        mem = psutil.virtual_memory()
        total, available, percent = mem.total, mem.available, mem.percent
    except unavailable:
        total = available = percent = None
    try:
        disk = shutil.disk_usage(settings.project_root).free
    except unavailable:
        disk = None
    try:
        logical = psutil.cpu_count()
        physical = psutil.cpu_count(logical=False)
        cpu = psutil.cpu_percent(interval=0.2) if measure_cpu else None
    except unavailable:
        logical = physical = cpu = None
    return Snapshot(total, available, percent, disk, logical, physical, cpu)


@dataclass(frozen=True)
class Decision:
    operation: str
    snapshot: Snapshot
    min_memory_mib: int
    min_disk_mib: int
    max_threads: int
    max_jobs: int
    reasons: tuple[str, ...]
    actions: tuple[str, ...]

    @property
    def permitted(self) -> bool:
        return not self.reasons


def evaluate(
    settings: Settings,
    operation: Literal["dataset", "training", "tuning", "shap", "research"],
    snapshot: Snapshot | None = None,
) -> Decision:
    """Check minimum reserves. Callers still need admission locking and runtime limits."""
    state = snapshot or inspect_resources(settings)
    reasons = []
    actions = []
    for name, value, limit, action in (
        (
            "RAM",
            state.available_bytes,
            settings.min_memory_mib,
            "Defer until more RAM is available.",
        ),
        (
            "disk",
            state.disk_free_bytes,
            settings.min_disk_mib,
            "Check project disk capacity before retrying.",
        ),
    ):
        if value is None:
            reasons.append(f"{name} measurement unavailable")
            actions.append(f"Restore {name} monitoring and retry.")
        elif value < limit * 1024**2:
            reasons.append(f"{name} below {limit} MiB")
            actions.append(action)
    return Decision(
        operation,
        state,
        settings.min_memory_mib,
        settings.min_disk_mib,
        settings.max_training_threads,
        settings.max_concurrent_training_jobs,
        tuple(reasons),
        tuple(actions),
    )


def thread_environment(settings: Settings) -> dict[str, str]:
    """Pass these overrides to a future worker before importing numerical libraries."""
    return {
        key: str(settings.max_training_threads)
        for key in (
            "OMP_NUM_THREADS",
            "OPENBLAS_NUM_THREADS",
            "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS",
        )
    }
