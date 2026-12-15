"""Unit tests for the sampling engine: determinism, weights, validation."""
import pytest

from app.engines import sampling as sampler
from app.engines.statistics import EstimationError


FRAME = {
    "high": [f"h{i:03d}" for i in range(50)],
    "low": [f"l{i:03d}" for i in range(30)],
}


def test_selection_is_deterministic():
    a = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    b = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    assert [(r["resource_id"], r["stratum_label"]) for r in a] == \
           [(r["resource_id"], r["stratum_label"]) for r in b]


def test_different_seed_different_sample():
    a = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    b = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=43)
    assert a != b


def test_weights_and_inclusion_probabilities():
    rows = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    by_stratum: dict = {}
    for r in rows:
        by_stratum.setdefault(r["stratum_label"], []).append(r)
    assert len(by_stratum["high"]) == 10
    for r in by_stratum["high"]:
        assert r["inclusion_probability"] == pytest.approx(10 / 50)
        assert r["sampling_weight"] == pytest.approx(50 / 10)
    for r in by_stratum["low"]:
        assert r["inclusion_probability"] == pytest.approx(6 / 30)


def test_no_duplicate_units():
    rows = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=7)
    ids = [r["resource_id"] for r in rows]
    assert len(ids) == len(set(ids))


def test_invalid_designs_rejected():
    with pytest.raises(sampler.SamplingError):
        sampler.select_sample(FRAME, {"high": 60, "low": 6}, seed=1)  # n_h > N_h
    with pytest.raises(sampler.SamplingError):
        sampler.select_sample({"a": ["x", "x"]}, {"a": 1}, seed=1)  # duplicate ids
    with pytest.raises(sampler.SamplingError):
        sampler.select_sample(FRAME, {"high": 10}, seed=1)  # missing stratum
    with pytest.raises(sampler.SamplingError):
        sampler.select_sample({"a": ["x", "y", "z"]}, {"a": 1}, seed=1,
                              min_per_stratum=2)  # below minimum, non-census
    # a census stratum of size 1 is legitimate (n == N)
    assert len(sampler.select_sample({"a": ["x"]}, {"a": 1}, seed=1)) == 1


def test_census_stratum_selects_all():
    rows = sampler.select_sample({"a": ["x", "y", "z"]}, {"a": 3}, seed=1)
    assert [r["resource_id"] for r in rows] == ["x", "y", "z"]
    assert rows[0]["inclusion_probability"] == 1.0


def test_rotation_groups_deterministic():
    rows = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    a = sampler.assign_rotation_groups([dict(r) for r in rows], 3, seed=42)
    b = sampler.assign_rotation_groups([dict(r) for r in rows], 3, seed=42)
    assert [r["rotation_group"] for r in a] == [r["rotation_group"] for r in b]
    assert {r["rotation_group"] for r in a} == {"R1", "R2", "R3"}


def test_reserve_sample_excludes_selected():
    selected = sampler.select_sample(FRAME, {"high": 10, "low": 6}, seed=42)
    reserve = sampler.reserve_sample(
        FRAME, [r["resource_id"] for r in selected],
        {"high": 3, "low": 2}, seed=42)
    sel_ids = {r["resource_id"] for r in selected}
    for r in reserve:
        assert r["resource_id"] not in sel_ids
        assert r["reserve_rank"] >= 1


def test_resolve_allocation_with_allowance():
    alloc = sampler.resolve_allocation(
        strata_members=FRAME, total_n=30, method="proportional",
        target_rse_percent=None, variance_hints=None, min_per_stratum=2,
        nonresponse_allowance_pct=20)
    assert sum(alloc.values()) == 36  # 30 * 1.2
    with pytest.raises(EstimationError):
        sampler.resolve_allocation(strata_members=FRAME, total_n=None, method="proportional",
                                   target_rse_percent=None, variance_hints=None,
                                   min_per_stratum=2, nonresponse_allowance_pct=0)


def test_design_hash_stable():
    h1 = sampler.design_hash({"a": 1, "b": [1, 2]})
    h2 = sampler.design_hash({"b": [1, 2], "a": 1})
    assert h1 == h2 and len(h1) == 64
