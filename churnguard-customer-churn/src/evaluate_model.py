"""Avalia o pipeline do ChurnGuard no holdout e define um limiar operacional."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

if __package__:
    from .train_model import (
        IDENTIFIER_COLUMN,
        load_feature_data,
        split_features_target,
    )
else:
    from train_model import (
        IDENTIFIER_COLUMN,
        load_feature_data,
        split_features_target,
    )


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
)
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_best_model.joblib"
DEFAULT_TRAINING_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"
DEFAULT_METRICS_PATH = PROJECT_ROOT / "reports" / "evaluation_metrics.csv"
DEFAULT_SUMMARY_PATH = PROJECT_ROOT / "reports" / "evaluation_summary.json"
DEFAULT_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

DEFAULT_THRESHOLD = 0.50


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _portable_path(path: Path) -> str:
    resolved_path = _resolve_path(path)
    try:
        return resolved_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved_path)


def load_pipeline(model_path: Path) -> Pipeline:
    """Carrega e valida o pipeline treinado."""
    resolved_path = _resolve_path(model_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Pipeline não encontrado: {resolved_path}. "
            "Execute python src/train_model.py primeiro."
        )
    pipeline = joblib.load(resolved_path)
    if not isinstance(pipeline, Pipeline):
        raise TypeError("O artefato carregado não é um sklearn Pipeline.")
    if not hasattr(pipeline, "predict_proba"):
        raise TypeError("O pipeline precisa implementar predict_proba.")
    return pipeline


def load_training_metadata(metadata_path: Path) -> dict[str, Any]:
    """Carrega os parâmetros usados para reproduzir o split."""
    resolved_path = _resolve_path(metadata_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Metadados de treino não encontrados: {resolved_path}")
    with resolved_path.open("r", encoding="utf-8") as metadata_file:
        metadata = json.load(metadata_file)

    required_keys = {
        "best_model",
        "test_size",
        "random_state",
        "cv_folds",
        "rows_train",
        "rows_holdout",
        "holdout_customer_ids_sha256",
    }
    missing_keys = required_keys.difference(metadata)
    if missing_keys:
        missing = ", ".join(sorted(missing_keys))
        raise ValueError(f"Metadados obrigatórios ausentes: {missing}")
    return metadata


def _customer_ids_hash(
    dataframe: pd.DataFrame,
    indices: pd.Index,
) -> str:
    customer_ids = (
        dataframe.loc[indices, IDENTIFIER_COLUMN]
        .astype(str)
        .sort_values()
        .tolist()
    )
    payload = "\n".join(customer_ids).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def validate_reproduced_split(
    dataframe: pd.DataFrame,
    train_features: pd.DataFrame,
    holdout_features: pd.DataFrame,
    metadata: dict[str, Any],
) -> None:
    """Confirma que o holdout é exatamente o reservado no treinamento."""
    if len(train_features) != int(metadata["rows_train"]):
        raise ValueError("O tamanho do treino não corresponde aos metadados.")
    if len(holdout_features) != int(metadata["rows_holdout"]):
        raise ValueError("O tamanho do holdout não corresponde aos metadados.")
    holdout_hash = _customer_ids_hash(dataframe, holdout_features.index)
    if holdout_hash != metadata["holdout_customer_ids_sha256"]:
        raise ValueError("O conjunto holdout não corresponde ao treinamento.")


def generate_oof_probabilities(
    pipeline: Pipeline,
    train_features: pd.DataFrame,
    train_target: pd.Series,
    cv_folds: int,
    random_state: int,
    n_jobs: int,
) -> np.ndarray:
    """Gera probabilidades out-of-fold sem usar o holdout."""
    cross_validator = StratifiedKFold(
        n_splits=cv_folds,
        shuffle=True,
        random_state=random_state,
    )
    probabilities = cross_val_predict(
        clone(pipeline),
        train_features,
        train_target,
        cv=cross_validator,
        method="predict_proba",
        n_jobs=n_jobs,
    )[:, 1]
    return probabilities


def build_threshold_table(
    target: pd.Series,
    probabilities: np.ndarray,
) -> pd.DataFrame:
    """Calcula precision, recall e F1 para todos os limiares da curva PR."""
    precision_values, recall_values, thresholds = precision_recall_curve(
        target,
        probabilities,
    )
    threshold_table = pd.DataFrame(
        {
            "threshold": thresholds,
            "precision": precision_values[:-1],
            "recall": recall_values[:-1],
        }
    )
    denominator = threshold_table["precision"] + threshold_table["recall"]
    threshold_table["f1"] = np.where(
        denominator.gt(0),
        2
        * threshold_table["precision"]
        * threshold_table["recall"]
        / denominator,
        0.0,
    )
    return threshold_table


def select_operational_threshold(
    threshold_table: pd.DataFrame,
    target_recall: float,
) -> pd.Series:
    """Maximiza precision respeitando uma meta mínima de recall."""
    if not 0 < target_recall <= 1:
        raise ValueError("target_recall deve estar entre 0 e 1.")

    feasible_thresholds = threshold_table.loc[
        threshold_table["recall"].ge(target_recall)
    ]
    if feasible_thresholds.empty:
        raise ValueError(
            f"Nenhum limiar alcançou recall mínimo de {target_recall:.1%}."
        )
    return feasible_thresholds.sort_values(
        ["precision", "f1", "threshold"],
        ascending=False,
    ).iloc[0]


def calculate_metrics(
    target: pd.Series,
    probabilities: np.ndarray,
    threshold: float,
    threshold_name: str,
) -> dict[str, float | int | str]:
    """Calcula métricas preditivas e operacionais para um limiar."""
    predictions = (probabilities >= threshold).astype("int8")
    tn, fp, fn, tp = confusion_matrix(target, predictions, labels=[0, 1]).ravel()
    specificity = tn / (tn + fp) if (tn + fp) else 0.0

    return {
        "threshold_name": threshold_name,
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(target, predictions)),
        "precision": float(precision_score(target, predictions, zero_division=0)),
        "recall": float(recall_score(target, predictions, zero_division=0)),
        "specificity": float(specificity),
        "f1": float(f1_score(target, predictions, zero_division=0)),
        "roc_auc": float(roc_auc_score(target, probabilities)),
        "average_precision": float(
            average_precision_score(target, probabilities)
        ),
        "true_negatives": int(tn),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "true_positives": int(tp),
        "customers_flagged": int(tp + fp),
        "flagged_rate": float((tp + fp) / len(target)),
    }


def _save_figure(figure: plt.Figure, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def plot_confusion_matrix(
    metrics: dict[str, float | int | str],
    output_path: Path,
) -> None:
    matrix = np.array(
        [
            [metrics["true_negatives"], metrics["false_positives"]],
            [metrics["false_negatives"], metrics["true_positives"]],
        ]
    )
    figure, axis = plt.subplots(figsize=(6.5, 5.2))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap=sns.light_palette("#457B9D", as_cmap=True),
        cbar=False,
        linewidths=1.5,
        linecolor="white",
        xticklabels=["Permanece", "Churn"],
        yticklabels=["Permanece", "Churn"],
        ax=axis,
    )
    axis.set_xlabel("Predição")
    axis.set_ylabel("Valor real")
    axis.set_title(
        f"Matriz de confusão — {metrics['threshold_name']} "
        f"(limiar {metrics['threshold']:.3f})"
    )
    _save_figure(figure, output_path)


def plot_roc(
    target: pd.Series,
    probabilities: np.ndarray,
    output_path: Path,
) -> None:
    false_positive_rate, true_positive_rate, _ = roc_curve(target, probabilities)
    auc_value = roc_auc_score(target, probabilities)
    figure, axis = plt.subplots(figsize=(7.2, 5.5))
    axis.plot(
        false_positive_rate,
        true_positive_rate,
        color="#264653",
        linewidth=2.5,
        label=f"Gradient Boosting (AUC = {auc_value:.3f})",
    )
    axis.plot([0, 1], [0, 1], linestyle="--", color="#9AA5AD", label="Aleatório")
    axis.set(
        xlabel="Taxa de falsos positivos",
        ylabel="Taxa de verdadeiros positivos",
        title="Curva ROC no holdout",
    )
    axis.legend(loc="lower right")
    axis.grid(alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def plot_precision_recall(
    target: pd.Series,
    probabilities: np.ndarray,
    operational_threshold: float,
    output_path: Path,
) -> None:
    precision_values, recall_values, thresholds = precision_recall_curve(
        target,
        probabilities,
    )
    average_precision = average_precision_score(target, probabilities)
    threshold_index = int(np.argmin(np.abs(thresholds - operational_threshold)))
    baseline = float(target.mean())

    figure, axis = plt.subplots(figsize=(7.2, 5.5))
    axis.plot(
        recall_values,
        precision_values,
        color="#E45756",
        linewidth=2.5,
        label=f"Gradient Boosting (AP = {average_precision:.3f})",
    )
    axis.axhline(
        baseline,
        linestyle="--",
        color="#9AA5AD",
        label=f"Baseline = {baseline:.3f}",
    )
    axis.scatter(
        recall_values[threshold_index],
        precision_values[threshold_index],
        s=80,
        color="#264653",
        zorder=3,
        label=f"Limiar operacional = {operational_threshold:.3f}",
    )
    axis.set(
        xlabel="Recall",
        ylabel="Precision",
        title="Curva Precision-Recall no holdout",
    )
    axis.legend(loc="lower left")
    axis.grid(alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def plot_threshold_tradeoff(
    threshold_table: pd.DataFrame,
    selected_threshold: float,
    target_recall: float,
    output_path: Path,
) -> None:
    figure, axis = plt.subplots(figsize=(8.2, 5.5))
    axis.plot(
        threshold_table["threshold"],
        threshold_table["precision"],
        label="Precision",
        color="#457B9D",
        linewidth=2,
    )
    axis.plot(
        threshold_table["threshold"],
        threshold_table["recall"],
        label="Recall",
        color="#E45756",
        linewidth=2,
    )
    axis.plot(
        threshold_table["threshold"],
        threshold_table["f1"],
        label="F1",
        color="#2A9D8F",
        linewidth=2,
    )
    axis.axhline(
        target_recall,
        linestyle=":",
        color="#E45756",
        alpha=0.8,
        label=f"Meta de recall = {target_recall:.0%}",
    )
    axis.axvline(
        selected_threshold,
        linestyle="--",
        color="#264653",
        label=f"Limiar escolhido = {selected_threshold:.3f}",
    )
    axis.set(
        xlabel="Limiar de decisão",
        ylabel="Métrica",
        title="Trade-off de limiar nas previsões out-of-fold do treino",
        xlim=(0, 1),
        ylim=(0, 1.02),
    )
    axis.legend(loc="best")
    axis.grid(alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def save_evaluation_artifacts(
    metrics_table: pd.DataFrame,
    summary: dict[str, Any],
    metrics_path: Path,
    summary_path: Path,
) -> tuple[Path, Path]:
    resolved_metrics_path = _resolve_path(metrics_path)
    resolved_summary_path = _resolve_path(summary_path)
    resolved_metrics_path.parent.mkdir(parents=True, exist_ok=True)
    resolved_summary_path.parent.mkdir(parents=True, exist_ok=True)

    metrics_table.to_csv(
        resolved_metrics_path,
        index=False,
        encoding="utf-8",
        float_format="%.6f",
    )
    with resolved_summary_path.open("w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, ensure_ascii=False, indent=2)
    return resolved_metrics_path, resolved_summary_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Avalia o melhor pipeline ChurnGuard no holdout."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument(
        "--training-metadata",
        type=Path,
        default=DEFAULT_TRAINING_METADATA_PATH,
    )
    parser.add_argument("--metrics-output", type=Path, default=DEFAULT_METRICS_PATH)
    parser.add_argument("--summary-output", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument(
        "--target-recall",
        type=float,
        default=0.75,
        help="Recall mínimo usado para definir o limiar com OOF do treino.",
    )
    parser.add_argument(
        "--n-jobs",
        type=int,
        default=-1,
        help="Processos paralelos usados nas previsões out-of-fold.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sns.set_theme(style="whitegrid", context="notebook")

    feature_dataframe = load_feature_data(args.input)
    pipeline = load_pipeline(args.model)
    training_metadata = load_training_metadata(args.training_metadata)

    random_state = int(training_metadata["random_state"])
    cv_folds = int(training_metadata["cv_folds"])
    test_size = float(training_metadata["test_size"])
    (
        train_features,
        holdout_features,
        train_target,
        holdout_target,
    ) = split_features_target(
        feature_dataframe,
        test_size=test_size,
        random_state=random_state,
    )
    validate_reproduced_split(
        feature_dataframe,
        train_features,
        holdout_features,
        training_metadata,
    )

    print("Gerando probabilidades out-of-fold para definir o limiar...")
    oof_probabilities = generate_oof_probabilities(
        pipeline,
        train_features,
        train_target,
        cv_folds=cv_folds,
        random_state=random_state,
        n_jobs=args.n_jobs,
    )
    threshold_table = build_threshold_table(train_target, oof_probabilities)
    selected_threshold_row = select_operational_threshold(
        threshold_table,
        target_recall=args.target_recall,
    )
    operational_threshold = float(selected_threshold_row["threshold"])

    print("Avaliando uma única vez no holdout reservado...")
    holdout_probabilities = pipeline.predict_proba(holdout_features)[:, 1]
    default_metrics = calculate_metrics(
        holdout_target,
        holdout_probabilities,
        threshold=DEFAULT_THRESHOLD,
        threshold_name="default_0_50",
    )
    operational_metrics = calculate_metrics(
        holdout_target,
        holdout_probabilities,
        threshold=operational_threshold,
        threshold_name="operational",
    )
    metrics_table = pd.DataFrame([default_metrics, operational_metrics])

    figures_dir = _resolve_path(args.figures_dir)
    figure_paths = {
        "confusion_matrix_default": figures_dir
        / "confusion_matrix_default.png",
        "confusion_matrix_operational": figures_dir
        / "confusion_matrix_operational.png",
        "roc_curve": figures_dir / "roc_curve.png",
        "precision_recall_curve": figures_dir / "precision_recall_curve.png",
        "threshold_tradeoff": figures_dir / "threshold_tradeoff.png",
    }
    plot_confusion_matrix(
        default_metrics,
        figure_paths["confusion_matrix_default"],
    )
    plot_confusion_matrix(
        operational_metrics,
        figure_paths["confusion_matrix_operational"],
    )
    plot_roc(
        holdout_target,
        holdout_probabilities,
        figure_paths["roc_curve"],
    )
    plot_precision_recall(
        holdout_target,
        holdout_probabilities,
        operational_threshold,
        figure_paths["precision_recall_curve"],
    )
    plot_threshold_tradeoff(
        threshold_table,
        operational_threshold,
        args.target_recall,
        figure_paths["threshold_tradeoff"],
    )

    summary = {
        "project": "ChurnGuard — Customer Churn Prediction",
        "model": training_metadata["best_model"],
        "holdout_evaluated": True,
        "holdout_rows": int(len(holdout_features)),
        "holdout_customer_ids_sha256": training_metadata[
            "holdout_customer_ids_sha256"
        ],
        "threshold_selection": {
            "source": "out_of_fold_training_predictions",
            "cv_folds": cv_folds,
            "objective": "maximize_precision_with_minimum_recall",
            "target_recall": args.target_recall,
            "selected_threshold": operational_threshold,
            "oof_precision": float(selected_threshold_row["precision"]),
            "oof_recall": float(selected_threshold_row["recall"]),
            "oof_f1": float(selected_threshold_row["f1"]),
        },
        "holdout_metrics": {
            "default_0_50": default_metrics,
            "operational": operational_metrics,
        },
        "artifacts": {
            name: _portable_path(path) for name, path in figure_paths.items()
        },
    }
    metrics_path, summary_path = save_evaluation_artifacts(
        metrics_table,
        summary,
        metrics_path=args.metrics_output,
        summary_path=args.summary_output,
    )

    print("\nMétricas no holdout:")
    display_columns = [
        "threshold_name",
        "threshold",
        "accuracy",
        "precision",
        "recall",
        "specificity",
        "f1",
        "roc_auc",
        "average_precision",
        "false_negatives",
        "customers_flagged",
    ]
    print(metrics_table[display_columns].to_string(index=False))
    print(f"\nMétricas: {metrics_path}")
    print(f"Resumo: {summary_path}")
    print(f"Figuras: {figures_dir}")


if __name__ == "__main__":
    main()
