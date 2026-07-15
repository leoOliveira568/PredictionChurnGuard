"""Segmenta clientes por risco e cria uma fila priorizada de retenção."""

from __future__ import annotations

import argparse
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
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

if __package__:
    from .train_model import (
        EXCLUDED_MODEL_COLUMNS,
        TARGET_COLUMN,
        load_feature_data,
    )
else:
    from train_model import (
        EXCLUDED_MODEL_COLUMNS,
        TARGET_COLUMN,
        load_feature_data,
    )


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
)
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_best_model.joblib"
DEFAULT_EVALUATION_PATH = PROJECT_ROOT / "reports" / "evaluation_summary.json"
DEFAULT_TRAINING_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"
DEFAULT_SEGMENTS_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_risk_segments.csv"
)
DEFAULT_PRIORITY_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_retention_priority.csv"
)
DEFAULT_SUMMARY_PATH = PROJECT_ROOT / "reports" / "risk_segment_summary.csv"
DEFAULT_METADATA_PATH = PROJECT_ROOT / "reports" / "risk_segmentation.json"
DEFAULT_PRODUCTION_MODEL_PATH = (
    PROJECT_ROOT / "models" / "churnguard_production_model.joblib"
)
DEFAULT_FIGURES_DIR = PROJECT_ROOT / "reports" / "figures"

RISK_ORDER = ["Baixo risco", "Médio risco", "Alto risco"]
RISK_COLORS = {
    "Baixo risco": "#2A9D8F",
    "Médio risco": "#F4A261",
    "Alto risco": "#E45756",
}
ACTION_BY_SEGMENT = {
    "Baixo risco": "Relacionamento regular",
    "Médio risco": "Monitoramento e oferta segmentada",
    "Alto risco": "Contato de retenção prioritário",
}


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _portable_path(path: Path) -> str:
    resolved_path = _resolve_path(path)
    try:
        return resolved_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved_path)


def load_json(path: Path, description: str) -> dict[str, Any]:
    resolved_path = _resolve_path(path)
    if not resolved_path.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {resolved_path}")
    with resolved_path.open("r", encoding="utf-8") as json_file:
        return json.load(json_file)


