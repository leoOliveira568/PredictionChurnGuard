"""Pontua novos clientes com o pipeline de produção do ChurnGuard."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

if __package__:
    from .features import build_features
else:
    from features import build_features


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_production_model.joblib"
DEFAULT_MODEL_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"
DEFAULT_RISK_METADATA_PATH = PROJECT_ROOT / "reports" / "risk_segmentation.json"
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_new_customer_scores.csv"
)

ACTION_BY_SEGMENT = {
    "Baixo risco": "Relacionamento regular",
    "Médio risco": "Monitoramento e oferta segmentada",
    "Alto risco": "Contato de retenção prioritário",
}


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def load_json(path: Path, description: str) -> dict[str, Any]:
    resolved = _resolve_path(path)
    if not resolved.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {resolved}")
    with resolved.open("r", encoding="utf-8") as json_file:
        return json.load(json_file)


def load_production_model(path: Path) -> Pipeline:
    resolved = _resolve_path(path)
    if not resolved.is_file():
        raise FileNotFoundError(
            f"Modelo de produção não encontrado: {resolved}. "
            "Execute python src/segment_risk.py primeiro."
        )
    model = joblib.load(resolved)
    if not isinstance(model, Pipeline) or not hasattr(model, "predict_proba"):
        raise TypeError("O modelo precisa ser um Pipeline com predict_proba.")
    return model


def prepare_scoring_features(
    dataframe: pd.DataFrame,
    input_format: str,
    feature_order: list[str],
) -> pd.DataFrame:
    if "customer_id" not in dataframe.columns:
        raise ValueError("A entrada precisa conter customer_id.")
    if dataframe["customer_id"].isna().any() or dataframe["customer_id"].duplicated().any():
        raise ValueError("customer_id deve ser preenchido e único.")

    if input_format == "clean":
        model_dataframe = build_features(dataframe, require_target=False)
    elif input_format == "features":
        model_dataframe = dataframe.copy()
    else:
        raise ValueError("input_format deve ser clean ou features.")

    missing = set(feature_order).difference(model_dataframe.columns)
    if missing:
        raise ValueError(f"Features ausentes: {', '.join(sorted(missing))}")
    return model_dataframe


def build_scoring_table(
    dataframe: pd.DataFrame,
    probabilities: np.ndarray,
    medium_threshold: float,
    high_threshold: float,
) -> pd.DataFrame:
    if len(dataframe) != len(probabilities):
        raise ValueError("Entrada e probabilidades devem ter o mesmo tamanho.")
    if not 0 < medium_threshold < high_threshold < 1:
        raise ValueError("Limiares de risco inválidos.")
    if not np.isfinite(probabilities).all() or not (
        (probabilities >= 0) & (probabilities <= 1)
    ).all():
        raise ValueError("Probabilidades inválidas.")

    output = pd.DataFrame(
        {
            "customer_id": dataframe["customer_id"].astype(str),
            "churn_probability": probabilities,
        }
    )
    output["risk_segment"] = pd.cut(
        probabilities,
        bins=[float("-inf"), medium_threshold, high_threshold, float("inf")],
        labels=["Baixo risco", "Médio risco", "Alto risco"],
        right=False,
        ordered=True,
    )
    output["recommended_action"] = (
        output["risk_segment"].astype("string").map(ACTION_BY_SEGMENT)
    )
    output["risk_rank"] = (
        output["churn_probability"].rank(method="first", ascending=False).astype("int32")
    )
    optional_columns = [
        column
        for column in ("contract", "tenure", "monthly_charges", "payment_method")
        if column in dataframe.columns
    ]
    for column in optional_columns:
        output[column] = dataframe[column].to_numpy()
    return output.sort_values("risk_rank", ignore_index=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pontua novos clientes com o pipeline de produção do ChurnGuard."
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument(
        "--input-format",
        choices=["clean", "features"],
        default="clean",
        help="clean aplica feature engineering; features espera as 39 preditoras.",
    )
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--model-metadata", type=Path, default=DEFAULT_MODEL_METADATA_PATH)
    parser.add_argument("--risk-metadata", type=Path, default=DEFAULT_RISK_METADATA_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = _resolve_path(args.input)
    if not input_path.is_file():
        raise FileNotFoundError(f"Base de scoring não encontrada: {input_path}")
    dataframe = pd.read_csv(input_path)
    if dataframe.empty:
        raise ValueError("A base de scoring está vazia.")

    model_metadata = load_json(args.model_metadata, "Metadados do modelo")
    risk_metadata = load_json(args.risk_metadata, "Metadados de risco")
    feature_order = (
        model_metadata["numeric_features"] + model_metadata["categorical_features"]
    )
    model_dataframe = prepare_scoring_features(
        dataframe,
        input_format=args.input_format,
        feature_order=feature_order,
    )
    model = load_production_model(args.model)
    probabilities = model.predict_proba(model_dataframe[feature_order])[:, 1]
    thresholds = risk_metadata["thresholds"]
    output = build_scoring_table(
        model_dataframe,
        probabilities,
        medium_threshold=float(thresholds["medium_risk_minimum"]),
        high_threshold=float(thresholds["high_risk_minimum"]),
    )

    output_path = _resolve_path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(output_path, index=False, encoding="utf-8", float_format="%.6f")
    print(f"Clientes pontuados: {len(output):,}")
    print(output["risk_segment"].value_counts().to_string())
    print(f"Saída: {output_path}")


if __name__ == "__main__":
    main()
