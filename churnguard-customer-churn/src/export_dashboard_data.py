"""Consolida artefatos analíticos em um JSON consumido pelo Dashboard 2.0."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

if __package__:
    from .evaluate_model import validate_reproduced_split
    from .train_model import load_feature_data, split_features_target
else:
    from evaluate_model import validate_reproduced_split
    from train_model import load_feature_data, split_features_target


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT
    / "dashboard"
    / "public"
    / "data"
    / "churnguard-dashboard.json"
)


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _load_json(path: Path, description: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {path}")
    with path.open("r", encoding="utf-8") as json_file:
        return json.load(json_file)


def _load_csv(path: Path, description: str) -> pd.DataFrame:
    if not path.is_file():
        raise FileNotFoundError(f"{description} não encontrado: {path}")
    dataframe = pd.read_csv(path)
    if dataframe.empty:
        raise ValueError(f"{description} está vazio: {path}")
    return dataframe


def _records(dataframe: pd.DataFrame) -> list[dict[str, Any]]:
    clean = dataframe.astype(object).where(pd.notna(dataframe), None)
    return clean.to_dict(orient="records")


def build_dashboard_payload() -> dict[str, Any]:
    risk_metadata = _load_json(
        REPORTS_DIR / "risk_segmentation.json",
        "Metadados de segmentação",
    )
    evaluation = _load_json(
        REPORTS_DIR / "evaluation_summary.json",
        "Resumo de avaliação",
    )
    training_metadata = _load_json(
        REPORTS_DIR / "model_metadata.json",
        "Metadados de treinamento",
    )
    diagnostics = _load_json(
        REPORTS_DIR / "model_diagnostics.json",
        "Diagnósticos do modelo",
    )
    business_case = _load_json(
        REPORTS_DIR / "retention_business_case.json",
        "Cenário de retenção",
    )
    experiment = _load_json(
        REPORTS_DIR / "experiment_design.json",
        "Desenho experimental",
    )
    monitoring_baseline = _load_json(
        REPORTS_DIR / "monitoring_baseline.json",
        "Baseline de monitoramento",
    )

    priority = _load_csv(
        PROCESSED_DIR / "churnguard_retention_priority.csv",
        "Fila de retenção",
    )
    segmented = _load_csv(
        PROCESSED_DIR / "churnguard_risk_segments.csv",
        "Segmentação histórica",
    )
    feature_importance = _load_csv(
        REPORTS_DIR / "feature_importance.csv",
        "Importância das variáveis",
    )
    calibration = _load_csv(
        REPORTS_DIR / "calibration_table.csv",
        "Tabela de calibração",
    )
    model_comparison = _load_csv(
        REPORTS_DIR / "model_comparison.csv",
        "Comparação de modelos",
    )
    segment_summary = _load_csv(
        REPORTS_DIR / "risk_segment_summary.csv",
        "Resumo dos segmentos",
    )

    feature_dataframe = load_feature_data(
        PROCESSED_DIR / "churnguard_features.csv"
    )
    train_features, holdout_features, _, holdout_target = split_features_target(
        feature_dataframe,
        test_size=float(training_metadata["test_size"]),
        random_state=int(training_metadata["random_state"]),
    )
    validate_reproduced_split(
        feature_dataframe,
        train_features,
        holdout_features,
        training_metadata,
    )
    model = joblib.load(PROJECT_ROOT / "models" / "churnguard_best_model.joblib")
    holdout_probabilities = model.predict_proba(holdout_features)[:, 1]
    holdout_predictions = pd.DataFrame(
        {
            "actual": holdout_target.astype("int8").to_numpy(),
            "probability": holdout_probabilities,
        }
    )

    priority_columns = [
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
    cohort_columns = [
        "customer_id",
        "customer_status",
        "churn_probability",
        "risk_segment",
        "contract",
        "tenure",
        "tenure_band",
        "monthly_charges",
        "payment_method",
        "internet_service",
        "tech_support",
        "online_security",
        "total_services",
    ]

    return {
        "project": {
            "name": "ChurnGuard",
            "subtitle": "Customer Churn Prediction",
            "data_source": "Telco Customer Churn",
            "model": training_metadata["best_model"],
            "customers_total": int(risk_metadata["customers_total"]),
            "active_customers": int(risk_metadata["active_customers"]),
        },
        "risk": {
            "thresholds": risk_metadata["thresholds"],
            "active_low_risk": int(risk_metadata["active_low_risk"]),
            "active_medium_risk": int(risk_metadata["active_medium_risk"]),
            "active_high_risk": int(risk_metadata["active_high_risk"]),
            "retention_priority_customers": int(
                risk_metadata["retention_priority_customers"]
            ),
            "active_high_risk_monthly_charges_exposure": float(
                risk_metadata["active_high_risk_monthly_charges_exposure"]
            ),
        },
        "evaluation": evaluation,
        "diagnostics": diagnostics,
        "business_case": business_case,
        "experiment": experiment,
        "monitoring_baseline": monitoring_baseline,
        "priority_customers": _records(priority[priority_columns]),
        "cohort_customers": _records(segmented[cohort_columns]),
        "feature_importance": _records(feature_importance),
        "calibration": _records(calibration),
        "model_comparison": _records(model_comparison),
        "segment_summary": _records(segment_summary),
        "holdout_predictions": _records(holdout_predictions),
        "data_contract": {
            "priority_rows": int(len(priority)),
            "cohort_rows": int(len(segmented)),
            "holdout_rows": int(len(holdout_predictions)),
            "feature_count": int(training_metadata["feature_count"]),
            "historical_scoring": "out_of_fold",
            "financial_values": "scenario_only",
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Consolida dados do ChurnGuard para o Dashboard 2.0."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_dashboard_payload()
    output_path = _resolve_path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as output_file:
        json.dump(
            payload,
            output_file,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    print(f"Dashboard JSON: {output_path}")
    print(f"Clientes prioritários: {payload['data_contract']['priority_rows']:,}")
    print(f"Perfis históricos: {payload['data_contract']['cohort_rows']:,}")
    print(f"Tamanho: {output_path.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
