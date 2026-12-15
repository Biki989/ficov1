"""FICO sampling engine — reproducible probability sample selection.

Deterministic selection: resource IDs are sorted, then a NumPy PCG64 generator
seeded by the design seed draws without replacement per stratum. Identical
frame + allocations + seed always reproduce the identical sample (mandate §8.4).

Inclusion probability for equal-probability selection within stratum h:
    π_i = n_h / N_h        and the design weight is w_i = N_h / n_h = 1/π_i.
"""
from __future__ import annotations

import hashlib
import json
import math

import numpy as np

from .statistics import EstimationError, allocate_sizes

SELECTION_ALGORITHM = "pcg64-srswor-v1"

__all__ = ["SamplingError", "validate_allocations", "select_sample",
           "assign_rotation_groups", "design_hash", "resolve_allocation"]


class SamplingError(EstimationError):
    pass


def validate_allocations(
    strata_members: dict[str, list[str]],
    n_h: dict[str, int],
    min_per_stratum: int = 2,
) -> None:
    """Reject invalid designs early (mandate: reject impossible sample sizes)."""
    if not strata_members:
        raise SamplingError("frame has no eligible resources")
    for label, members in strata_members.items():
        ids = list(members)
        N = len(ids)
        if len(set(ids)) != N:
            raise SamplingError(f"stratum '{label}': duplicate resource IDs in frame")
        if label not in n_h:
            raise SamplingError(f"stratum '{label}' has no allocation")
        n = n_h[label]
        if not isinstance(n, int) or n < 0:
            raise SamplingError(f"stratum '{label}': sample size must be a non-negative integer")
        if N == 0:
            raise SamplingError(f"stratum '{label}' is empty")
        if n > N:
            raise SamplingError(
                f"stratum '{label}': n_h={n} exceeds stratum population N_h={N}")
        if 0 < n < min(min_per_stratum, N) and n != N:
            raise SamplingError(
                f"stratum '{label}': n_h={n} is below the minimum {min_per_stratum}; "
                "variance would be unknowable")
    missing = set(n_h) - set(strata_members)
    if missing:
        raise SamplingError(f"allocations reference unknown strata: {sorted(missing)}")


def select_sample(
    strata_members: dict[str, list[str]],
    n_h: dict[str, int],
    seed: int,
    min_per_stratum: int = 2,
) -> list[dict]:
    """Deterministic SRSWOR selection. Returns rows with π and weight."""
    validate_allocations(strata_members, n_h, min_per_stratum)
    rng = np.random.default_rng(seed)
    out: list[dict] = []
    for label in sorted(strata_members):
        ids = sorted(strata_members[label])
        N = len(ids)
        n = n_h[label]
        if n == 0:
            continue
        if n == N:
            chosen = list(ids)  # census stratum
        else:
            pos = rng.choice(N, size=n, replace=False)
            chosen = [ids[int(p)] for p in sorted(pos)]
        pi = n / N
        w = N / n
        for rid in chosen:
            out.append({
                "resource_id": rid,
                "stratum_label": label,
                "inclusion_probability": pi,
                "sampling_weight": w,
                "status": "in_frame",
            })
    return out


def reserve_sample(
    strata_members: dict[str, list[str]],
    excluded_ids: list[str],
    n_reserve_per_stratum: dict[str, int],
    seed: int,
) -> list[dict]:
    """Deterministic reserve (backup) selection from remaining frame units.

    Reserve units are only activated by an explicitly approved procedure; they
    are never a convenient ad-hoc replacement (mandate §8.4).
    """
    excluded = set(excluded_ids)
    rng = np.random.default_rng(seed + 1)
    out: list[dict] = []
    for label in sorted(strata_members):
        ids = sorted(set(strata_members[label]) - excluded)
        k = n_reserve_per_stratum.get(label, 0)
        if k <= 0 or not ids:
            continue
        k = min(k, len(ids))
        pos = rng.choice(len(ids), size=k, replace=False)
        for rank, p in enumerate(sorted(int(x) for x in pos), start=1):
            out.append({"resource_id": ids[p], "stratum_label": label,
                        "reserve_rank": rank})
    return out


def assign_rotation_groups(
    selections: list[dict],
    group_count: int,
    seed: int,
    method: str = "independent_resample_v1",
) -> list[dict]:
    """Assign rotation groups deterministically.

    Method 'independent_resample_v1': each cycle draws an independent equal-
    probability sample (documented, inclusion probabilities remain n_h/N_h per
    cycle; between-cycle comparisons use cycle-specific designs, not panel
    overlap). Group labels attach a stable panel tag for workload balance only.
    """
    if group_count <= 0:
        return selections
    rng = np.random.default_rng(seed + 2)
    labels = [f"R{i + 1}" for i in range(group_count)]
    for row in selections:
        row["rotation_group"] = labels[int(rng.integers(0, group_count))]
        row["rotation_method"] = method
    return selections


def resolve_allocation(
    strata_members: dict[str, list[str]],
    total_n: int | None,
    method: str,
    target_rse_percent: float | None,
    variance_hints: dict[str, float | None] | None,
    min_per_stratum: int,
    nonresponse_allowance_pct: float,
    observed_values: dict[str, list[float | None]] | None = None,
) -> dict[str, int]:
    """Resolve the per-stratum allocation from either an explicit total or a
    precision target, then inflate by the nonresponse allowance."""
    Ns = [len(v) for v in strata_members.values()]
    labels = list(strata_members.keys())
    if sum(Ns) == 0:
        raise SamplingError("frame is empty")

    if total_n is None:
        if not target_rse_percent:
            raise SamplingError("provide total_n or target_rse_percent")
        from .statistics import StratumInput, required_sample_size_for_rse
        hints = []
        s2h = variance_hints or {}
        s2_list = []
        for label in labels:
            hint = s2h.get(label)
            vals = (observed_values or {}).get(label, [])
            s2_list.append(hint)
            hints.append(StratumInput(label=label, population_n=len(strata_members[label]),
                                      values=vals, variance_hint=hint))
        plan = required_sample_size_for_rse(
            hints, target_rse_percent, allocation_method=method,
            min_per_stratum=min_per_stratum)
        if plan.get("total_sample_n") is None:
            raise SamplingError("precision target unreachable: increase n or relax RSE")
        total_n = int(plan["total_sample_n"])

    base_total = math.ceil(total_n * (1 + nonresponse_allowance_pct / 100.0))
    s2 = None
    if method == "neyman":
        if not variance_hints:
            raise SamplingError("Neyman allocation requires per-stratum variance hints")
        s2 = [float(variance_hints.get(l) or 0.0) for l in labels]
    alloc = allocate_sizes(Ns, base_total, method=method, s2=s2,
                           min_per_stratum=min_per_stratum)
    return dict(zip(labels, alloc))


def design_hash(payload: dict) -> str:
    """Stable SHA-256 of the design payload for auditability."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()
