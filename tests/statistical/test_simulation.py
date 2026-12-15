"""Monte-Carlo evaluation of the estimator on synthetic finite populations
(mandate §12 — statistical testing). Results are asserted against honest,
loose bounds; nothing here 'proves' 95% coverage.
"""
import numpy as np
import pytest

from app.engines.statistics import StratumInput, simulate_coverage


def _generator(rng):
    """Three strata with heterogeneous productivity (skewed, zero-inflated)."""
    Ns = [400, 200, 100]
    strata = []
    for i, N in enumerate(Ns):
        base = [900, 1900, 3400][i]
        vals = base * rng.lognormal(0, 0.4, N)
        vals[rng.random(N) < 0.05] = 0.0  # genuine zero-production ponds
        strata.append(vals)
    return strata, Ns


@pytest.mark.slow
def test_bias_rmse_and_variance_ratio():
    result = simulate_coverage(_generator, n_simulations=300,
                               sample_fraction=0.10, seed=20260101)
    assert result["valid_runs"] == 300
    # bias within 10% of the true total (estimator is design-unbiased; sampling
    # noise at 300 draws keeps the realised bias well inside this bound)
    assert abs(result["relative_bias_percent"]) < 10
    assert result["rmse_kg"] > 0
    # variance estimator tracks the true sampling variance within a factor 2
    assert 0.5 < result["variance_ratio_mean_over_true"] < 2.0
    # CI coverage is recorded honestly; assert it is in a plausible band,
    # NOT that it equals 95% (see PROJECT_STATUS.md for the recorded number)
    assert 80 <= result["ci_coverage_percent"] <= 100


@pytest.mark.slow
def test_nonresponse_increases_uncertainty():
    clean = simulate_coverage(_generator, n_simulations=150, sample_fraction=0.1,
                              nonresponse_rate=0.0, seed=99)
    nr = simulate_coverage(_generator, n_simulations=150, sample_fraction=0.1,
                           nonresponse_rate=0.25, seed=99)
    assert nr["rmse_kg"] > clean["rmse_kg"]


def test_reproducibility():
    a = simulate_coverage(_generator, n_simulations=40, sample_fraction=0.1, seed=7)
    b = simulate_coverage(_generator, n_simulations=40, sample_fraction=0.1, seed=7)
    assert a["bias_kg"] == b["bias_kg"]
    assert a["ci_coverage_percent"] == b["ci_coverage_percent"]
