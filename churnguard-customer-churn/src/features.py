"""Cria variáveis de negócio para a modelagem de churn."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "churnguard_clean.csv"
DEFAULT_OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
)

TENURE_LABELS = (
    "01_0_6_months",
    "02_7_12_months",
    "03_13_24_months",
    "04_25_48_months",
    "05_49_60_months",
    "06_61_plus_months",
)
MONTHLY_CHARGE_LABELS = (
    "01_low_up_to_35",
    "02_medium_35_70",
    "03_high_70_100",
    "04_very_high_above_100",
)

ENGINEERED_FEATURE_COLUMNS = (
    "tenure_band",
    "monthly_charge_band",
    "total_services",
    "protection_services_count",
    "streaming_services_count",
    "is_new_customer",
    "is_loyal_customer",
    "is_month_to_month",
    "has_long_term_contract",
    "uses_automatic_payment",
    "uses_electronic_check",
    "has_partner",
    "has_dependents",
    "has_internet",
    "has_fiber_optic",
    "has_online_security",
    "has_tech_support",
    "has_protection_bundle",
    "has_streaming_bundle",
    "paperless_billing_binary",
)

REQUIRED_COLUMNS = {
    "customer_id",
    "partner",
    "dependents",
    "tenure",
    "phone_service",
    "multiple_lines",
    "internet_service",
    "online_security",
    "online_backup",
    "device_protection",
    "tech_support",
    "streaming_tv",
    "streaming_movies",
    "contract",
    "paperless_billing",
    "payment_method",
    "monthly_charges",
    "total_charges",
    "churn",
    "churn_binary",
}
TARGET_COLUMNS = {"churn", "churn_binary"}
SCORING_REQUIRED_COLUMNS = REQUIRED_COLUMNS.difference(TARGET_COLUMNS)

EXPECTED_CATEGORIES = {
    "partner": {"Yes", "No"},
    "dependents": {"Yes", "No"},
    "phone_service": {"Yes", "No"},
    "multiple_lines": {"Yes", "No", "No phone service"},
    "internet_service": {"DSL", "Fiber optic", "No"},
    "online_security": {"Yes", "No", "No internet service"},
    "online_backup": {"Yes", "No", "No internet service"},
    "device_protection": {"Yes", "No", "No internet service"},
    "tech_support": {"Yes", "No", "No internet service"},
    "streaming_tv": {"Yes", "No", "No internet service"},
    "streaming_movies": {"Yes", "No", "No internet service"},
    "contract": {"Month-to-month", "One year", "Two year"},
    "paperless_billing": {"Yes", "No"},
    "payment_method": {
        "Bank transfer (automatic)",
        "Credit card (automatic)",
        "Electronic check",
        "Mailed check",
    },
    "churn": {"Yes", "No"},
}


def _resolve_path(path: Path) -> Path:
    """Resolve caminhos relativos a partir do diretório atual."""
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def load_clean_data(input_path: Path) -> pd.DataFrame:
    """Carrega a base limpa usada como entrada do feature engineering."""
    resolved_path = _resolve_path(input_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Base limpa não encontrada: {resolved_path}. "
            "Execute python src/make_dataset.py primeiro."
        )
    return pd.read_csv(resolved_path)


def validate_clean_data(
    dataframe: pd.DataFrame,
    require_target: bool = True,
) -> None:
    """Valida esquema, categorias e regras essenciais da base limpa."""
    if dataframe.empty:
        raise ValueError("A base limpa está vazia.")

    required_columns = REQUIRED_COLUMNS if require_target else SCORING_REQUIRED_COLUMNS
    missing_columns = required_columns.difference(dataframe.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Colunas obrigatórias ausentes: {missing}")

    if dataframe[list(required_columns)].isna().any().any():
        raise ValueError("A base limpa possui valores ausentes.")

    if dataframe["customer_id"].duplicated().any():
        duplicate_count = int(dataframe["customer_id"].duplicated().sum())
        raise ValueError(
            f"Foram encontrados {duplicate_count} customer_id duplicados."
        )

    expected_categories = {
        column: values
        for column, values in EXPECTED_CATEGORIES.items()
        if require_target or column not in TARGET_COLUMNS
    }
    for column, expected_values in expected_categories.items():
        observed_values = set(dataframe[column].unique())
        unexpected_values = observed_values.difference(expected_values)
        if unexpected_values:
            unexpected = ", ".join(sorted(map(str, unexpected_values)))
            raise ValueError(f"Valores inesperados em {column}: {unexpected}")

    if require_target:
        if not set(dataframe["churn_binary"].unique()).issubset({0, 1}):
            raise ValueError("churn_binary deve conter apenas 0 e 1.")

        expected_target = dataframe["churn"].map({"Yes": 1, "No": 0})
        if not expected_target.eq(dataframe["churn_binary"]).all():
            raise ValueError("churn e churn_binary estão inconsistentes.")

    numeric_rules = {
        "tenure": dataframe["tenure"].ge(0),
        "monthly_charges": dataframe["monthly_charges"].ge(0),
        "total_charges": dataframe["total_charges"].ge(0),
    }
    invalid_numeric_columns = [
        column for column, valid_mask in numeric_rules.items() if not valid_mask.all()
    ]
    if invalid_numeric_columns:
        invalid = ", ".join(invalid_numeric_columns)
        raise ValueError(f"Valores numéricos inválidos em: {invalid}")


def _yes_indicator(series: pd.Series) -> pd.Series:
    """Transforma a resposta Yes em indicador inteiro 0/1."""
    return series.eq("Yes").astype("int8")


def build_features(
    clean_dataframe: pd.DataFrame,
    require_target: bool = True,
) -> pd.DataFrame:
    """Adiciona features sem usar informações da variável alvo."""
    validate_clean_data(clean_dataframe, require_target=require_target)
    dataframe = clean_dataframe.copy()

    dataframe["tenure_band"] = pd.cut(
        dataframe["tenure"],
        bins=[-1, 6, 12, 24, 48, 60, float("inf")],
        labels=TENURE_LABELS,
        ordered=True,
    ).astype("string")
    dataframe["monthly_charge_band"] = pd.cut(
        dataframe["monthly_charges"],
        bins=[float("-inf"), 35, 70, 100, float("inf")],
        labels=MONTHLY_CHARGE_LABELS,
        ordered=True,
    ).astype("string")

    service_flags = pd.DataFrame(
        {
            "phone_service": dataframe["phone_service"].eq("Yes"),
            "multiple_lines": dataframe["multiple_lines"].eq("Yes"),
            "internet": dataframe["internet_service"].ne("No"),
            "online_security": dataframe["online_security"].eq("Yes"),
            "online_backup": dataframe["online_backup"].eq("Yes"),
            "device_protection": dataframe["device_protection"].eq("Yes"),
            "tech_support": dataframe["tech_support"].eq("Yes"),
            "streaming_tv": dataframe["streaming_tv"].eq("Yes"),
            "streaming_movies": dataframe["streaming_movies"].eq("Yes"),
        },
        index=dataframe.index,
    )
    protection_flags = service_flags[
        [
            "online_security",
            "online_backup",
            "device_protection",
            "tech_support",
        ]
    ]
    streaming_flags = service_flags[["streaming_tv", "streaming_movies"]]

    dataframe["total_services"] = service_flags.sum(axis=1).astype("int8")
    dataframe["protection_services_count"] = (
        protection_flags.sum(axis=1).astype("int8")
    )
    dataframe["streaming_services_count"] = (
        streaming_flags.sum(axis=1).astype("int8")
    )

    dataframe["is_new_customer"] = dataframe["tenure"].le(12).astype("int8")
    dataframe["is_loyal_customer"] = dataframe["tenure"].ge(49).astype("int8")
    dataframe["is_month_to_month"] = (
        dataframe["contract"].eq("Month-to-month").astype("int8")
    )
    dataframe["has_long_term_contract"] = (
        dataframe["contract"].isin(["One year", "Two year"]).astype("int8")
    )
    dataframe["uses_automatic_payment"] = (
        dataframe["payment_method"]
        .isin(["Bank transfer (automatic)", "Credit card (automatic)"])
        .astype("int8")
    )
    dataframe["uses_electronic_check"] = (
        dataframe["payment_method"].eq("Electronic check").astype("int8")
    )
    dataframe["has_partner"] = _yes_indicator(dataframe["partner"])
    dataframe["has_dependents"] = _yes_indicator(dataframe["dependents"])
    dataframe["has_internet"] = (
        dataframe["internet_service"].ne("No").astype("int8")
    )
    dataframe["has_fiber_optic"] = (
        dataframe["internet_service"].eq("Fiber optic").astype("int8")
    )
    dataframe["has_online_security"] = _yes_indicator(
        dataframe["online_security"]
    )
    dataframe["has_tech_support"] = _yes_indicator(dataframe["tech_support"])
    dataframe["has_protection_bundle"] = (
        dataframe["online_security"].eq("Yes")
        & dataframe["tech_support"].eq("Yes")
    ).astype("int8")
    dataframe["has_streaming_bundle"] = (
        dataframe["streaming_tv"].eq("Yes")
        & dataframe["streaming_movies"].eq("Yes")
    ).astype("int8")
    dataframe["paperless_billing_binary"] = _yes_indicator(
        dataframe["paperless_billing"]
    )

    if dataframe[list(ENGINEERED_FEATURE_COLUMNS)].isna().any().any():
        raise ValueError("As features criadas possuem valores ausentes.")

    binary_columns = [
        column
        for column in ENGINEERED_FEATURE_COLUMNS
        if column.startswith(("is_", "has_", "uses_"))
        or column == "paperless_billing_binary"
    ]
    invalid_binary_columns = [
        column
        for column in binary_columns
        if not set(dataframe[column].unique()).issubset({0, 1})
    ]
    if invalid_binary_columns:
        invalid = ", ".join(invalid_binary_columns)
        raise ValueError(f"Features binárias inválidas: {invalid}")

    if not dataframe["total_services"].between(0, 9).all():
        raise ValueError("total_services deve estar entre 0 e 9.")
    if not dataframe["protection_services_count"].between(0, 4).all():
        raise ValueError("protection_services_count deve estar entre 0 e 4.")
    if not dataframe["streaming_services_count"].between(0, 2).all():
        raise ValueError("streaming_services_count deve estar entre 0 e 2.")

    identifier_columns = ["customer_id"]
    target_columns = [
        column
        for column in ("churn", "churn_binary")
        if column in dataframe.columns
    ]
    excluded_columns = set(
        identifier_columns + target_columns + list(ENGINEERED_FEATURE_COLUMNS)
    )
    original_feature_columns = [
        column for column in dataframe.columns if column not in excluded_columns
    ]
    ordered_columns = (
        identifier_columns
        + original_feature_columns
        + list(ENGINEERED_FEATURE_COLUMNS)
        + target_columns
    )
    return dataframe[ordered_columns]


def save_feature_data(dataframe: pd.DataFrame, output_path: Path) -> Path:
    """Salva a tabela de features e devolve o caminho resolvido."""
    resolved_path = _resolve_path(output_path)
    resolved_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(resolved_path, index=False, encoding="utf-8")
    return resolved_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cria as features de negócio do projeto ChurnGuard."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Caminho da base limpa.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Destino da tabela de features.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    clean_dataframe = load_clean_data(args.input)
    feature_dataframe = build_features(clean_dataframe)
    output_path = save_feature_data(feature_dataframe, args.output)

    print(f"Entrada: {_resolve_path(args.input)}")
    print(f"Saída: {output_path}")
    print(
        f"Dimensão final: {feature_dataframe.shape[0]} linhas x "
        f"{feature_dataframe.shape[1]} colunas"
    )
    print(f"Features criadas: {len(ENGINEERED_FEATURE_COLUMNS)}")
    print(f"Valores ausentes: {int(feature_dataframe.isna().sum().sum())}")


if __name__ == "__main__":
    main()
