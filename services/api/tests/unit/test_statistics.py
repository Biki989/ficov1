"""Unit tests for the statistical engine (mandate §21)."""
import math

import pytest

from app.engines.statistics import (
    EstimationError, StratumInput, allocate_sizes, domain_totals,
    horvitz_thompson_total, linearized_ratio, required_sample_size_for_rse,
    stratified_srswor_total, t_critical,
)


def test_reference_example():
    """Blueprint reference: total 1700 kg, variance 200000 kg²."""
    res = stratified_srswor_total([
        StratumInput(label="a", population_n=10, values=[100, 200]),
        StratumInput(label="b", population_n=4, values=[50, 50, 50, 50]),
    ])
    assert res["estimate_kg"] == pytest.approx(1700)
    assert res["variance_kg2"] == pytest.approx(200000)
    assert res["standard_error_kg"] == pytest.approx(math.sqrt(200000))
    # CI uses the Satterthwaite t critical value (df = 1 here → wide interval)
    expected_raw = 1700 - res["critical_value"] * math.sqrt(200000)
    assert res["ci_lower_raw_kg"] == pytest.approx(expected_raw, abs=1e-6)
    # reported lower bound is floored at zero for non-negative quantities
    assert res["ci_lower_kg"] == max(0.0, res["ci_lower_raw_kg"])
    assert res["rse_percent"] == pytest.approx(100 * math.sqrt(200000) / 1700)


def test_census_stratum_zero_variance():
    res = stratified_srswor_total([StratumInput(label="c", population_n=1, values=[100])])
    assert res["variance_kg2"] == 0
    assert res["standard_error_kg"] == 0


def test_singleton_stratum_never_reports_zero_variance():
    """A non-census stratum with one respondent must not silently yield zero
    variance (mandate §12) — engine flags it and applies the pooled floor."""
    res = stratified_srswor_total([
        StratumInput(label="a", population_n=10, values=[100, 200]),
        StratumInput(label="b", population_n=5, values=[300]),  # singleton
    ])
    assert any(w.startswith("SINGLETON_STRATUM") for w in res["warnings"])
    assert res["variance_kg2"] > 200000  # inflated, not zero


def test_singleton_strict_mode_raises():
    with pytest.raises(EstimationError):
        stratified_srswor_total([
            StratumInput(label="b", population_n=5, values=[300]),
        ], singleton_floor=False)


def test_all_nonresponse_stratum_is_reported():
    res = stratified_srswor_total([
        StratumInput(label="a", population_n=10, values=[None, None]),
        StratumInput(label="b", population_n=4, values=[50, 50, 50, 50]),
    ])
    assert res["estimate_kg"] == pytest.approx(200)
    assert any("STRATUM_ALL_NONRESPONSE" in w for w in res["warnings"])


def test_zero_vs_missing_distinguished():
    """Zero production is a valid observation; None is nonresponse."""
    zero = stratified_srswor_total([StratumInput(label="a", population_n=4,
                                                 values=[0, 0, 0, 0])])
    assert zero["estimate_kg"] == 0
    assert any("ZERO_TOTAL" in w for w in zero["warnings"])


def test_nonresponse_inflation():
    """Variance inflates by 1/r² under the respondent-reweighting adjustment."""
    complete = stratified_srswor_total([
        StratumInput(label="a", population_n=100, values=[10.0, 20.0, 30.0, 40.0])])
    partial = stratified_srswor_total([
        StratumInput(label="a", population_n=100, values=[10.0, 20.0, 30.0, 40.0],
                     sampled_n=8)])
    # same mean, fewer respondents -> larger variance, flagged assumptions
    assert partial["variance_kg2"] > complete["variance_kg2"]
    assert partial["sampled_n"] == 8 and partial["respondent_n"] == 4


def test_invalid_inputs_rejected():
    with pytest.raises(EstimationError):
        stratified_srswor_total([StratumInput(label="a", population_n=2, values=[1, 2, 3])])
    with pytest.raises(EstimationError):
        stratified_srswor_total([StratumInput(label="a", population_n=10,
                                              values=[-5, 10])])
    with pytest.raises(EstimationError):
        stratified_srswor_total([StratumInput(label="a", population_n=10, values=[1, 2])],
                                confidence_level=1.5)
    with pytest.raises(EstimationError):
        stratified_srswor_total([StratumInput(label="a", population_n=10,
                                              values=[float("nan"), 2])])


def test_domain_totals():
    strata = [StratumInput(label="h1", population_n=10, values=[100, 200, 50, 60])]
    domains = ["east", "east", "west", "west"]
    out = domain_totals(strata, domains)
    assert set(out) == {"east", "west"}
    # east truth: 2/4 of sample are east; unbiased zero-substitution estimator
    assert out["east"]["estimate_kg"] == pytest.approx(10 * (100 + 200) / 4)
    assert out["west"]["estimate_kg"] == pytest.approx(10 * (50 + 60) / 4)


def test_ht_estimator():
    out = horvitz_thompson_total([100, 200, None], [0.5, 0.5, 0.5])
    assert out["estimate_kg"] == pytest.approx(600)
    with pytest.raises(EstimationError):
        horvitz_thompson_total([100], [1.5])


def test_linearized_ratio():
    strata = [StratumInput(label="h", population_n=20,
                           values=[100, 200, 150, 50],
                           auxiliary_totals=[0.5, 1.0, 0.75, 0.25])]
    out = linearized_ratio(strata)
    # sample ratio: 500 kg / 2.5 ha = 200 kg/ha
    assert out["ratio"] == pytest.approx(200.0)
    assert out["standard_error"] > 0
    with pytest.raises(EstimationError):
        linearized_ratio([StratumInput(label="h", population_n=5, values=[1.0])])


def test_allocation_proportional_constraints():
    Ns = [100, 50, 10]
    alloc = allocate_sizes(Ns, 40, method="proportional", min_per_stratum=2)
    assert sum(alloc) == 40
    for a, n in zip(alloc, Ns):
        assert 0 < a <= n
        assert a >= min(2, n)


def test_allocation_neyman_requires_hints():
    with pytest.raises(EstimationError):
        allocate_sizes([10, 10], 8, method="neyman", s2=None)
    alloc = allocate_sizes([100, 10], 30, method="neyman", s2=[4.0, 100.0])
    assert sum(alloc) == 30 and alloc[1] >= 2


def test_allocation_rejects_impossible():
    with pytest.raises(EstimationError):
        allocate_sizes([5, 5], 20)
    with pytest.raises(EstimationError):
        allocate_sizes([5, 5], 1, min_per_stratum=2)


def test_sample_size_for_rse():
    strata = [StratumInput(label="a", population_n=200, values=[10, 12, 11, 13],
                           variance_hint=4.0),
              StratumInput(label="b", population_n=100, values=[20, 24, 22, 26],
                           variance_hint=4.0)]
    plan = required_sample_size_for_rse(strata, target_rse_percent=5.0)
    assert plan["total_sample_n"] is not None
    assert plan["predicted_rse_percent"] <= 5.0


def test_t_critical():
    assert t_critical(0.95, 1000) == pytest.approx(1.96, abs=0.01)
    assert t_critical(0.95, 5) > 2.0  # heavy tails widen the interval
    assert t_critical(0.95, 0) == pytest.approx(1.959964, abs=1e-4)
