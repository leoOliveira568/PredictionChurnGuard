"""Dimensiona um teste controlado para validar ações de retenção."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import NormalDist


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "reports" / "experiment_design.json"
DEFAULT_REPORT_PATH = PROJECT_ROOT / "reports" / "experiment_design.md"


@dataclass(frozen=True)
class ExperimentParameters:
    baseline_churn_rate: float = 0.45245191005147656
    minimum_detectable_reduction: float = 0.08
    alpha: float = 0.05
    power: float = 0.80
    expected_attrition: float = 0.10
    eligible_customers: int = 2021

    def validate(self) -> None:
        if not 0 < self.baseline_churn_rate < 1:
            raise ValueError("baseline_churn_rate deve estar entre 0 e 1.")
        if not 0 < self.minimum_detectable_reduction < self.baseline_churn_rate:
            raise ValueError(
                "minimum_detectable_reduction deve ser positiva e menor que o churn base."
            )
        if not 0 < self.alpha < 1:
            raise ValueError("alpha deve estar entre 0 e 1.")
        if not 0 < self.power < 1:
            raise ValueError("power deve estar entre 0 e 1.")
        if not 0 <= self.expected_attrition < 1:
            raise ValueError("expected_attrition deve estar entre 0 e 1.")
        if self.eligible_customers < 2:
            raise ValueError("eligible_customers deve ser maior ou igual a 2.")


def two_proportion_sample_size(parameters: ExperimentParameters) -> int:
    """Calcula tamanho por grupo pela aproximação normal bilateral."""
    parameters.validate()
    p_control = parameters.baseline_churn_rate
    p_treatment = p_control - parameters.minimum_detectable_reduction
    pooled = (p_control + p_treatment) / 2
    z_alpha = NormalDist().inv_cdf(1 - parameters.alpha / 2)
    z_power = NormalDist().inv_cdf(parameters.power)
    numerator = (
        z_alpha * math.sqrt(2 * pooled * (1 - pooled))
        + z_power
        * math.sqrt(
            p_control * (1 - p_control)
            + p_treatment * (1 - p_treatment)
        )
    ) ** 2
    raw_size = numerator / (p_control - p_treatment) ** 2
    adjusted_size = raw_size / (1 - parameters.expected_attrition)
    return math.ceil(adjusted_size)


def build_experiment_design(parameters: ExperimentParameters) -> dict[str, object]:
    group_size = two_proportion_sample_size(parameters)
    total_required = 2 * group_size
    treatment_churn = (
        parameters.baseline_churn_rate - parameters.minimum_detectable_reduction
    )
    return {
        "project": "ChurnGuard — Customer Churn Prediction",
        "experiment": "randomized_controlled_retention_pilot",
        "parameters": asdict(parameters),
        "target_treatment_churn_rate": treatment_churn,
        "sample_size_per_group": group_size,
        "total_sample_size": total_required,
        "feasible_with_current_queue": total_required <= parameters.eligible_customers,
        "remaining_customers_outside_experiment": max(
            parameters.eligible_customers - total_required,
            0,
        ),
        "primary_metric": "churn_rate_90_days",
        "secondary_metrics": [
            "contact_rate",
            "offer_acceptance_rate",
            "incremental_retention",
            "cost_per_incremental_customer_retained",
            "incremental_margin",
        ],
        "randomization_unit": "customer_id",
        "stratification": ["risk_segment", "monthly_charge_band"],
        "analysis_principle": "intention_to_treat",
        "guardrails": [
            "complaint_rate",
            "opt_out_rate",
            "discount_cost",
        ],
        "interpretation_note": (
            "O cálculo usa aproximação normal para duas proporções independentes. "
            "A redução mínima detectável é uma escolha de negócio, não uma previsão."
        ),
    }


def render_markdown(design: dict[str, object]) -> str:
    parameters = design["parameters"]
    feasibility = "Sim" if design["feasible_with_current_queue"] else "Não"
    return f"""# ChurnGuard — Desenho do Experimento de Retenção

## Objetivo

Medir se uma ação de retenção reduz churn de forma **incremental**, comparando um
grupo elegível que recebe a intervenção com um grupo de controle que mantém a
jornada atual.

## Hipótese e dimensionamento

- churn histórico do público elegível: **{parameters['baseline_churn_rate']:.2%}**;
- redução mínima detectável: **{parameters['minimum_detectable_reduction']:.2%}**;
- churn-alvo do tratamento: **{design['target_treatment_churn_rate']:.2%}**;
- significância: **{parameters['alpha']:.0%}**;
- poder estatístico: **{parameters['power']:.0%}**;
- perda esperada de acompanhamento: **{parameters['expected_attrition']:.0%}**;
- amostra necessária por grupo: **{design['sample_size_per_group']:,} clientes**;
- amostra total: **{design['total_sample_size']:,} clientes**;
- viável com a fila atual: **{feasibility}**.

## Execução recomendada

1. Congelar critérios de elegibilidade antes da randomização.
2. Estratificar por segmento de risco e faixa de cobrança mensal.
3. Randomizar por `customer_id`, mantendo grupos mutuamente exclusivos.
4. Registrar oferta, canal, tentativas de contato, aceite, custo e motivo de recusa.
5. Medir churn após 90 dias com análise por intenção de tratar.

## Métricas

**Primária:** churn em 90 dias.

**Secundárias:** contato, aceite, retenção incremental, custo por cliente retido e
margem incremental.

**Guardrails:** reclamações, opt-out e custo de desconto.

## Cuidados

- Não retirar do controle clientes após falha de contato.
- Não escolher a oferta vencedora apenas pela taxa de aceite.
- Não misturar clientes do mesmo indivíduo entre grupos.
- Recalcular a amostra se a métrica primária ou o público mudar.

O dimensionamento usa aproximação normal para duas proporções. A redução mínima
detectável é uma premissa de planejamento, não uma previsão do modelo.
"""


def _resolve_path(path: Path) -> Path:
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Dimensiona um teste controlado de retenção."
    )
    parser.add_argument(
        "--baseline-churn-rate",
        type=float,
        default=0.45245191005147656,
    )
    parser.add_argument("--minimum-detectable-reduction", type=float, default=0.08)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--power", type=float, default=0.80)
    parser.add_argument("--expected-attrition", type=float, default=0.10)
    parser.add_argument("--eligible-customers", type=int, default=2021)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--report-output", type=Path, default=DEFAULT_REPORT_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    parameters = ExperimentParameters(
        baseline_churn_rate=args.baseline_churn_rate,
        minimum_detectable_reduction=args.minimum_detectable_reduction,
        alpha=args.alpha,
        power=args.power,
        expected_attrition=args.expected_attrition,
        eligible_customers=args.eligible_customers,
    )
    design = build_experiment_design(parameters)
    output_path = _resolve_path(args.output)
    report_path = _resolve_path(args.report_output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as json_file:
        json.dump(design, json_file, ensure_ascii=False, indent=2)
    report_path.write_text(render_markdown(design), encoding="utf-8")

    print("\nDesenho do experimento:")
    print(f"- amostra por grupo: {design['sample_size_per_group']:,}")
    print(f"- amostra total: {design['total_sample_size']:,}")
    print(f"- viável com a fila atual: {design['feasible_with_current_queue']}")
    print(f"- relatório: {report_path}")


if __name__ == "__main__":
    main()
