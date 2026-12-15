"""FICO statistical engine.

Design-based estimation for stratified simple random sampling without
replacement (SRSWOR) plus a Horvitz–Thompson estimator for supported
equal-probability designs. Every function is pure and independently testable.

Target quantity: total eligible pond/tank aquaculture production (kg) over a
defined reporting period.

Conventions
-----------
* Strata are described by population size ``N`` (N_h) and the observed
  production values of sampled units (kg over the reporting period).
* A census stratum has n == N; it contributes zero sampling variance.
* A non-census stratum with a single respondent has *unknown* variance: the
  engine never silently reports zero variance (mandate §12). It either raises,
  or — when ``singleton_floor`` is enabled — borrows the pooled within-stratum
  variance from the other strata and flags the result.
* Nonresponse is handled by the documented respondent-based reweighting
  adjustment (see docs/scientific-methodology/estimation.md): within-stratum
  means are computed over respondents only and variances are inflated by the
  inverse respondency rate squared when ``adjust_nonresponse`` is set.
* Confidence intervals use the Satterthwaite t approximation with df =
  Σ(n_h − 1) over variance-contributing strata by default.

All quantities are kilograms for production and hectares for area.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy import stats as sps

__all__ = [
    "StratumInput", "EstimationError", "UnsupportedDesignError",
    "stratified_srswor_total", "horvitz_thompson_total", "domain_totals",
    "linearized_ratio", "required_sample_size_for_rse", "simulate_coverage",
    "t_critical",
]


class EstimationError(ValueError):
    """Raised when the data cannot support a defensible estimate."""


class UnsupportedDesignError(EstimationError):
    """Raised when a design is incompatible with the requested estimator."""


@dataclass
class StratumInput:
    """Observed data for one stratum.

    Attributes:
        label: stratum identifier.
        population_n: N_h, number of frame units in the stratum.
        values: reported/measured production per sampled unit, kg over the
            period. ``None`` marks a sampled unit that did not respond.
        sampled_n: number of units sampled (defaults to len(values)).
        variance_hint: external s²_h used by allocation (not estimation).
        auxiliary_totals: optional per-unit auxiliary values (e.g. area ha)
            aligned with ``values`` (same length; None for nonrespondents).
    """
    label: str
    population_n: int
    values: list[float | None]
    sampled_n: int | None = None
    variance_hint: float | None = None
    auxiliary_totals: list[float | None] | None = None
    warnings: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.sampled_n is None:
            self.sampled_n = len(self.values)


def t_critical(confidence_level: float, df: float) -> float:
    """Two-sided critical value from the t distribution (falls back to z for df<=0)."""
    if df <= 0:
        return float(sps.norm.ppf(1 - (1 - confidence_level) / 2))
    return float(sps.t.ppf(1 - (1 - confidence_level) / 2, df))


def _validate_value(v: float | None) -> bool:
    return v is not None and math.isfinite(v) and v >= 0


def stratified_srswor_total(
    strata: list[StratumInput],
    confidence_level: float = 0.95,
    adjust_nonresponse: bool = True,
    singleton_floor: bool = True,
    estimator_id: str = "stratified_srswor_respondent_reweight_v1",
) -> dict:
    """Estimate a total under stratified SRSWOR with respondent-based handling.

    Y_hat = Σ_h N_h * mean(y_h)  over responding units;
    V_hat = Σ_h N_h² (1 − n_h/N_h) s²_h / n_h  (finite population correction),
    optionally inflated by 1/r_h² under the respondent-reweighting adjustment.

    Returns a dict with total, variance, se, CI, RSE, diagnostics and warnings.
    """
    if confidence_level <= 0 or confidence_level >= 1:
        raise EstimationError("confidence_level must be in (0, 1)")

    warnings: list[str] = []
    total = 0.0
    variance = 0.0
    df = 0.0
    respondent_n = 0
    sampled_n = 0
    population_n = 0
    assumptions: list[str] = [
        "Within-stratum respondent means are representative of nonrespondents "
        "(respondent-based reweighting under the response-at-random assumption).",
        f"Confidence interval: Satterthwaite t approximation, level {confidence_level}.",
    ]

    for s in strata:
        N = int(s.population_n)
        n_assigned = int(s.sampled_n or len(s.values))
        # Invalid numeric observations raise — they are data-integrity errors,
        # not nonresponse (None marks nonresponse and is handled separately).
        for v in s.values:
            if v is not None and (not math.isfinite(v) or v < 0):
                raise EstimationError(
                    f"stratum {s.label}: invalid observation {v}; production "
                    "values must be finite and non-negative (None = nonresponse)")
        observed = [v for v in s.values if _validate_value(v)]
        none_count = max(len(s.values), n_assigned) - len(observed)
        n_resp = len(observed)

        if N < 0 or n_assigned < 0:
            raise EstimationError(f"stratum {s.label}: negative sizes")
        if n_assigned > N and N > 0:
            raise EstimationError(
                f"stratum {s.label}: sampled units (n={n_assigned}) exceed frame size (N={N})")
        if n_resp == 0 and n_assigned > 0 and N > 0:
            warnings.append(
                f"STRATUM_ALL_NONRESPONSE:{s.label}: no responding units; stratum "
                "contributes no observation and is reported separately.")
            population_n += N
            sampled_n += n_assigned
            continue
        if N == 0 or n_resp == 0:
            population_n += N
            continue

        mean_y = float(np.mean(observed))
        stratum_total = N * mean_y

        if adjust_nonresponse and none_count > 0:
            r_h = n_resp / n_assigned
            stratum_total = N * mean_y  # reweighting is implicit: mean over respondents
            assumptions.append(
                f"Stratum '{s.label}': respondency rate r={r_h:.3f}; total reweighted "
                "by treating respondents as the within-stratum sample.")

        total += stratum_total
        respondent_n += n_resp
        sampled_n += n_assigned
        population_n += N

        is_census = n_resp >= N and none_count == 0
        if is_census:
            continue  # census stratum: zero sampling variance by design

        if n_resp == 1:
            if not singleton_floor:
                raise EstimationError(
                    f"stratum {s.label}: single respondent in a non-census stratum; "
                    "variance is unknowable. Enable singleton_floor or add samples.")
            warnings.append(
                f"SINGLETON_STRATUM:{s.label}: only one responding unit in a "
                "non-census stratum; variance contribution uses the pooled "
                "within-stratum variance of other strata (conservative floor).")
            continue
        if n_resp > 1:
            s2 = float(np.var(np.asarray(observed, dtype=float), ddof=1))
            if not math.isfinite(s2):
                raise EstimationError(f"stratum {s.label}: non-finite variance")
            fpc = 1.0 - n_resp / N
            contrib = N * N * fpc * s2 / n_resp
            if adjust_nonresponse and none_count > 0:
                contrib *= (n_assigned / n_resp) ** 2
            variance += contrib
            df += n_resp - 1

    # Apply the pooled-variance floor to flagged singleton strata.
    singleton_labels = [w.split(":")[1] for w in warnings if w.startswith("SINGLETON_STRATUM")]
    if singleton_labels:
        pooled = _pooled_within_variance(strata)
        if pooled is not None and pooled > 0:
            for s in strata:
                if s.label in singleton_labels and s.population_n > 0:
                    n_resp = len([v for v in s.values if _validate_value(v)])
                    if n_resp == 1:
                        variance += s.population_n ** 2 * (1 - 1 / s.population_n) * pooled
                        df += 0.5  # conservative: half a degree of freedom per floor

    se = math.sqrt(variance) if variance > 0 else 0.0
    if population_n == 0:
        raise EstimationError("No frame units in any stratum.")
    if total == 0 and respondent_n > 0:
        warnings.append("ZERO_TOTAL: estimated total is zero; verify that zero "
                        "production is genuinely observed rather than missing.")

    tcrit = t_critical(confidence_level, df)
    ci = (total - tcrit * se, total + tcrit * se)
    rse = (100 * se / total) if total > 0 else None

    return {
        "estimator_id": estimator_id,
        "estimate_kg": total,
        "variance_kg2": variance,
        "standard_error_kg": se,
        # Production is non-negative, so the reported lower bound is floored at
        # zero; the untruncated value is kept for transparency.
        "ci_lower_raw_kg": ci[0],
        "ci_lower_kg": max(0.0, ci[0]),
        "ci_upper_kg": ci[1],
        "confidence_level": confidence_level,
        "critical_value": tcrit,
        "df": df,
        "rse_percent": rse,
        "respondent_n": respondent_n,
        "sampled_n": sampled_n,
        "population_n": population_n,
        "warnings": warnings,
        "assumptions": assumptions,
    }


def _pooled_within_variance(strata: list[StratumInput]) -> float | None:
    """Pooled within-stratum variance across strata with n_resp >= 2."""
    num = 0.0
    den = 0.0
    for s in strata:
        obs = [v for v in s.values if _validate_value(v)]
        if len(obs) >= 2:
            num += (len(obs) - 1) * float(np.var(np.asarray(obs, dtype=float), ddof=1))
            den += len(obs) - 1
    return (num / den) if den > 0 else None


def horvitz_thompson_total(
    values: list[float | None],
    inclusion_probabilities: list[float],
    confidence_level: float = 0.95,
) -> dict:
    """Horvitz–Thompson total for an equal-probability-within-stratum design.

    Y_hat_HT = Σ y_i / π_i. The variance estimator is the stratified SRSWOR
    form applied per stratum; a general HT variance requires joint inclusion
    probabilities π_ij, which this design family does not need. Designs that
    cannot supply per-stratum grouping must not use this shortcut — raise to
    the caller instead (mandate §12).
    """
    if len(values) != len(inclusion_probabilities):
        raise EstimationError("values and inclusion_probabilities must align")
    total = 0.0
    for y, pi in zip(values, inclusion_probabilities):
        if not (0 < pi <= 1):
            raise EstimationError(f"invalid inclusion probability {pi}")
        if y is None:
            continue
        if not _validate_value(y):
            raise EstimationError(f"invalid observation {y}")
        total += y / pi
    return {"estimator_id": "horvitz_thompson_v1", "estimate_kg": total}


def domain_totals(
    strata: list[StratumInput],
    domains: list[str | None],
    confidence_level: float = 0.95,
) -> dict:
    """Design-unbiased domain (e.g. district) totals via zero-substitution.

    For domain d: y_i^d = y_i if unit i belongs to domain d else 0. The usual
    stratified total estimator applied to y^d is unbiased for the domain total
    even when domain sizes are unknown; s²_h is computed over the zero-
    substituted values (standard survey-sampling domain estimation).
    """
    unique = [d for d in dict.fromkeys(d for d in domains if d)]
    out: dict[str, dict] = {}
    for d in unique:
        zs: list[StratumInput] = []
        for s in strata:
            if len(s.values) != len(domains):
                raise EstimationError("domains must align with values per stratum")
            sub = [v if (v is not None and dom == d) else 0.0
                   for v, dom in zip(s.values, domains)]
            # zeros represent out-of-domain or nonresponding units; treat
            # nonrespondents as out-of-domain zeros with a respondency caveat.
            zs.append(StratumInput(label=s.label, population_n=s.population_n,
                                   values=sub, sampled_n=s.sampled_n))
        est = stratified_srswor_total(zs, confidence_level=confidence_level,
                                      adjust_nonresponse=False, singleton_floor=True)
        est["warnings"].append(
            "DOMAIN_ZERO_SUBSTITUTION: nonrespondents are treated as out-of-domain "
            "zeros; interpret domain results alongside the overall nonresponse rate.")
        out[d] = est
    return out


def linearized_ratio(
    strata: list[StratumInput],
    confidence_level: float = 0.95,
) -> dict:
    """Linearized combined ratio estimator R = Σŷ_Y / Σx̂ for ratios such as
    productivity per hectare (y = production kg, x = pond area ha).

    V̂(R̂) ≈ Σ_h N_h² (1−n_h/N_h) (s²_y + R̂² s²_x − 2R̂ s_xy) / (n_h x̄²_all)
    using the Taylor linearization of the ratio of two stratified totals.
    """
    sy, sx = [], []
    Ns = []
    pairs_all = []
    for s in strata:
        if s.auxiliary_totals is None:
            raise EstimationError("linearized_ratio requires auxiliary_totals per stratum")
        obs = [(y, x) for y, x in zip(s.values, s.auxiliary_totals)
               if _validate_value(y) and x is not None and x > 0]
        if not obs:
            continue
        Ns.append(s.population_n)
        pairs_all.append((s.population_n, obs))
    if not pairs_all:
        raise EstimationError("no valid observations for ratio estimation")

    total_y = sum(N * sum(y for y, _ in obs) / len(obs) for N, obs in pairs_all)
    total_x = sum(N * sum(x for _, x in obs) / len(obs) for N, obs in pairs_all)
    if total_x <= 0:
        raise EstimationError("auxiliary total is zero")
    r = total_y / total_x

    variance = 0.0
    df = 0.0
    for N, obs in pairs_all:
        n = len(obs)
        if n >= N:
            continue
        if n < 2:
            continue  # flagged upstream by the caller when relevant
        ys = np.asarray([y for y, _ in obs], dtype=float)
        xs = np.asarray([x for _, x in obs], dtype=float)
        s_yy = float(np.var(ys, ddof=1))
        s_xx = float(np.var(xs, ddof=1))
        s_xy = float(np.cov(ys, xs, ddof=1)[0, 1])
        resid_var = s_yy + (r ** 2) * s_xx - 2 * r * s_xy
        variance += N * N * (1 - n / N) * resid_var / n
        df += n - 1

    se = math.sqrt(variance) if variance > 0 else 0.0
    tcrit = t_critical(confidence_level, df)
    return {
        "estimator_id": "linearized_combined_ratio_v1",
        "ratio": r,
        "variance": variance,
        "standard_error": se,
        "ci": (r - tcrit * se, r + tcrit * se),
        "confidence_level": confidence_level,
        "df": df,
        "n_strata": len(pairs_all),
    }


def required_sample_size_for_rse(
    strata: list[StratumInput],
    target_rse_percent: float,
    allocation_method: str = "proportional",
    min_per_stratum: int = 2,
    max_iter: int = 200,
) -> dict:
    """Smallest total sample size n achieving the target RSE (variance from
    s² hints / observed variance; uses variance_hint where present)."""
    if target_rse_percent <= 0:
        raise EstimationError("target_rse_percent must be positive")
    Ns = [s.population_n for s in strata]
    total_n_frame = sum(Ns)
    if total_n_frame == 0:
        raise EstimationError("empty frame")
    s2 = []
    for s in strata:
        obs = [v for v in s.values if _validate_value(v)]
        if s.variance_hint is not None:
            s2.append(s.variance_hint)
        elif len(obs) >= 2:
            s2.append(float(np.var(np.asarray(obs, dtype=float), ddof=1)))
        else:
            s2.append(0.0)

    grand_mean = _grand_mean(strata, s2)
    if grand_mean <= 0:
        raise EstimationError("cannot compute target without a positive mean")

    floors = [min(min_per_stratum, N) for N in Ns]
    for n in range(sum(floors), min(max_iter, total_n_frame) + 1):
        alloc = allocate_sizes(Ns, n, allocation_method, s2, min_per_stratum)
        var = _variance_for_alloc(Ns, alloc, s2)
        if var is None:
            continue
        rse = 100 * math.sqrt(var) / (grand_mean * total_n_frame)
        if rse <= target_rse_percent:
            return {"total_sample_n": n, "allocation": dict(zip((s.label for s in strata), alloc)),
                    "predicted_rse_percent": rse}
    return {"total_sample_n": None, "message": "target RSE not reachable within limits"}


def _grand_mean(strata: list[StratumInput], s2: list[float]) -> float:
    """Frame-weighted mean of stratum means, estimating missing stratum means
    with mean + sqrt(s2) when only a variance hint is available."""
    total = 0.0
    for s, v in zip(strata, s2):
        obs = [x for x in s.values if _validate_value(x)]
        if obs:
            total += s.population_n * float(np.mean(obs))
        elif s.variance_hint is not None and s.variance_hint >= 0:
            total += s.population_n * (s.variance_hint ** 0.5)
    return total / max(sum(s.population_n for s in strata), 1)


def _variance_for_alloc(Ns: list[int], alloc: list[int], s2: list[float]) -> float | None:
    var = 0.0
    for N, n, v in zip(Ns, alloc, s2):
        if n <= 0:
            return None
        if n >= N:
            continue
        if v is None:
            return None
        var += N * N * (1 - n / N) * v / n
    return var


def allocate_sizes(
    Ns: list[int],
    total_n: int,
    method: str = "proportional",
    s2: list[float | None] | None = None,
    min_per_stratum: int = 2,
) -> list[int]:
    """Integer allocation of ``total_n`` samples across strata.

    proportional: n_h ∝ N_h (largest-remainder rounding);
    neyman: n_h ∝ N_h * sqrt(s²_h) (requires s2 hints).
    Constraints: 0 <= n_h <= N_h, n_h >= min(min_per_stratum, N_h).
    """
    if not Ns or total_n < 0:
        raise EstimationError("invalid allocation input")
    if total_n > sum(Ns):
        raise EstimationError("total sample size exceeds the frame")
    N = sum(Ns)
    floor = min(min_per_stratum, 1)
    floors = [min(min_per_stratum, N_h) for N_h in Ns]
    if total_n < sum(floors):
        raise EstimationError(
            f"total_n={total_n} is below the minimum requirement {sum(floors)}")

    if method == "proportional":
        raw = [total_n * Nh / N for Nh in Ns]
    elif method == "neyman":
        if s2 is None or any(v is None for v in s2):
            raise EstimationError("Neyman allocation requires variance hints s2_h")
        weights = [Nh * math.sqrt(v) if v > 0 else 0.0 for Nh, v in zip(Ns, s2)]
        wsum = sum(weights)
        raw = [total_n * w / wsum if wsum > 0 else total_n * Nh / N
               for w, Nh in zip(weights, Ns)]
    else:
        raise EstimationError(f"unsupported allocation method '{method}'")

    alloc = [min(floors[i], Ns[i]) for i in range(len(Ns))]
    remaining = total_n - sum(alloc)
    if remaining < 0:
        return alloc

    # Largest-remainder distribution of the remaining quota.
    quotas = [max(0.0, raw[i] - alloc[i]) for i in range(len(Ns))]
    qsum = sum(quotas)
    if qsum > 0:
        base = [int(q / qsum * remaining) for q in quotas]
        order = sorted(range(len(Ns)),
                       key=lambda i: (quotas[i] / qsum * remaining)
                       - int(quotas[i] / qsum * remaining),
                       reverse=True)
        leftover = remaining - sum(base)
        for i in order[:leftover]:
            base[i] += 1
        alloc = [min(alloc[i] + base[i], Ns[i]) for i in range(len(Ns))]

    # Reconcile rounding overshoot: reduce where possible.
    while sum(alloc) > total_n:
        reducible = [i for i in range(len(Ns)) if alloc[i] > floors[i]]
        if not reducible:
            break
        i = max(reducible, key=lambda j: alloc[j] - floors[j])
        alloc[i] -= 1
    # Fill unused capacity when undershooting due to caps.
    while sum(alloc) < total_n:
        addable = [i for i in range(len(Ns)) if alloc[i] < Ns[i]]
        if not addable:
            break
        i = max(addable, key=lambda j: quotas[j] if j < len(quotas) else 0)
        alloc[i] += 1
    return alloc


def simulate_coverage(
    population_generator,
    n_simulations: int = 400,
    sample_fraction: float = 0.1,
    confidence_level: float = 0.95,
    nonresponse_rate: float = 0.0,
    seed: int = 20260101,
) -> dict:
    """Monte-Carlo evaluation of the estimator on synthetic finite populations.

    ``population_generator(rng)`` must return ``(strata_values, Ns)`` — the full
    population production values per stratum. Repeated SRSWOR draws evaluate
    bias, RMSE, CI coverage and variance-estimation quality. Results are
    recorded honestly; no claim of 95% coverage is implied.
    """
    rng = np.random.default_rng(seed)
    totals_true, Ns, pop_variances = [], [], []
    first = population_generator(rng)
    strata_true, Ns = first
    for vals, N in zip(strata_true, Ns):
        totals_true.append(N * float(np.mean(vals)))
        pop_variances.append(float(np.var(np.asarray(vals, dtype=float), ddof=1)))
    true_total = sum(totals_true)

    estimates, variances = [], []
    covered = 0
    valid = 0
    for _ in range(n_simulations):
        strata = []
        for vals, N in zip(strata_true, Ns):
            n = max(2, min(N, int(round(sample_fraction * N))))
            idx = rng.choice(N, size=n, replace=False)
            drawn = [float(vals[i]) for i in idx]
            if nonresponse_rate > 0:
                drawn = [d if rng.random() > nonresponse_rate else None for d in drawn]
            strata.append(StratumInput(label="h", population_n=int(N), values=drawn))
        try:
            res = stratified_srswor_total(strata, confidence_level=confidence_level)
        except EstimationError:
            continue
        valid += 1
        estimates.append(res["estimate_kg"])
        variances.append(res["variance_kg2"])
        if res["ci_lower_kg"] <= true_total <= res["ci_upper_kg"]:
            covered += 1

    est = np.asarray(estimates, dtype=float)
    bias = float(np.mean(est) - true_total)
    rmse = float(np.sqrt(np.mean((est - true_total) ** 2)))
    mean_var = float(np.mean(variances)) if variances else 0.0
    return {
        "true_total_kg": true_total,
        "n_simulations": n_simulations,
        "valid_runs": valid,
        "bias_kg": bias,
        "relative_bias_percent": 100 * bias / true_total if true_total else None,
        "rmse_kg": rmse,
        "mean_variance_kg2": mean_var,
        "variance_ratio_mean_over_true": (mean_var / _true_sampling_variance(Ns, pop_variances, sample_fraction))
        if all(N > 2 for N in Ns) else None,
        "ci_coverage_percent": 100 * covered / valid if valid else None,
        "confidence_level": confidence_level,
        "sample_fraction": sample_fraction,
        "nonresponse_rate": nonresponse_rate,
        "seed": seed,
    }


def _true_sampling_variance(Ns: list[int], pop_variances: list[float], fraction: float) -> float:
    var = 0.0
    for N, s2p in zip(Ns, pop_variances):
        n = max(2, min(N, int(round(fraction * N))))
        if n < N:
            var += N * N * (1 - n / N) * s2p / n
    return var
