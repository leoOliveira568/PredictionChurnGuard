"""Prioriza a fila de retenção por risco e valor em um cenário configurável."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_retention_priority.csv"
)
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_retention_value_priority.csv"
)
DEFAULT_SUMMARY_PATH = PROJECT_ROOT / "reports" / "retention_business_case.json"
DEFAULT_FIGURE_PATH = PROJECT_ROOT / "reports" / "figures" / "retention_value_map.png"

REQUIRED_COLUMNS = {
    "customer_id",
    "risk_segment",
    "churn_probability",
    "monthly_charges",
    "campaign_tier",
}


@dataclass(frozen=True)
class ScenarioAssumptions:
    """Premissas explícitas do cenário, sem pretensão de previsão causal."""

    retention_success_rate: float = 0.20
    gross_margin_rate: float = 0.60
    value_horizon_months: int = 12
    contact_cost: float = 15.0
    pilot_capacity: int = 500

    def validate(self) -> None:
        numeric_values = (
            self.retention_success_rate,
            self.gross_margin_rate,
            self.contact_cost,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("As premissas numéricas devem ser finitas.")
        if not 0 < self.retention_success_rate <= 1:
            raise ValueError("retention_success_rate deve estar entre 0 e 1.")
        if not 0 < self.gross_margin_rate <= 1:
            raise ValueError("gross_margin_rate deve estar entre 0 e 1.")
        if not isinstance(self.value_horizon_months, int) or self.value_horizon_months < 1:
            raise ValueError("value_horizon_months deve ser um inteiro positivo.")
        if self.contact_cost < 0:
            raise ValueError("contact_cost não pode ser negativo.")
        if not isinstance(self.pilot_capacity, int) or self.pilot_capacity < 1:
            raise ValueError("pilot_capacity deve ser um inteiro positivo.")


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _portable_path(path: Path) -> str:
    resolved = _resolve_path(path)
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved)


def load_priority_queue(input_path: Path) -> pd.DataFrame:
    resolved = _resolve_path(input_path)
    if not resolved.is_file():
        raise FileNotFoundError(
            f"Fila de retenção não encontrada: {resolved}. "
            "Execute python src/segment_risk.py primeiro."
        )
    dataframe = pd.read_csv(resolved)
    missing = REQUIRED_COLUMNS.difference(dataframe.columns)
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes: {', '.join(sorted(missing))}")
    if dataframe.empty:
        raise ValueError("A fila de retenção está vazia.")
    empty_customer_id = (
        dataframe["customer_id"].astype("string").str.strip().eq("").any()
    )
    if dataframe["customer_id"].isna().any() or empty_customer_id:
        raise ValueError("customer_id não pode ser vazio na fila de retenção.")
    if dataframe["customer_id"].duplicated().any():
        raise ValueError("customer_id deve ser único na fila de retenção.")
    if not dataframe["churn_probability"].between(0, 1).all():
        raise ValueError("churn_probability deve estar entre 0 e 1.")
    if not dataframe["monthly_charges"].ge(0).all():
        raise ValueError("monthly_charges não pode ser negativo.")
    return dataframe


def build_value_priority(
    queue: pd.DataFrame,
    assumptions: ScenarioAssumptions,
) -> pd.DataFrame:
    """Calcula um proxy econômico e seleciona a capacidade do piloto."""
    assumptions.validate()
    result = queue.copy()
    result["risk_value_score"] = (
        result["churn_probability"] * result["monthly_charges"]
    )
    result["scenario_margin_at_risk"] = (
        result["monthly_charges"]
        * assumptions.value_horizon_months
        * assumptions.gross_margin_rate
    )
    result["scenario_preserved_margin"] = (
        result["churn_probability"]
        * result["scenario_margin_at_risk"]
        * assumptions.retention_success_rate
    )
    result["scenario_contact_cost"] = assumptions.contact_cost
    result["scenario_net_value"] = (
        result["scenario_preserved_margin"] - result["scenario_contact_cost"]
    )
    if assumptions.contact_cost > 0:
        result["scenario_roi"] = (
            result["scenario_net_value"] / assumptions.contact_cost
        )
    else:
        result["scenario_roi"] = float("nan")

    result = result.sort_values(
        ["scenario_net_value", "churn_probability", "monthly_charges"],
        ascending=False,
        ignore_index=True,
    )
    result.insert(0, "value_priority_rank", range(1, len(result) + 1))
    capacity = min(assumptions.pilot_capacity, len(result))
    result["selected_for_pilot"] = (
        result["value_priority_rank"].le(capacity)
        & result["scenario_net_value"].gt(0)
    )
    result["value_action"] = "Fila de espera"
    result.loc[
        result["scenario_net_value"].le(0), "value_action"
    ] = "Não incluir: valor não positivo"
    result.loc[
        result["selected_for_pilot"], "value_action"
    ] = "Incluir no piloto"
    return result


def build_business_summary(
    priority: pd.DataFrame,
    assumptions: ScenarioAssumptions,
    output_path: Path,
    figure_path: Path,
) -> dict[str, object]:
    selected = priority.loc[priority["selected_for_pilot"]]
    total_cost = float(selected["scenario_contact_cost"].sum())
    total_preserved = float(selected["scenario_preserved_margin"].sum())
    total_net = float(selected["scenario_net_value"].sum())
    return {
        "project": "ChurnGuard — Customer Churn Prediction",
        "scenario_type": "decision_support_not_causal_forecast",
        "assumptions": asdict(assumptions),
        "queue_customers": int(len(priority)),
        "pilot_customers": int(len(selected)),
        "pilot_high_risk_customers": int(selected["risk_segment"].eq("Alto risco").sum()),
        "pilot_medium_risk_customers": int(selected["risk_segment"].eq("Médio risco").sum()),
        "scenario_contact_cost_total": total_cost,
        "scenario_preserved_margin_total": total_preserved,
        "scenario_net_value_total": total_net,
        "scenario_roi": (total_net / total_cost) if total_cost else None,
        "top_customer_ids": selected.head(10)["customer_id"].tolist(),
        "artifacts": {
            "value_priority": _portable_path(output_path),
            "value_map": _portable_path(figure_path),
        },
        "interpretation_note": (
            "Os valores dependem integralmente das premissas e de probabilidades não "
            "calibradas para uso financeiro. Use a saída para testar cenários e ordenar "
            "o piloto; valide uplift real com grupo de controle."
        ),
    }


def plot_value_map(priority: pd.DataFrame, output_path: Path) -> None:
    figure, axis = plt.subplots(figsize=(9.2, 6.2))
    palette = {"Alto risco": "#E45756", "Médio risco": "#F4A261"}
    sns.scatterplot(
        data=priority,
        x="churn_probability",
        y="monthly_charges",
        hue="risk_segment",
        style="selected_for_pilot",
        size="scenario_net_value",
        sizes=(25, 240),
        alpha=0.68,
        palette=palette,
        ax=axis,
    )
    axis.set(
        xlabel="Probabilidade de churn",
        ylabel="Cobrança mensal",
        title="Mapa de priorização por risco e valor",
    )
    axis.grid(alpha=0.2)
    axis.legend(title="Segmento / piloto", bbox_to_anchor=(1.02, 1), loc="upper left")
    sns.despine()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output_path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(figure)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prioriza retenção por risco e valor em um cenário configurável."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--summary-output", type=Path, default=DEFAULT_SUMMARY_PATH)
    parser.add_argument("--figure-output", type=Path, default=DEFAULT_FIGURE_PATH)
    parser.add_argument("--retention-success-rate", type=float, default=0.20)
    parser.add_argument("--gross-margin-rate", type=float, default=0.60)
    parser.add_argument("--value-horizon-months", type=int, default=12)
    parser.add_argument("--contact-cost", type=float, default=15.0)
    parser.add_argument("--pilot-capacity", type=int, default=500)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    sns.set_theme(style="whitegrid", context="notebook")
    assumptions = ScenarioAssumptions(
        retention_success_rate=args.retention_success_rate,
        gross_margin_rate=args.gross_margin_rate,
        value_horizon_months=args.value_horizon_months,
        contact_cost=args.contact_cost,
        pilot_capacity=args.pilot_capacity,
    )
    queue = load_priority_queue(args.input)
    priority = build_value_priority(queue, assumptions)

    output_path = _resolve_path(args.output)
    summary_path = _resolve_path(args.summary_output)
    figure_path = _resolve_path(args.figure_output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    priority.to_csv(output_path, index=False, encoding="utf-8", float_format="%.6f")
    plot_value_map(priority, figure_path)
    summary = build_business_summary(priority, assumptions, output_path, figure_path)
    with summary_path.open("w", encoding="utf-8") as summary_file:
        json.dump(summary, summary_file, ensure_ascii=False, indent=2)

    print("\nCenário de priorização por valor:")
    print(f"- fila total: {summary['queue_customers']:,}")
    print(f"- selecionados no piloto: {summary['pilot_customers']:,}")
    print(f"- custo do cenário: {summary['scenario_contact_cost_total']:,.2f}")
    print(f"- valor líquido do cenário: {summary['scenario_net_value_total']:,.2f}")
    print(f"- saída: {output_path}")
    print(f"- resumo: {summary_path}")


if __name__ == "__main__":
    main()
