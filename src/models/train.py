"""Train and evaluate research-only GDSC cell-line Cisplatin regressors."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import requests
from sklearn.feature_selection import SelectKBest, f_regression
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from src.features.engineering import (
    GDSC_DATASET_URLS,
    GDSC_DRUG,
    GDSC_TARGET,
    load_gdsc_cisplatin_dataset,
)
from src.genoscript.config import PROJECT_ROOT

MODEL_VERSION = "gdsc-cisplatin-v1"
ARTIFACT_NAME = f"{MODEL_VERSION}.joblib"
REGISTRY_NAME = f"{MODEL_VERSION}-registry.json"
SHAP_PLOT_NAME = f"{MODEL_VERSION}-shap-summary.png"
RANDOM_SEED = 42
SELECTED_FEATURE_COUNT = 30


class TrainingUnavailableError(RuntimeError):
    """Raised when no validated PGx dataset is available for training."""


def _pipeline(model: str, n_features: int, *, seed: int = RANDOM_SEED) -> Pipeline:
    steps: list[tuple[str, Any]] = [
        ("log1p", FunctionTransformer(np.log1p, validate=False)),
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("select", SelectKBest(score_func=f_regression, k=min(SELECTED_FEATURE_COUNT, n_features))),
    ]
    if model == "ridge":
        steps.extend([
            ("scale", StandardScaler()),
            ("regressor", Ridge(alpha=10.0)),
        ])
    elif model == "random_forest":
        steps.append(("regressor", RandomForestRegressor(
            n_estimators=250,
            max_depth=6,
            min_samples_leaf=4,
            max_features=0.7,
            random_state=seed,
            n_jobs=-1,
        )))
    elif model == "xgboost":
        from xgboost import XGBRegressor

        # Fixed, conservative settings chosen before seeing holdout results:
        # shallow trees, small learning rate and row/column subsampling to limit
        # overfitting on ~240 training cell lines. No tuning is done on the test set.
        steps.append(("regressor", XGBRegressor(
            n_estimators=300,
            max_depth=3,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=3,
            reg_lambda=1.0,
            objective="reg:squarederror",
            random_state=seed,
            n_jobs=1,
        )))
    else:
        raise ValueError("model must be 'ridge', 'random_forest' or 'xgboost'")
    return Pipeline(steps)


def available_models() -> tuple[tuple[str, ...], dict[str, str]]:
    """Return the candidate models to train and any optional model that was skipped.

    Ridge and Random Forest are always trained. XGBoost is an optional third
    comparison model and is skipped (and recorded as skipped) if not installed.
    """
    names: list[str] = ["ridge", "random_forest"]
    skipped: dict[str, str] = {}
    try:
        import xgboost  # noqa: F401
    except ImportError:
        skipped["xgboost"] = "xgboost is not installed; install it with `pip install xgboost` to add this comparison."
    else:
        names.append("xgboost")
    return tuple(names), skipped


def _regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)),
    }


def split_by_group(
    features: pd.DataFrame,
    target: pd.Series,
    groups: pd.Series,
    *,
    test_size: float = 0.2,
    random_seed: int = RANDOM_SEED,
) -> tuple[np.ndarray, np.ndarray]:
    """Return row indices with no group appearing in both partitions."""
    splitter = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=random_seed)
    train_idx, test_idx = next(splitter.split(features, target, groups))
    if set(groups.iloc[train_idx]) & set(groups.iloc[test_idx]):
        raise RuntimeError("Group leakage detected between training and final test sets")
    return train_idx, test_idx


def train_regression_data(
    features: pd.DataFrame,
    target: pd.Series,
    groups: pd.Series,
    *,
    metadata: dict[str, Any] | None = None,
    project_root: str | Path | None = None,
    cv_splits: int = 5,
    shap_enabled: bool = True,
) -> dict[str, Any]:
    """Fit the candidate regressors with group-isolated holdout and CV.

    This entry point accepts a pre-defined feature table for unit testing and
    reproducible research. The CLI uses only the validated GDSC loader below.
    """
    if not isinstance(features, pd.DataFrame) or features.empty:
        raise ValueError("features must be a non-empty DataFrame")
    if not features.index.is_unique:
        raise ValueError("Each input row must have a unique cell-model identifier")
    if not target.index.equals(features.index) or not groups.index.equals(features.index):
        raise ValueError("features, target, and groups must have identical ordered indices")
    if not np.isfinite(target.to_numpy(dtype=float)).all():
        raise ValueError("target values must be finite")
    if groups.isna().any() or groups.nunique() < 10:
        raise ValueError("At least 10 non-missing cell-line groups are required")
    if (features.select_dtypes(include=[np.number]).to_numpy(dtype=float) < 0).any():
        raise ValueError("FPKM expression inputs must be nonnegative")

    root = Path(project_root) if project_root else PROJECT_ROOT
    output_dir = root / "data" / "processed"
    output_dir.mkdir(parents=True, exist_ok=True)
    train_idx, test_idx = split_by_group(features, target, groups)
    X_train, X_test = features.iloc[train_idx], features.iloc[test_idx]
    y_train, y_test = target.iloc[train_idx], target.iloc[test_idx]
    groups_train, groups_test = groups.iloc[train_idx], groups.iloc[test_idx]
    folds = min(cv_splits, int(groups_train.nunique()))
    if folds < 2:
        raise ValueError("At least two training groups are required for cross-validation")
    cv = GroupKFold(n_splits=folds)
    scoring = {"mae": "neg_mean_absolute_error", "rmse": "neg_root_mean_squared_error", "r2": "r2"}
    model_pipelines: dict[str, Pipeline] = {}
    evaluation: dict[str, Any] = {}
    started = time.perf_counter()
    model_names, skipped_models = available_models()
    for name in model_names:
        estimator = _pipeline(name, features.shape[1])
        cv_result = cross_validate(
            estimator, X_train, y_train,
            cv=cv, groups=groups_train,
            scoring=scoring,
            return_train_score=False,
            error_score="raise",
        )
        estimator.fit(X_train, y_train)
        test_metrics = _regression_metrics(y_test.to_numpy(), estimator.predict(X_test))
        evaluation[name] = {
            "cv": {
                metric: {
                    "mean": float(np.mean(-cv_result[f"test_{metric}"])) if metric in {"mae", "rmse"} else float(np.mean(cv_result[f"test_{metric}"])),
                    "std": float(np.std(-cv_result[f"test_{metric}"])) if metric in {"mae", "rmse"} else float(np.std(cv_result[f"test_{metric}"])),
                }
                for metric in scoring
            },
            "test": test_metrics,
        }
        model_pipelines[name] = estimator

    shap_result: dict[str, Any] = {"summary": [], "holdout_explanations": [], "sample_count": 0}
    shap_image = output_dir / SHAP_PLOT_NAME
    if shap_enabled:
        try:
            from src.explainability.shap_explainer import compute_tree_shap

            shap_result = compute_tree_shap(
                model_pipelines["random_forest"],
                X_test,
                sample_ids=X_test.index.astype(str).tolist(),
                plot_path=shap_image,
            )
            test_predictions = model_pipelines["random_forest"].predict(X_test)
            for detail, actual, predicted in zip(shap_result["holdout_explanations"], y_test, test_predictions):
                detail["actual_ln_ic50"] = float(actual)
                detail["predicted_ln_ic50"] = float(predicted)
        except Exception as exc:
            raise TrainingUnavailableError(f"Training completed, but SHAP generation failed safely: {type(exc).__name__}: {exc}") from exc

    train_ids = set(groups_train.astype(str))
    test_ids = set(groups_test.astype(str))
    run_metadata = {
        "model_version": MODEL_VERSION,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": metadata or {},
        "target": GDSC_TARGET,
        "target_description": "GDSC2 fitted in-vitro natural-log IC50 for Cisplatin; lower values indicate lower measured concentration for 50% inhibition in the assayed cancer cell line.",
        "observation_unit": "unique Sanger cancer cell model × Cisplatin",
        "feature_method": f"Per-training-fold univariate f_regression selection of up to {SELECTED_FEATURE_COUNT} Sanger RNA-seq FPKM genes after log1p and training-fold median imputation.",
        "feature_count": int(features.shape[1]),
        "selected_feature_count": int(len(model_pipelines["ridge"].named_steps["select"].get_support(indices=True))),
        "train_observations": int(len(train_idx)),
        "test_observations": int(len(test_idx)),
        "train_groups": int(len(train_ids)),
        "test_groups": int(len(test_ids)),
        "cv_folds": folds,
        "cv_strategy": "GroupKFold on training data, grouped by Sanger model ID",
        "test_strategy": "80/20 GroupShuffleSplit, grouped by Sanger model ID; held-out test used once after CV",
        "random_seed": RANDOM_SEED,
        "evaluation": evaluation,
        "skipped_models": skipped_models,
        "shap": {
            "method": "TreeSHAP for the fitted RandomForestRegressor",
            "summary": shap_result["summary"],
            "holdout_explanations": shap_result["holdout_explanations"],
            "sample_count": shap_result["sample_count"],
            "plot": SHAP_PLOT_NAME if shap_enabled else None,
            "causal": False,
        },
        "limitations": [
            "Preclinical cancer cell-line assay prediction only; not patient response, treatment selection, or a clinical recommendation.",
            "Single GDSC release and one compound; no cross-study or patient-cohort external validation.",
            "Gene expression associations and SHAP contributions are not causal explanations.",
            "Small matched cohort; results are exploratory and may not generalize to other assays or cell lines.",
        ],
        "training_seconds": float(time.perf_counter() - started),
    }
    bundle = {
        "metadata": run_metadata,
        "models": model_pipelines,
        "feature_names": features.columns.astype(str).tolist(),
    }
    artifact_path = output_dir / ARTIFACT_NAME
    with tempfile.NamedTemporaryFile(dir=output_dir, suffix=".joblib.tmp", delete=False) as tmp:
        temp_artifact = Path(tmp.name)
    try:
        joblib.dump(bundle, temp_artifact, compress=3)
        digest = hashlib.sha256(temp_artifact.read_bytes()).hexdigest()
        os.replace(temp_artifact, artifact_path)
    finally:
        if temp_artifact.exists():
            temp_artifact.unlink()

    registry = {
        "model_version": MODEL_VERSION,
        "artifact": ARTIFACT_NAME,
        "artifact_sha256": digest,
        "dataset": metadata or {},
        "target": GDSC_TARGET,
        "observation_unit": run_metadata["observation_unit"],
        "observations": int(len(features)),
        "feature_count": int(features.shape[1]),
        "train_observations": int(len(train_idx)),
        "test_observations": int(len(test_idx)),
        "cv_folds": folds,
        "random_seed": RANDOM_SEED,
        "evaluation": evaluation,
        "skipped_models": skipped_models,
        "shap_plot": SHAP_PLOT_NAME if shap_enabled else None,
        "limitations": run_metadata["limitations"],
    }
    registry_path = output_dir / REGISTRY_NAME
    registry_path.write_text(json.dumps(registry, indent=2, allow_nan=False), encoding="utf-8")
    return {"available": True, "bundle": bundle, "registry": registry, "artifact_path": artifact_path, "registry_path": registry_path}


def download_gdsc_files(*, project_root: str | Path | None = None) -> list[Path]:
    """Download the two public GDSC sources, refusing to overwrite files."""
    root = Path(project_root) if project_root else PROJECT_ROOT
    output = root / "data" / "external"
    output.mkdir(parents=True, exist_ok=True)
    files = [
        ("gdsc2_dose_response.xlsx", GDSC_DATASET_URLS["dose_response"]),
        ("gdsc_rnaseq.zip", GDSC_DATASET_URLS["expression"]),
    ]
    downloaded = []
    for filename, url in files:
        target = output / filename
        if target.exists():
            if target.stat().st_size == 0:
                target.unlink()
            else:
                continue
        response = requests.get(url, stream=True, timeout=(15, 180))
        response.raise_for_status()
        with tempfile.NamedTemporaryFile(dir=output, suffix=".download", delete=False) as tmp:
            temp = Path(tmp.name)
            try:
                for chunk in response.iter_content(1024 * 1024):
                    if chunk:
                        tmp.write(chunk)
            except Exception:
                temp.unlink(missing_ok=True)
                raise
        os.replace(temp, target)
        downloaded.append(target)
    return downloaded


def train_model(
    records: Any = None,
    *,
    project_root: str | Path | None = None,
    shap_enabled: bool = True,
) -> dict[str, Any]:
    """Train on the validated GDSC dataset; reject annotation-derived labels."""
    if records is not None:
        raise TrainingUnavailableError(
            "ClinPGx reference annotations are not patient-level response labels; pass no records and use the validated GDSC cohort instead."
        )
    try:
        features, target, groups, sample_metadata, dataset_info = load_gdsc_cisplatin_dataset(project_root=project_root)
        trained = train_regression_data(
            features, target, groups,
            metadata=dataset_info,
            project_root=project_root,
            shap_enabled=shap_enabled,
        )
        trained["sample_metadata"] = sample_metadata
        return trained
    except TrainingUnavailableError:
        raise
    except Exception as exc:
        raise TrainingUnavailableError(f"GDSC training could not complete: {type(exc).__name__}: {exc}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Download GDSC files into ignored data/external/.")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()
    if args.download:
        paths = download_gdsc_files(project_root=args.project_root)
        print("Downloaded/available files:", *(str(path) for path in paths), sep="\n")
    result = train_model(project_root=args.project_root)
    for name, report in result["registry"]["evaluation"].items():
        print(name, json.dumps(report, indent=2))
    print("Artifact:", result["artifact_path"])
    print("Registry:", result["registry_path"])


if __name__ == "__main__":
    main()