def load_pipeline(model_path: Path) -> Pipeline:
    resolved_path = _resolve_path(model_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(f"Pipeline não encontrado: {resolved_path}")
    pipeline = joblib.load(resolved_path)
    if not isinstance(pipeline, Pipeline) or not hasattr(
        pipeline,
        "predict_proba",
    ):
        raise TypeError("O artefato precisa ser um Pipeline com predict_proba.")
    return pipeline


def build_model_matrix(
    dataframe: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.Series]:
    feature_columns = [
        column
        for column in dataframe.columns
        if column not in EXCLUDED_MODEL_COLUMNS
    ]
    features = dataframe[feature_columns]
    target = dataframe[TARGET_COLUMN].astype("int8")
    return features, target


def generate_historical_oof_scores(
    pipeline: Pipeline,
    features: pd.DataFrame,
    target: pd.Series,
    cv_folds: int,
    random_state: int,
    n_jobs: int,
) -> np.ndarray:
    """Gera um score para cada cliente sem treiná-lo em sua própria linha."""
    cross_validator = StratifiedKFold(
        n_splits=cv_folds,
        shuffle=True,
        random_state=random_state,
    )
    scores = cross_val_predict(
        clone(pipeline),
        features,
        target,
        cv=cross_validator,
        method="predict_proba",
        n_jobs=n_jobs,
    )[:, 1]
    if not np.isfinite(scores).all() or not ((scores >= 0) & (scores <= 1)).all():
        raise ValueError("Foram geradas probabilidades inválidas.")
    return scores


def assign_risk_segments(
    probabilities: np.ndarray,
    medium_threshold: float,
    high_threshold: float,
) -> pd.Categorical:
    if not 0 < medium_threshold < high_threshold < 1:
        raise ValueError(
            "Os limiares devem respeitar 0 < médio < alto < 1."
        )
    return pd.cut(
        probabilities,
        bins=[float("-inf"), medium_threshold, high_threshold, float("inf")],
        labels=RISK_ORDER,
        right=False,
        ordered=True,
    )


def build_segmented_table(
    dataframe: pd.DataFrame,
    probabilities: np.ndarray,
    medium_threshold: float,
    high_threshold: float,
) -> pd.DataFrame:
    segmented = dataframe.copy()
    segmented["customer_status"] = segmented["churn_binary"].map(
        {0: "Ativo", 1: "Churn observado"}
    )
    segmented["churn_probability"] = probabilities
    segmented["risk_segment"] = assign_risk_segments(
        probabilities,
        medium_threshold,
        high_threshold,
    )
    segmented["risk_rank"] = (
        segmented["churn_probability"]
        .rank(method="first", ascending=False)
        .astype("int32")
    )
    segmented["recommended_action"] = (
        segmented["risk_segment"].astype("string").map(ACTION_BY_SEGMENT)
    )

    leading_columns = [
        "customer_id",
        "customer_status",
        "churn_probability",
        "risk_segment",
        "risk_rank",
        "recommended_action",
    ]
    remaining_columns = [
        column for column in segmented.columns if column not in leading_columns
    ]
    return segmented[leading_columns + remaining_columns]


def build_retention_priority(segmented: pd.DataFrame) -> pd.DataFrame:
    """Seleciona clientes ativos de risco médio ou alto."""
    priority = segmented.loc[
        segmented["customer_status"].eq("Ativo")
        & segmented["risk_segment"].isin(["Médio risco", "Alto risco"])
    ].copy()
    priority["campaign_tier"] = priority["risk_segment"].map(
        {"Alto risco": "1 - Imediata", "Médio risco": "2 - Monitoramento"}
    )
    priority["_segment_order"] = priority["risk_segment"].map(
        {"Alto risco": 0, "Médio risco": 1}
    )
    priority = priority.sort_values(
        ["_segment_order", "churn_probability", "monthly_charges"],
        ascending=[True, False, False],
    ).drop(columns="_segment_order")
    priority.insert(
        0,
        "retention_priority_rank",
        range(1, len(priority) + 1),
    )

    selected_columns = [
        "retention_priority_rank",
        "customer_id",
        "risk_segment",
        "churn_probability",
        "campaign_tier",
        "recommended_action",
        "contract",
        "tenure",
        "monthly_charges",
        "total_charges",
        "payment_method",
        "internet_service",
        "tech_support",
        "online_security",
        "total_services",
        "is_new_customer",
        "is_month_to_month",
        "uses_electronic_check",
    ]
    return priority[selected_columns].reset_index(drop=True)


def build_segment_summary(segmented: pd.DataFrame) -> pd.DataFrame:
    summary = (
        segmented.groupby("risk_segment", observed=True)
        .agg(
            customers=("customer_id", "size"),
            active_customers=(
                "customer_status",
                lambda values: int(values.eq("Ativo").sum()),
            ),
            observed_churns=("churn_binary", "sum"),
            average_probability=("churn_probability", "mean"),
            observed_churn_rate=("churn_binary", "mean"),
            average_tenure=("tenure", "mean"),
            average_monthly_charges=("monthly_charges", "mean"),
        )
        .reindex(RISK_ORDER)
        .reset_index()
    )
    summary["customer_share"] = summary["customers"] / len(segmented)
    summary["active_share"] = (
        summary["active_customers"]
        / int(segmented["customer_status"].eq("Ativo").sum())
    )
    return summary


def _save_figure(figure: plt.Figure, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def plot_active_segment_distribution(
    summary: pd.DataFrame,
    output_path: Path,
) -> None:
    figure, axis = plt.subplots(figsize=(7.5, 5.2))
    colors = [RISK_COLORS[segment] for segment in summary["risk_segment"]]
    bars = axis.bar(
        summary["risk_segment"].astype(str),
        summary["active_customers"],
        color=colors,
    )
    axis.bar_label(bars, fmt="%.0f", padding=4)
    axis.set(
        xlabel="Segmento de risco",
        ylabel="Clientes ativos",
        title="Distribuição dos clientes ativos por risco",
    )
    axis.grid(axis="y", alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def plot_segment_quality(
    summary: pd.DataFrame,
    output_path: Path,
) -> None:
    x_positions = np.arange(len(summary))
    width = 0.36
    figure, axis = plt.subplots(figsize=(8, 5.4))
    probability_bars = axis.bar(
        x_positions - width / 2,
        summary["average_probability"],
        width,
        label="Probabilidade média",
        color="#457B9D",
    )
    churn_bars = axis.bar(
        x_positions + width / 2,
        summary["observed_churn_rate"],
        width,
        label="Churn observado",
        color="#E45756",
    )
    axis.bar_label(
        probability_bars,
        labels=[f"{value:.1%}" for value in summary["average_probability"]],
        padding=3,
    )
    axis.bar_label(
        churn_bars,
        labels=[f"{value:.1%}" for value in summary["observed_churn_rate"]],
        padding=3,
    )
    axis.set_xticks(x_positions, summary["risk_segment"].astype(str))
    axis.set(
        xlabel="Segmento de risco",
        ylabel="Taxa",
        title="Coerência entre score e churn observado",
        ylim=(0, max(summary["observed_churn_rate"].max() * 1.25, 0.75)),
    )
    axis.yaxis.set_major_formatter(
        plt.FuncFormatter(lambda value, _: f"{value:.0%}")
    )
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def plot_active_risk_by_contract(
    segmented: pd.DataFrame,
    output_path: Path,
) -> None:
    active = segmented.loc[segmented["customer_status"].eq("Ativo")].copy()
    contract_labels = {
        "Month-to-month": "Mensal",
        "One year": "Um ano",
        "Two year": "Dois anos",
    }
    active["contract_label"] = active["contract"].map(contract_labels)
    cross_table = pd.crosstab(
        active["contract_label"],
        active["risk_segment"],
        normalize="index",
    ).reindex(
        index=["Mensal", "Um ano", "Dois anos"],
        columns=RISK_ORDER,
        fill_value=0,
    )

    figure, axis = plt.subplots(figsize=(8.2, 5.5))
    bottom = np.zeros(len(cross_table))
    for segment in RISK_ORDER:
        values = cross_table[segment].to_numpy()
        axis.bar(
            cross_table.index,
            values,
            bottom=bottom,
            label=segment,
            color=RISK_COLORS[segment],
        )
        bottom += values
    axis.set(
        xlabel="Contrato",
        ylabel="Participação dentro do contrato",
        title="Composição de risco dos clientes ativos por contrato",
        ylim=(0, 1),
    )
    axis.yaxis.set_major_formatter(
        plt.FuncFormatter(lambda value, _: f"{value:.0%}")
    )
    axis.legend(title="Segmento", bbox_to_anchor=(1.02, 1), loc="upper left")
    axis.grid(axis="y", alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def plot_probability_distribution(
    segmented: pd.DataFrame,
    output_path: Path,
) -> None:
    figure, axis = plt.subplots(figsize=(8.2, 5.5))
    for status, color in (
        ("Ativo", "#2A9D8F"),
        ("Churn observado", "#E45756"),
    ):
        values = segmented.loc[
            segmented["customer_status"].eq(status),
            "churn_probability",
        ]
        sns.histplot(
            values,
            bins=30,
            stat="density",
            element="step",
            fill=False,
            linewidth=2,
            label=status,
            color=color,
            ax=axis,
        )
    axis.set(
        xlabel="Probabilidade out-of-fold de churn",
        ylabel="Densidade",
        title="Distribuição do score por status observado",
        xlim=(0, 1),
    )
    axis.legend()
    axis.grid(alpha=0.2)
    sns.despine()
    _save_figure(figure, output_path)


def save_csv(dataframe: pd.DataFrame, output_path: Path) -> Path:
    resolved_path = _resolve_path(output_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(
        resolved_path,
        index=False,
        encoding="utf-8",
        float_format="%.6f",
    )
    return resolved_path


def save_metadata(metadata: dict[str, Any], output_path: Path) -> Path:
    resolved_path = _resolve_path(output_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    with resolved_path.open("w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, ensure_ascii=False, indent=2)
    return resolved_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Segmenta clientes e cria uma fila de retenção."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--evaluation", type=Path, default=DEFAULT_EVALUATION_PATH)
    parser.add_argument(
        "--training-metadata",
        type=Path,
        default=DEFAULT_TRAINING_METADATA_PATH,
    )
    parser.add_argument(
        "--segments-output",
        type=Path,
        default=DEFAULT_SEGMENTS_PATH,
    )
    parser.add_argument(
        "--priority-output",
        type=Path,
        default=DEFAULT_PRIORITY_PATH,
    )
    parser.add_argument(
        "--summary-output",
        type=Path,
        default=DEFAULT_SUMMARY_PATH,
    )
    parser.add_argument(
        "--metadata-output",
        type=Path,
        default=DEFAULT_METADATA_PATH,
    )
    parser.add_argument(
        "--production-model-output",
        type=Path,
        default=DEFAULT_PRODUCTION_MODEL_PATH,
    )
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument(
        "--medium-threshold",
        type=float,
        default=0.15,
    )
    parser.add_argument("--n-jobs", type=int, default=-1)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sns.set_theme(style="whitegrid", context="notebook")

    dataframe = load_feature_data(args.input)
    pipeline = load_pipeline(args.model)
    evaluation = load_json(args.evaluation, "Resumo da avaliação")
    training_metadata = load_json(
        args.training_metadata,
        "Metadados de treinamento",
    )
    if not evaluation.get("holdout_evaluated"):
        raise ValueError("A avaliação do holdout precisa estar concluída.")
    if evaluation["model"] != training_metadata["best_model"]:
        raise ValueError("Modelo da avaliação difere do treinamento.")

    high_threshold = float(
        evaluation["threshold_selection"]["selected_threshold"]
    )
    if not 0 < args.medium_threshold < high_threshold < 1:
        raise ValueError("Limiares de risco inválidos.")

    features, target = build_model_matrix(dataframe)
    cv_folds = int(training_metadata["cv_folds"])
    random_state = int(training_metadata["random_state"])

    print("Gerando scores out-of-fold para a segmentação histórica...")
    probabilities = generate_historical_oof_scores(
        pipeline,
        features,
        target,
        cv_folds=cv_folds,
        random_state=random_state,
        n_jobs=args.n_jobs,
    )
    segmented = build_segmented_table(
        dataframe,
        probabilities,
        medium_threshold=args.medium_threshold,
        high_threshold=high_threshold,
    )
    priority = build_retention_priority(segmented)
    segment_summary = build_segment_summary(segmented)

    segments_path = save_csv(segmented, args.segments_output)
    priority_path = save_csv(priority, args.priority_output)
    summary_path = save_csv(segment_summary, args.summary_output)

    figures_dir = _resolve_path(args.figures_dir)
    figure_paths = {
        "active_segment_distribution": figures_dir
        / "risk_segment_distribution.png",
        "segment_quality": figures_dir / "risk_segment_quality.png",
        "active_risk_by_contract": figures_dir
        / "active_risk_by_contract.png",
        "probability_distribution": figures_dir
        / "risk_probability_distribution.png",
    }
    plot_active_segment_distribution(
        segment_summary,
        figure_paths["active_segment_distribution"],
    )
    plot_segment_quality(
        segment_summary,
        figure_paths["segment_quality"],
    )
    plot_active_risk_by_contract(
        segmented,
        figure_paths["active_risk_by_contract"],
    )
    plot_probability_distribution(
        segmented,
        figure_paths["probability_distribution"],
    )

    print("Ajustando o pipeline final na base completa...")
    production_pipeline = clone(pipeline)
    production_pipeline.fit(features, target)
    production_model_path = _resolve_path(args.production_model_output)
    production_model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(production_pipeline, production_model_path)

    active_mask = segmented["customer_status"].eq("Ativo")
    active_high_risk = int(
        (active_mask & segmented["risk_segment"].eq("Alto risco")).sum()
    )
    active_medium_risk = int(
        (active_mask & segmented["risk_segment"].eq("Médio risco")).sum()
    )
    active_low_risk = int(
        (active_mask & segmented["risk_segment"].eq("Baixo risco")).sum()
    )
    high_risk_monthly_exposure = float(
        segmented.loc[
            active_mask & segmented["risk_segment"].eq("Alto risco"),
            "monthly_charges",
        ].sum()
    )

    metadata = {
        "project": "ChurnGuard — Customer Churn Prediction",
        "model": evaluation["model"],
        "historical_scoring_method": "out_of_fold_probabilities",
        "cv_folds": cv_folds,
        "random_state": random_state,
        "thresholds": {
            "medium_risk_minimum": args.medium_threshold,
            "high_risk_minimum": high_threshold,
        },
        "segments": {
            "low": "probability < medium_risk_minimum",
            "medium": "medium_risk_minimum <= probability < high_risk_minimum",
            "high": "probability >= high_risk_minimum",
        },
        "customers_total": int(len(segmented)),
        "active_customers": int(active_mask.sum()),
        "active_low_risk": active_low_risk,
        "active_medium_risk": active_medium_risk,
        "active_high_risk": active_high_risk,
        "retention_priority_customers": int(len(priority)),
        "active_high_risk_monthly_charges_exposure": high_risk_monthly_exposure,
        "production_model": {
            "path": _portable_path(production_model_path),
            "fitted_on": "all_labeled_rows_after_model_and_threshold_lock",
            "intended_use": "scoring_new_feature_engineered_customers",
        },
        "outputs": {
            "segments": _portable_path(segments_path),
            "retention_priority": _portable_path(priority_path),
            "segment_summary": _portable_path(summary_path),
            "figures": {
                name: _portable_path(path) for name, path in figure_paths.items()
            },
        },
        "probability_note": (
            "Probabilidades históricas são out-of-fold. A calibração foi "
            "diagnosticada no holdout em reports/model_diagnostics.json, sem "
            "ajustar um calibrador ou redefinir os limiares com o holdout."
        ),
    }
    metadata_path = save_metadata(metadata, args.metadata_output)

    print("\nResumo da segmentação histórica:")
    print(
        segment_summary[
            [
                "risk_segment",
                "active_customers",
                "average_probability",
                "observed_churn_rate",
            ]
        ].to_string(index=False)
    )
    print(f"\nClientes na fila de retenção: {len(priority):,}")
    print(
        f"Exposição mensal do alto risco ativo: "
        f"{high_risk_monthly_exposure:,.2f}"
    )
    print(f"Segmentos: {segments_path}")
    print(f"Prioridade: {priority_path}")
    print(f"Resumo: {summary_path}")
    print(f"Metadados: {metadata_path}")
    print(f"Pipeline final: {production_model_path}")


if __name__ == "__main__":
    main()
