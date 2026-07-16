"""Cria a base tratada do projeto ChurnGuard a partir do CSV bruto."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "churnguard_clean.csv"
PREFERRED_FILENAMES = (
    "WA_Fn-UseC_-Telco-Customer-Churn.csv",
    "Telco-Customer-Churn.csv",
)


def to_snake_case(column_name: str) -> str:
    """Converte um nome de coluna para snake_case."""
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", column_name.strip())
    name = re.sub(r"[^A-Za-z0-9]+", "_", name)
    return name.strip("_").lower()


def resolve_raw_csv(input_path: Path | None = None) -> Path:
    """Localiza o CSV bruto, priorizando os nomes conhecidos do dataset."""
    if input_path is not None:
        path = input_path if input_path.is_absolute() else Path.cwd() / input_path
        path = path.resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo de entrada não encontrado: {path}")
        return path

    files_by_name = {
        path.name.casefold(): path
        for path in RAW_DATA_DIR.glob("*.csv")
        if path.is_file()
    }
    for filename in PREFERRED_FILENAMES:
        if filename.casefold() in files_by_name:
            return files_by_name[filename.casefold()]

    csv_files = sorted(files_by_name.values())
    if not csv_files:
        raise FileNotFoundError(
            f"Nenhum CSV foi encontrado em {RAW_DATA_DIR}. "
            "Adicione o arquivo bruto nessa pasta ou informe --input."
        )
    if len(csv_files) > 1:
        filenames = ", ".join(path.name for path in csv_files)
        raise ValueError(
            "Mais de um CSV foi encontrado em data/raw e não foi possível "
            f"escolher automaticamente: {filenames}. Informe --input."
        )
    return csv_files[0]


def load_raw_data(csv_path: Path) -> pd.DataFrame:
    """Carrega o CSV bruto preservando o identificador do cliente."""
    return pd.read_csv(csv_path, dtype={"customerID": "string"})


def _validate_required_columns(dataframe: pd.DataFrame) -> None:
    required_columns = {
        "customer_id",
        "tenure",
        "monthly_charges",
        "total_charges",
        "churn",
    }
    missing_columns = required_columns.difference(dataframe.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Colunas obrigatórias ausentes no dataset: {missing}")


def clean_customer_data(raw_dataframe: pd.DataFrame) -> pd.DataFrame:
    """Padroniza, valida e trata os dados de clientes."""
    dataframe = raw_dataframe.copy()
    dataframe.columns = [to_snake_case(column) for column in dataframe.columns]

    if dataframe.columns.duplicated().any():
        duplicated = dataframe.columns[dataframe.columns.duplicated()].tolist()
        raise ValueError(
            "A padronização gerou nomes de colunas duplicados: "
            + ", ".join(duplicated)
        )

    _validate_required_columns(dataframe)

    text_columns = dataframe.select_dtypes(include=["object", "string"]).columns
    for column in text_columns:
        dataframe[column] = dataframe[column].apply(
            lambda value: value.strip() if isinstance(value, str) else value
        )
    dataframe[text_columns] = dataframe[text_columns].replace(
        r"^\s*$", pd.NA, regex=True
    )

    dataframe = dataframe.drop_duplicates().reset_index(drop=True)

    if dataframe["customer_id"].isna().any():
        raise ValueError("Há clientes sem customer_id; revise a base bruta.")
    if dataframe["customer_id"].duplicated().any():
        duplicate_count = int(dataframe["customer_id"].duplicated().sum())
        raise ValueError(
            f"Foram encontrados {duplicate_count} customer_id duplicados."
        )

    normalized_churn = dataframe["churn"].astype("string").str.casefold()
    if normalized_churn.isna().any():
        raise ValueError("Há valores ausentes em churn; o alvo não será imputado.")

    churn_mapping = {"yes": 1, "no": 0}
    invalid_churn = sorted(
        value
        for value in normalized_churn.dropna().unique()
        if value not in churn_mapping
    )
    if invalid_churn:
        raise ValueError(
            "Valores inesperados em churn: " + ", ".join(invalid_churn)
        )

    dataframe["churn"] = normalized_churn.map(
        {"yes": "Yes", "no": "No"}
    ).astype("string")
    dataframe["churn_binary"] = normalized_churn.map(churn_mapping).astype("int8")

    total_charges_was_missing = dataframe["total_charges"].isna()
    for column in ("tenure", "monthly_charges", "total_charges"):
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")

    invalid_required_numeric = dataframe[["tenure", "monthly_charges"]].isna()
    if invalid_required_numeric.any().any():
        columns = ", ".join(
            invalid_required_numeric.columns[invalid_required_numeric.any()].tolist()
        )
        raise ValueError(f"Valores numéricos ausentes ou inválidos em: {columns}.")

    invalid_total_charges_format = (
        dataframe["total_charges"].isna() & ~total_charges_was_missing
    )
    if invalid_total_charges_format.any():
        raise ValueError("total_charges contém valores não numéricos.")

    zero_tenure_mask = total_charges_was_missing & dataframe["tenure"].eq(0)
    dataframe.loc[zero_tenure_mask, "total_charges"] = 0.0
    invalid_total_charges = dataframe["total_charges"].isna()
    if invalid_total_charges.any():
        raise ValueError(
            "total_charges ausente ou inválido para clientes com tenure maior que zero."
        )

    invalid_nonnegative = [
        column
        for column in ("tenure", "monthly_charges", "total_charges")
        if dataframe[column].lt(0).any()
    ]
    if invalid_nonnegative:
        raise ValueError(
            "Valores negativos em colunas que devem ser não negativas: "
            + ", ".join(invalid_nonnegative)
        )

    missing_by_column = dataframe.isna().sum()
    missing_by_column = missing_by_column[missing_by_column.gt(0)]
    if not missing_by_column.empty:
        details = ", ".join(
            f"{column} ({int(count)})"
            for column, count in missing_by_column.items()
        )
        raise ValueError(
            "Valores ausentes inesperados após o tratamento: " + details
        )

    return dataframe


def save_processed_data(dataframe: pd.DataFrame, output_path: Path) -> None:
    """Salva a base tratada em CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    dataframe.to_csv(output_path, index=False, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepara o dataset Telco Customer Churn para análise."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Caminho opcional do CSV bruto. Por padrão, busca em data/raw.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Destino do CSV processado.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_path = resolve_raw_csv(args.input)
    output_path = (
        args.output if args.output.is_absolute() else (Path.cwd() / args.output)
    ).resolve()

    raw_dataframe = load_raw_data(input_path)
    clean_dataframe = clean_customer_data(raw_dataframe)
    save_processed_data(clean_dataframe, output_path)

    print(f"Entrada: {input_path}")
    print(f"Saída: {output_path}")
    print(f"Dimensão final: {clean_dataframe.shape[0]} linhas x "
          f"{clean_dataframe.shape[1]} colunas")
    print(f"Valores ausentes: {int(clean_dataframe.isna().sum().sum())}")


if __name__ == "__main__":
    main()
