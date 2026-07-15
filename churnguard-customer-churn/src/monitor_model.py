"""Cria baseline de dados e monitora drift e desempenho do ChurnGuard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
DEFAULT_TRAINING_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"
DEFAULT_BASELINE_PATH = PROJECT_ROOT / "reports" / "monitoring_baseline.json"
DEFAULT_EVALUATION_PATH = PROJECT_ROOT / "reports" / "evaluation_summary.json"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_production_model.joblib"
DEFAULT_DRIFT_PATH = PROJECT_ROOT / "reports" / "monitoring_drift.csv"
DEFAULT_SUMMARY_PATH = PROJECT_ROOT / "reports" / "monitoring_summary.json"

MISSING_LABEL = "__MISSING__"
OTHER_LABEL = "__OTHER__"


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def load_json(path: Path, description: str) -> dict[str, Any]:
    resolved = _resolve_path(path)
    if not resolved.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {resolved}")
    with resolved.open("r", encoding="utf-8") as json_file:
        return json.load(json_file)


def load_dataframe(path: Path) -> pd.DataFrame:
    resolved = _resolve_path(path)
    if not resolved.is_file():
        raise FileNotFoundError(f"Base de monitoramento não encontrada: {resolved}")
    dataframe = pd.read_csv(resolved)
    if dataframe.empty:
        raise ValueError("A base de monitoramento está vazia.")
    return dataframe


def _numeric_distribution(series: pd.Series, cut_points: list[float]) -> dict[str, float]:
    numeric = pd.to_numeric(series, errors="coerce")
    labels = np.searchsorted(np.asarray(cut_points), numeric.dropna(), side="right")
    counts = pd.Series(labels).value_counts().to_dict()
    total = len(numeric)
    proportions = {
        f"bin_{index}": float(counts.get(index, 0) / total)
        for index in range(len(cut_points) + 1)
    }
    proportions[MISSING_LABEL] = float(numeric.isna().sum() / total)
    return proportions


def _categorical_distribution(
    series: pd.Series,
    known_categories: list[str] | None = None,
) -> tuple[list[str], dict[str, float]]:
    values = series.astype("string").fillna(MISSING_LABEL)
    if known_categories is None:
        categories = sorted(
            value for value in values.unique().tolist() if value != MISSING_LABEL
        )
    else:
        categories = known_categories
        values = values.where(values.isin(categories + [MISSING_LABEL]), OTHER_LABEL)
    total = len(values)
    counts = values.value_counts(dropna=False)
    proportions = {
        category: float(counts.get(category, 0) / total) for category in categories
    }
    proportions[OTHER_LABEL] = float(counts.get(OTHER_LABEL, 0) / total)
    proportions[MISSING_LABEL] = float(counts.get(MISSING_LABEL, 0) / total)
    return categories, proportions


def calculate_psi(
    expected: dict[str, float],
    actual: dict[str, float],
    epsilon: float = 1e-6,
) -> float:
    """Calcula Population Stability Index para distribuições alinhadas."""
    keys = sorted(set(expected) | set(actual))
    psi = 0.0
    for key in keys:
        expected_value = max(float(expected.get(key, 0.0)), epsilon)
        actual_value = max(float(actual.get(key, 0.0)), epsilon)
        psi += (actual_value - expected_value) * np.log(
            actual_value / expected_value
        )
    return float(psi)


def drift_status(psi: float) -> str:
    if psi < 0.10:
        return "Estável"
    if psi < 0.25:
        return "Atenção"
    return "Crítico"


def create_monitoring_baseline(
    dataframe: pd.DataFrame,
    numeric_features: list[str],
    categorical_features: list[str],
    n_bins: int = 10,
) -> dict[str, Any]:
    if n_bins < 3:
        raise ValueError("n_bins deve ser maior ou igual a 3.")
    required = set(numeric_features + categorical_features)
    missing = required.difference(dataframe.columns)
    if missing:
        raise ValueError(f"Features ausentes: {', '.join(sorted(missing))}")

    numeric_profiles: dict[str, Any] = {}
    for feature in numeric_features:
        numeric = pd.to_numeric(dataframe[feature], errors="coerce")
        quantiles = numeric.dropna().quantile(np.linspace(0, 1, n_bins + 1))
        cut_points = sorted(set(float(value) for value in quantiles.iloc[1:-1]))
        numeric_profiles[feature] = {
            "cut_points": cut_points,
            "proportions": _numeric_distribution(numeric, cut_points),
        }

    categorical_profiles: dict[str, Any] = {}
    for feature in categorical_features:
        categories, proportions = _categorical_distribution(dataframe[feature])
        categorical_profiles[feature] = {
            "categories": categories,
            "proportions": proportions,
        }

    return {
        "project": "ChurnGuard — Customer Churn Prediction",
        "reference_scope": "full_historical_feature_table_used_by_production_model",
        "reference_rows": int(len(dataframe)),
        "feature_order": numeric_features + categorical_features,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "numeric_profiles": numeric_profiles,
        "categorical_profiles": categorical_profiles,
        "psi_thresholds": {"stable_below": 0.10, "critical_at_or_above": 0.25},
    }


def compare_to_baseline(
    dataframe: pd.DataFrame,
    baseline: dict[str, Any],
) -> pd.DataFrame:
    required = set(baseline["feature_order"])
    missing = required.difference(dataframe.columns)
    if missing:
        raise ValueError(f"Features ausentes na base atual: {', '.join(sorted(missing))}")

    records: list[dict[str, object]] = []
    for feature in baseline["numeric_features"]:
        profile = baseline["numeric_profiles"][feature]
        actual = _numeric_distribution(dataframe[feature], profile["cut_points"])
        psi = calculate_psi(profile["proportions"], actual)
        records.append(
            {"feature": feature, "feature_type": "numeric", "psi": psi, "status": drift_status(psi)}
        )
    for feature in baseline["categorical_features"]:
        profile = baseline["categorical_profiles"][feature]
        _, actual = _categorical_distribution(dataframe[feature], profile["categories"])
        psi = calculate_psi(profile["proportions"], actual)
        records.append(
            {"feature": feature, "feature_type": "categorical", "psi": psi, "status": drift_status(psi)}
        )
    return pd.DataFrame(records).sort_values("psi", ascending=False, ignore_index=True)


def calculate_current_performance(
    dataframe: pd.DataFrame,
    feature_order: list[str],
    model_path: Path,
    threshold: float,
) -> dict[str, float] | None:
    if "churn_binary" not in dataframe.columns:
        return None
    target = dataframe["churn_binary"]
    if target.isna().any() or set(target.unique()) != {0, 1}:
        return None
    model = joblib.load(_resolve_path(model_path))
    probabilities = model.predict_proba(dataframe[feature_order])[:, 1]
    predictions = (probabilities >= threshold).astype("int8")
    return {
        "rows": int(len(dataframe)),
        "churn_rate": float(target.mean()),
        "roc_auc": float(roc_auc_score(target, probabilities)),
        "average_precision": float(average_precision_score(target, probabilities)),
        "brier_score": float(brier_score_loss(target, probabilities)),
        "precision_at_operational_threshold": float(
            precision_score(target, predictions, zero_division=0)
        ),
        "recall_at_operational_threshold": float(
            recall_score(target, predictions, zero_division=0)
        ),
        "operational_threshold": float(threshold),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Cria baseline ou monitora o ChurnGuard.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--create-baseline", action="store_true")
    parser.add_argument("--training-metadata", type=Path, default=DEFAULT_TRAINING_METADATA_PATH)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE_PATH)
    parser.add_argument("--evaluation", type=Path, default=DEFAULT_EVALUATION_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--drift-output", type=Path, default=DEFAULT_DRIFT_PATH)
    parser.add_argument("--summary-output", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--n-bins", type=int, default=10)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataframe = load_dataframe(args.input)
    baseline_path = _resolve_path(args.baseline)

    if args.create_baseline:
        metadata = load_json(args.training_metadata, "Metadados de treinamento")
        baseline = create_monitoring_baseline(
            dataframe,
            numeric_features=metadata["numeric_features"],
            categorical_features=metadata["categorical_features"],
            n_bins=args.n_bins,
        )
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        with baseline_path.open("w", encoding="utf-8") as baseline_file:
            json.dump(baseline, baseline_file, ensure_ascii=False, indent=2)
        print(f"Baseline criada com {baseline['reference_rows']:,} linhas: {baseline_path}")
        return

    baseline = load_json(args.baseline, "Baseline de monitoramento")
    drift = compare_to_baseline(dataframe, baseline)
    drift_path = _resolve_path(args.drift_output)
    summary_path = _resolve_path(args.summary_output)
    drift_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    drift.to_csv(drift_path, index=False, encoding="utf-8", float_format="%.8f")

    evaluation = load_json(args.evaluation, "Resumo de avaliação")
    threshold = float(evaluation["threshold_selection"]["selected_threshold"])
    performance = calculate_current_performance(
        dataframe,
        baseline["feature_order"],
        args.model,
        threshold,
    )
    summary = {
        "project": "ChurnGuard — Customer Churn Prediction",
        "current_rows": int(len(dataframe)),
        "features_monitored": int(len(drift)),
        "stable_features": int(drift["status"].eq("Estável").sum()),
        "attention_features": int(drift["status"].eq("Atenção").sum()),
        "critical_features": int(drift["status"].eq("Crítico").sum()),
        "maximum_psi": float(drift["psi"].max()),
        "current_performance": performance,
        "interpretation_note": (
            "PSI sinaliza mudança de distribuição, não causa de degradação. "
            "Investigue features críticas antes de retreinar automaticamente."
        ),
    }
    with summary_path.open("w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, ensure_ascii=False, indent=2)
    print(drift.head(10).to_string(index=False))
    print(f"\nDrift: {drift_path}")
    print(f"Resumo: {summary_path}")


if __name__ == "__main__":
    main()
