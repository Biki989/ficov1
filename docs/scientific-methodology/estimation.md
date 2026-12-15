# Estimation methodology (implemented)

This document describes exactly what the statistical engine computes. Every claim here is
backed by code in `services/api/app/engines/statistics.py` and tests in
`services/api/tests/unit/test_statistics.py` and `tests/statistical/test_simulation.py`.

## 1. Target quantity

Total eligible pond-and-tank aquaculture production (kg) over a defined reporting period,
computed from harvest **events** (never annual self-reported totals). A sampled resource's
period production is the sum of its submitted/approved harvest-line weights dated within the
cycle period.

## 2. Sampling design

Stratified simple random sampling without replacement (SRSWOR). Within stratum h:

- Frame size N_h, allocated sample n_h (from proportional or Neyman allocation, inflated by
  the nonresponse allowance), inclusion probability π_i = n_h/N_h, design weight w_i = N_h/n_h.
- Selection: resource IDs sorted lexicographically, drawn without replacement using
  `numpy.random.default_rng(seed)` (PCG64), per stratum. The design stores the seed and
  algorithm tag `pcg64-srswor-v1`, so any two executions with the same frame hash + seed
  produce the identical sample (verified by tests).
- Census strata (n_h = N_h) select everything, π = 1.
- Reserve samples are drawn deterministically from the remaining frame (seed+1) and are
  activated only through an explicit approved procedure.

## 3. Estimator

```
Ŷ      = Σ_h N_h · ȳ_h                    (ȳ_h over responding units)
V̂(Ŷ)   = Σ_h N_h² (1 − n_h/N_h) · s²_h / n_h     [finite population correction]
SE     = √V̂
CI     = Ŷ ± t(α, df) · SE                (Satterthwaite, df = Σ (n_h − 1))
RSE    = 100 · SE / Ŷ
```

Under the nonresponse adjustment (default on), stratum variance contributions are inflated by
`(n_assigned / n_resp)²`, implementing the respondent-based reweighting
(treating respondents as the within-stratum sample). The assumption
"respondents are representative of nonrespondents within stratum" is stored on every run.

### Engine guards (each has a test)

| Situation | Behaviour |
| --- | --- |
| Census stratum | zero variance contribution, no warning |
| Non-census stratum, 1 respondent | never zero variance: pooled-variance floor applied + `SINGLETON_STRATUM` warning (or raise with `singleton_floor=False`) |
| All-nonresponse stratum | contributes no estimate; `STRATUM_ALL_NONRESPONSE` warning; reported separately |
| Zero production (approved visit, no records) | genuine zero — counted; `ZERO_TOTAL` warning when the whole estimate is zero |
| Missing visit | `None` → nonresponse path, not zero |
| Negative / non-finite observation | hard error (data integrity) |
| n > N, empty frames, bad confidence level | hard errors |

## 4. Domain estimation

**Districts**: zero-substitution. For domain d, y_i^d = y_i if unit i ∈ d else 0; the plain
stratified estimator applied to y^d is unbiased for the domain total even with unknown domain
sizes. Nonrespondents contribute zeros with a recorded caveat linking to overall nonresponse.

**Species**: per species, the same zero-substitution logic over species-specific line weights.

**Productivity (kg/ha)**: linearized combined ratio estimator
R̂ = Ŷ_Y / Ŷ_X with X = surface area (ha), variance via Taylor linearization
`Σ N_h²(1−n_h/N_h)(s²_y + R̂²s²_x − 2R̂s_xy)/n_h`. Requires ≥2 observations per stratum.

## 5. Horvitz–Thompson

`Ŷ_HT = Σ y_i/π_i` is provided for the equal-probability-within-stratum family. A general HT
variance requires joint inclusion probabilities π_ij; designs outside the stratified family
must not use the shortcut — the engine refuses incompatible cases rather than approximating.

## 6. Monte-Carlo verification (recorded results)

Synthetic finite populations with realistic heterogeneity (lognormal productivity, ~5%
genuine zeros, three strata with different intensity levels) are sampled repeatedly:

| Metric | Recorded value (300 runs, f = 0.10, seed 20260101) |
| --- | --- |
| Bias | −214 kg (**−0.02%** relative) |
| RMSE | 66,734 kg |
| Mean V̂ / true sampling variance | **1.027** |
| CI coverage (nominal 95%) | **92.7%** |
| RMSE with 25% nonresponse (150 runs, seed 99) | 82,306 kg |

Honest interpretation: the estimator is effectively unbiased, the variance estimator tracks
the true sampling variance within ~3%, and coverage sits slightly below nominal for this
seed/run combination. We explicitly do **not** claim demonstrated 95% coverage; the harness
re-runs on every change and results are recorded in `PROJECT_STATUS.md`.

## 7. Non-goals / boundary conditions

- No imputation of missing harvests.
- No annualisation of partial diaries without an approved temporal method (mandate §12).
- No variance formula applied to designs incompatible with stratified SRSWOR (e.g. complex
  unequal-probability designs) — refused, not approximated.
- Between-cycle change estimation with rotating panels requires covariance handling; the
  implemented rotation method documents that per-cycle designs are used for levels.
- Model-assisted estimation is structurally supported (design-weighted residuals) but stays
  disabled until a validated improvement over this baseline is recorded (AD-10).
