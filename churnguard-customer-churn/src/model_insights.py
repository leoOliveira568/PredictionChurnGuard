"""Gera explicabilidade global e diagnóstico de calibração do ChurnGuard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.inspection import permutation_importance
from sklearn.metrics import brier_score_loss, log_loss

if __package__:
    from .evaluate_model import (
        load_pipeline,
        load_training_metadata,
        validate_reproduced_split,
    )
    from .train_model import load_feature_data, split_features_target
else:
    from evaluate_model import (
        load_pipeline,
        load_training_metadata,
        validate_reproduced_split,
    )
    from train_model import load_feature_data, split_features_target


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_best_model.joblib"
DEFAULT_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"
DEFAULT_IMPORTANCE_PATH = PROJECT_ROOT / "reports" / "feature_importance.csv"
DEFAULT_CALIBRATION_PATH = PROJECT_ROOT / "reports" / "calibration_table.csv"
DEFAULT_SUMMARY_PATH = PROJECT_ROOT / "reports" / "model_diagnostics.json"
DEFAULT_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _portable_path(path: Path) -> str:
    resolved = _resolve_path(path)
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved)


def build_calibration_table(
    target: pd.Series,
    probabilities: np.ndarray,
    n_bins: int = 10,
) -> pd.DataFrame:
    """Agrupa probabilidades em quantis e compara previsão com churn observado."""
    if n_bins < 3:
        raise ValueError("n_bins deve ser maior ou igual a 3.")
    if len(target) != len(probabilities):
        raise ValueError("Target e probabilidades devem ter o mesmo tamanho.")
    if not np.isfinite(probabilities).all():
        raise ValueError("As probabilidades contêm valores não finitos.")
    if not ((probabilities >= 0) & (probabilities <= 1)).all():
        raise ValueError("As probabilidades devem estar entre 0 e 1.")

    calibration = pd.DataFrame(
        {
            "target": np.asarray(target, dtype="int8"),
            "probability": probabilities,
        }
    )
    calibration["bin"] = pd.qcut(
        calibration["probability"],
        q=n_bins,
        labels=False,
        duplicates="drop",
    )
    table = (
        calibration.groupby("bin", observed=True)
        .agg(
            customers=("target", "size"),
            probability_min=("probability", "min"),
            probability_max=("probability", "max"),
            average_probability=("probability", "mean"),
            observed_churn_rate=("target", "mean"),
        )
        .reset_index()
    )
    table["absolute_gap"] = (
        table["average_probability"] - table["observed_churn_rate"]
    ).abs()
    table["sample_share"] = table["customers"] / len(calibration)
    table["weighted_gap"] = table["absolute_gap"] * table["sample_share"]
    table["bin"] = table["bin"].astype("int16") + 1
    return table


def calculate_calibration_metrics(
    target: pd.Series,
    probabilities: np.ndarray,
    calibration_table: pd.DataFrame,
) -> dict[str, float]:
    """Calcula métricas de qualidade probabilística no holdout."""
    clipped = np.clip(probabilities, 1e-8, 1 - 1e-8)
    return {
        "brier_score": float(brier_score_loss(target, probabilities)),
        "log_loss": float(log_loss(target, clipped, labels=[0, 1])),
        "expected_calibration_error": float(calibration_table["weighted_gap"].sum()),
        "maximum_calibration_error": float(calibration_table["absolute_gap"].max()),
        "average_probability": float(np.mean(probabilities)),
        "observed_churn_rate": float(np.mean(target)),
    }


def calculate_permutation_importance(
    pipeline: Any,
    features: pd.DataFrame,
    target: pd.Series,
    n_repeats: int,
    random_state: int,
    n_jobs: int,
) -> pd.DataFrame:
    """Mede importância das colunas originais pela queda de ROC-AUC."""
    if n_repeats < 3:
        raise ValueError("n_repeats deve ser maior ou igual a 3.")
    result = permutation_importance(
        pipeline,
        features,
        target,
        scoring="roc_auc",
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=n_jobs,
    )
    importance = pd.DataFrame(
        {
            "feature": features.columns,
            "importance_mean": result.importances_mean,
            "importance_std": result.importances_std,
        }
    ).sort_values("importance_mean", ascending=False, ignore_index=True)
    importance.insert(0, "rank", range(1, len(importance) + 1))
    importance["importance_lower_approx"] = (
        importance["importance_mean"] - 2 * importance["importance_std"]
    )
    importance["importance_upper_approx"] = (
        importance["importance_mean"] + 2 * importance["importance_std"]
    )
    importance["positive_importance"] = importance["importance_mean"].clip(lower=0)
    return importance


def plot_feature_importance(importance: pd.DataFrame, output_path: Path) -> None:
    top = importance.head(15).sort_values("importance_mean")
    figure, axis = plt.subplots(figsize=(9.2, 6.6))
    colors = ["#E45756" if value > 0 else "#9AA5AD" for value in top["importance_mean"]]
    axis.barh(
        top["feature"],
        top["importance_mean"],
        xerr=top["importance_std"],
        color=colors,
        alpha=0.92,
        capsize=3,
    )
    axis.axvline(0, color="#263238", linewidth=0.8)
    axis.set(
        xlabel="Queda média de ROC-AUC após permutação",
        ylabel="Variável",
        title="Importância global das variáveis no holdout",
    )
    axis.grid(axis="x", alpha=0.2)
    sns.despine()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def plot_calibration(calibration: pd.DataFrame, output_path: Path) -> None:
    figure, (axis_curve, axis_count) = plt.subplots(
        2,
        1,
        figsize=(8.2, 7.4),
        gridspec_kw={"height_ratios": [3, 1]},
    )
    axis_curve.plot([0, 1], [0, 1], "--", color="#9AA5AD", label="Calibração ideal")
    axis_curve.plot(
        calibration["average_probability"],
        calibration["observed_churn_rate"],
        marker="o",
        linewidth=2.2,
        color="#2A9D8F",
        label="Gradient Boosting",
    )
    axis_curve.set(
        xlim=(0, 1),
        ylim=(0, 1),
        xlabel="Probabilidade média prevista",
        ylabel="Churn observado",
        title="Curva de calibração no holdout",
    )
    axis_curve.legend(loc="upper left")
    axis_curve.grid(alpha=0.2)

    axis_count.bar(
        calibration["bin"].astype(str),
        calibration["customers"],
        color="#457B9D",
    )
    axis_count.set(xlabel="Decil de probabilidade", ylabel="Clientes")
    axis_count.grid(axis="y", alpha=0.2)
    sns.despine()
    figure.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Gera explicabilidade global e calibração do ChurnGuard."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--training-metadata", type=Path, default=DEFAULT_METADATA_PATH)
    parser.add_argument("--importance-output", type=Path, default=DEFAULT_IMPORTANCE_PATH)
    parser.add_argument("--calibration-output", type=Path, default=DEFAULT_CALIBRATION_PATH)
    parser.add_argument("--summary-output", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument("--n-repeats", type=int, default=12)
    parser.add_argument("--calibration-bins", type=int, default=10)
    parser.add_argument("--n-jobs", type=int, default=-1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sns.set_theme(style="whitegrid", context="notebook")

    dataframe = load_feature_data(args.input)
    pipeline = load_pipeline(args.model)
    metadata = load_training_metadata(args.training_metadata)
    train_features, holdout_features, _, holdout_target = split_features_target(
        dataframe,
        test_size=float(metadata["test_size"]),
        random_state=int(metadata["random_state"]),
    )
    validate_reproduced_split(
        dataframe,
        train_features,
        holdout_features,
        metadata,
    )

    print("Calculando probabilidades e calibração no holdout...")
    probabilities = pipeline.predict_proba(holdout_features)[:, 1]
    calibration = build_calibration_table(
        holdout_target,
        probabilities,
        n_bins=args.calibration_bins,
    )
    calibration_metrics = calculate_calibration_metrics(
        holdout_target,
        probabilities,
        calibration,
    )

    print("Calculando permutation importance no holdout...")
    importance = calculate_permutation_importance(
        pipeline,
        holdout_features,
        holdout_target,
        n_repeats=args.n_repeats,
        random_state=int(metadata["random_state"]),
        n_jobs=args.n_jobs,
    )

    importance_path = _resolve_path(args.importance_output)
    calibration_path = _resolve_path(args.calibration_output)
    summary_path = _resolve_path(args.summary_output)
    for path in (importance_path, calibration_path, summary_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    importance.to_csv(importance_path, index=False, encoding="utf-8", float_format="%.8f")
    calibration.to_csv(calibration_path, index=False, encoding="utf-8", float_format="%.8f")

    figures_dir = _resolve_path(args.figures_dir)
    importance_figure = figures_dir / "feature_importance.png"
    calibration_figure = figures_dir / "calibration_curve.png"
    plot_feature_importance(importance, importance_figure)
    plot_calibration(calibration, calibration_figure)

    summary = {
        "project": "ChurnGuard — Customer Churn Prediction",
        "model": metadata["best_model"],
        "evaluation_scope": "untouched_holdout_reserved_during_training",
        "holdout_rows": int(len(holdout_features)),
        "holdout_customer_ids_sha256": metadata["holdout_customer_ids_sha256"],
        "explainability": {
            "method": "permutation_importance",
            "scoring": "roc_auc",
            "n_repeats": args.n_repeats,
            "top_features": importance.head(10)[
                ["feature", "importance_mean", "importance_std"]
            ].to_dict(orient="records"),
            "interpretation_note": (
                "A importância representa a queda de ROC-AUC após permutar uma coluna. "
                "Variáveis correlacionadas e features derivadas podem dividir importância."
            ),
        },
        "calibration": {
            "n_quantile_bins": int(len(calibration)),
            **calibration_metrics,
            "interpretation_note": (
                "A calibração foi diagnosticada, mas nenhum calibrador foi escolhido ou "
                "ajustado usando o holdout. As probabilidades seguem indicadas para ranking."
            ),
        },
        "artifacts": {
            "feature_importance": _portable_path(importance_path),
            "calibration_table": _portable_path(calibration_path),
            "feature_importance_figure": _portable_path(importance_figure),
            "calibration_figure": _portable_path(calibration_figure),
        },
    }
    with summary_path.open("w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, ensure_ascii=False, indent=2)

    print("\nTop 10 variáveis por permutation importance:")
    print(importance.head(10)[["rank", "feature", "importance_mean"]].to_string(index=False))
    print("\nCalibração no holdout:")
    for metric, value in calibration_metrics.items():
        print(f"- {metric}: {value:.6f}")
    print(f"\nResumo: {summary_path}")


if __name__ == "__main__":
    main()
