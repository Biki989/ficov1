"""FICO machine-learning pipeline (services/ml).

Synthetic demonstration training ONLY (mandate §13):
* Trains candidate models on synthetic data with realistic aquaculture
  relationships (area, intensity, stocking density, temperature, rainfall).
* Compares: historical mean, linear regression, random forest, LightGBM,
  CatBoost.
* Evaluation uses GroupKFold-style splits to avoid leakage between
  observations from the same 'farm'.
* Every artefact is registered in the model registry (DB table model_versions)
  with is_synthetic=True and is NOT suitable for official use.

Run:  python -m ml_pipeline.train     (from services/ml)
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

API_DIR = Path(__file__).resolve().parents[1] / "api"
sys.path.insert(0, str(API_DIR))

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=UserWarning)

FEATURES = [
    "area_ha", "intensity_code", "stocking_density", "feed_kg_per_ha",
    "temp_mean_c", "rainfall_mm", "district_code",
]
TARGET = "production_kg"


def generate_synthetic_training_frame(n: int = 2400, seed: int = 20260101) -> pd.DataFrame:
    """Synthetic pond-level annual production with realistic relationships."""
    rng = np.random.default_rng(seed)
    intensity = rng.choice([0, 1, 2], size=n, p=[0.45, 0.40, 0.15])
    area = np.exp(rng.normal(np.log(0.35), 0.9, n))
    density = np.where(intensity == 0, rng.uniform(1500, 4000, n),
                       rng.uniform(4000, 12000, n))
    feed = np.where(intensity == 0, rng.uniform(0, 400, n),
                    rng.uniform(400, 3000, n)) * area
    temp = rng.normal(25.5, 1.2, n)
    rain = rng.gamma(4.0, 380.0, n)
    district = rng.choice([0, 1, 2], size=n)
    district_effect = np.array([1.10, 1.00, 0.90])[district]

    productivity = (
        700
        + 420 * intensity
        + 250 * np.log1p(area * 4) * (0.6 + 0.2 * intensity)
        + 0.055 * density * (0.5 + 0.35 * intensity)
        + 0.22 * feed / np.maximum(area, 0.05) * 0.35
        + 38 * (temp - 24)
        + 0.05 * rain * 0.2
    ) * district_effect
    production = np.maximum(productivity * area, 0) * rng.lognormal(0, 0.22, n)

    return pd.DataFrame({
        "area_ha": area,
        "intensity_code": intensity,
        "stocking_density": density,
        "feed_kg_per_ha": feed / np.maximum(area, 0.05),
        "temp_mean_c": temp,
        "rainfall_mm": rain,
        "district_code": district,
        "farm_group": rng.integers(0, n // 8, n),  # leakage control groups
        TARGET: production,
    })


def evaluate_models(df: pd.DataFrame) -> dict:
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression
    from sklearn.metrics import mean_absolute_error, mean_squared_error
    from sklearn.model_selection import GroupKFold

    X, y, groups = df[FEATURES], df[TARGET], df["farm_group"]
    models = {
        "historical_mean": None,  # constant predictor
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=4,
                                               random_state=42, n_jobs=-1),
    }
    try:
        from lightgbm import LGBMRegressor
        models["lightgbm"] = LGBMRegressor(n_estimators=300, learning_rate=0.06,
                                           max_depth=6, num_leaves=31,
                                           random_state=42, verbose=-1)
    except ImportError:
        pass
    try:
        from catboost import CatBoostRegressor
        models["catboost"] = CatBoostRegressor(iterations=300, depth=6,
                                               learning_rate=0.06, verbose=False,
                                               random_seed=42)
    except ImportError:
        pass

    gkf = GroupKFold(n_splits=5)
    results = {}
    for name, model in models.items():
        preds = np.zeros(len(df))
        fold_metrics = []
        for train_idx, test_idx in gkf.split(X, y, groups):
            if model is None:
                preds[test_idx] = y.iloc[train_idx].mean()
            else:
                model.fit(X.iloc[train_idx], y.iloc[train_idx])
                preds[test_idx] = model.predict(X.iloc[test_idx])
            fold_metrics.append({
                "mae": float(mean_absolute_error(y.iloc[test_idx], preds[test_idx])),
                "rmse": float(np.sqrt(mean_squared_error(y.iloc[test_idx],
                                                         preds[test_idx])))})
        bias = float(np.mean(preds - y))
        results[name] = {
            "mae_kg": round(float(mean_absolute_error(y, preds)), 1),
            "rmse_kg": round(float(np.sqrt(mean_squared_error(y, preds))), 1),
            "bias_kg": round(bias, 1),
            "fold_mae": [round(f["mae"], 1) for f in fold_metrics],
        }
    return results


def train_final_model(df: pd.DataFrame, algorithm: str = "random_forest") -> dict:
    from sklearn.ensemble import RandomForestRegressor
    X, y = df[FEATURES], df[TARGET]
    model = RandomForestRegressor(n_estimators=300, min_samples_leaf=4,
                                  random_state=42, n_jobs=-1)
    model.fit(X, y)
    return {"algorithm": algorithm, "model": model,
            "feature_names": FEATURES}


def register_model(metrics: dict, df_n: int, seed: int) -> str:
    """Write the model version into the FICO registry (synthetic, flagged)."""
    from app.db import SessionLocal, create_all
    from app.models import ModelVersion

    create_all()
    with SessionLocal() as db:
        version_no = 1 + len([
            m for m in db.query(ModelVersion).all()
            if m.name == "productivity_rf_synthetic"])
        row = ModelVersion(
            name="productivity_rf_synthetic", algorithm="random_forest",
            version_no=version_no, trained_on=f"synthetic_demo n={df_n} seed={seed}",
            is_synthetic=True, metrics_json=metrics,
            params_json={"n_estimators": 300, "min_samples_leaf": 4,
                         "random_state": 42},
            feature_schema_json={"features": FEATURES, "target": TARGET,
                                 "unit": "kg/year"},
            active=False)  # never auto-activated; model-assisted path stays off
        db.add(row)
        db.commit()
        return row.id


def main() -> None:
    seed = 20260101
    df = generate_synthetic_training_frame(seed=seed)
    print(f"synthetic training frame: {len(df)} rows")
    results = evaluate_models(df)
    print("\nevaluation (GroupKFold, leakage-controlled):")
    for name, m in results.items():
        print(f"  {name:20s} MAE {m['mae_kg']:>9} kg   RMSE {m['rmse_kg']:>9} kg   "
              f"bias {m['bias_kg']:>8} kg")
    best = min((n for n in results if n != "historical_mean"),
               key=lambda n: results[n]["mae_kg"])
    print(f"\nbest candidate: {best} (synthetic data only)")
    model_id = register_model(results, len(df), seed)
    print(f"registered model_version id: {model_id} (is_synthetic=True, active=False)")


if __name__ == "__main__":
    main()
