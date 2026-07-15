"""Compara modelos e treina o melhor pipeline do projeto ChurnGuard."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, make_scorer
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "churnguard_features.csv"
)
DEFAULT_MODEL_PATH = PROJECT_ROOT / "models" / "churnguard_best_model.joblib"
DEFAULT_COMPARISON_PATH = PROJECT_ROOT / "reports" / "model_comparison.csv"
DEFAULT_METADATA_PATH = PROJECT_ROOT / "reports" / "model_metadata.json"

IDENTIFIER_COLUMN = "customer_id"
TARGET_COLUMN = "churn_binary"
TARGET_LABEL_COLUMN = "churn"
EXCLUDED_MODEL_COLUMNS = {
    IDENTIFIER_COLUMN,
    TARGET_COLUMN,
    TARGET_LABEL_COLUMN,
}
SELECTION_METRIC = "cv_roc_auc_mean"

MODEL_DISPLAY_NAMES = (
    "Logistic Regression",
    "Random Forest",
    "Gradient Boosting",
)


def _resolve_path(path: Path) -> Path:
    """Resolve caminhos relativos a partir do diretório atual."""
    return path.resolve() if path.is_absolute() else (Path.cwd() / path).resolve()


def _portable_path(path: Path) -> str:
    """Prefere um caminho relativo ao projeto nos metadados versionáveis."""
    resolved_path = _resolve_path(path)
    try:
        return resolved_path.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved_path)


def load_feature_data(input_path: Path) -> pd.DataFrame:
    """Carrega e valida a tabela criada pelo feature engineering."""
    resolved_path = _resolve_path(input_path)
    if not resolved_path.is_file():
        raise FileNotFoundError(
            f"Tabela de features não encontrada: {resolved_path}. "
            "Execute python src/features.py primeiro."
        )

    dataframe = pd.read_csv(resolved_path)
    required_columns = EXCLUDED_MODEL_COLUMNS
    missing_columns = required_columns.difference(dataframe.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise ValueError(f"Colunas obrigatórias ausentes: {missing}")
    if dataframe.empty:
        raise ValueError("A tabela de features está vazia.")
    if dataframe[IDENTIFIER_COLUMN].isna().any():
        raise ValueError("Há clientes sem customer_id.")
    if dataframe[IDENTIFIER_COLUMN].duplicated().any():
        raise ValueError("customer_id deve ser único.")
    if dataframe[TARGET_COLUMN].isna().any():
        raise ValueError("A variável alvo possui valores ausentes.")
    if set(dataframe[TARGET_COLUMN].unique()) != {0, 1}:
        raise ValueError("churn_binary deve conter as duas classes 0 e 1.")

    return dataframe


def split_features_target(
    dataframe: pd.DataFrame,
    test_size: float = 0.20,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Cria treino e teste estratificados, removendo ID e alvos dos preditores."""
    if not 0 < test_size < 0.5:
        raise ValueError("test_size deve estar entre 0 e 0.5.")

    feature_columns = [
        column
        for column in dataframe.columns
        if column not in EXCLUDED_MODEL_COLUMNS
    ]
    if not feature_columns:
        raise ValueError("Nenhuma variável explicativa foi encontrada.")

    features = dataframe[feature_columns]
    target = dataframe[TARGET_COLUMN].astype("int8")

    return train_test_split(
        features,
        target,
        test_size=test_size,
        random_state=random_state,
        stratify=target,
    )


def infer_feature_types(
    features: pd.DataFrame,
) -> tuple[list[str], list[str]]:
    """Identifica colunas numéricas e categóricas da matriz de preditores."""
    numeric_columns = features.select_dtypes(
        include=["number", "bool"]
    ).columns.tolist()
    categorical_columns = [
        column for column in features.columns if column not in numeric_columns
    ]
    if not numeric_columns:
        raise ValueError("Nenhuma variável numérica foi encontrada.")
    if not categorical_columns:
        raise ValueError("Nenhuma variável categórica foi encontrada.")
    return numeric_columns, categorical_columns


def build_preprocessor(
    numeric_columns: list[str],
    categorical_columns: list[str],
) -> ColumnTransformer:
    """Cria o pré-processamento compartilhado pelos classificadores."""
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "one_hot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
            ),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("numeric", numeric_pipeline, numeric_columns),
            ("categorical", categorical_pipeline, categorical_columns),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def build_estimators(random_state: int = 42) -> dict[str, Any]:
    """Define modelos comparáveis com configurações reproduzíveis."""
    return {
        "Logistic Regression": LogisticRegression(
            max_iter=2_000,
            class_weight="balanced",
            solver="liblinear",
            random_state=random_state,
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=350,
            max_depth=12,
            min_samples_leaf=5,
            max_features="sqrt",
            class_weight="balanced_subsample",
            n_jobs=1,
            random_state=random_state,
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=3,
            min_samples_leaf=10,
            subsample=0.85,
            random_state=random_state,
        ),
    }


def build_model_pipelines(
    features: pd.DataFrame,
    random_state: int = 42,
) -> tuple[dict[str, Pipeline], list[str], list[str]]:
    """Monta um pipeline completo para cada classificador."""
    numeric_columns, categorical_columns = infer_feature_types(features)
    preprocessor = build_preprocessor(numeric_columns, categorical_columns)
    pipelines = {
        model_name: Pipeline(
            steps=[
                ("preprocessor", clone(preprocessor)),
                ("classifier", estimator),
            ]
        )
        for model_name, estimator in build_estimators(random_state).items()
    }
    return pipelines, numeric_columns, categorical_columns


def compare_models(
    pipelines: dict[str, Pipeline],
    train_features: pd.DataFrame,
    train_target: pd.Series,
    cv_folds: int = 5,
    random_state: int = 42,
    n_jobs: int = -1,
) -> pd.DataFrame:
    """Compara pipelines por validação cruzada estratificada no treino."""
    if cv_folds < 3:
        raise ValueError("cv_folds deve ser maior ou igual a 3.")

    cross_validator = StratifiedKFold(
        n_splits=cv_folds,
        shuffle=True,
        random_state=random_state,
    )
    scoring = {
        "accuracy": "accuracy",
        "precision": make_scorer(precision_score, zero_division=0),
        "recall": make_scorer(recall_score, zero_division=0),
        "f1": make_scorer(f1_score, zero_division=0),
        "roc_auc": "roc_auc",
        "average_precision": "average_precision",
    }

    comparison_records: list[dict[str, float | str]] = []
    for model_name, pipeline in pipelines.items():
        print(f"Validando {model_name} com {cv_folds} folds...")
        scores = cross_validate(
            pipeline,
            train_features,
            train_target,
            cv=cross_validator,
            scoring=scoring,
            n_jobs=n_jobs,
            return_train_score=False,
            error_score="raise",
        )

        record: dict[str, float | str] = {"model": model_name}
        for metric_name in scoring:
            metric_scores = scores[f"test_{metric_name}"]
            record[f"cv_{metric_name}_mean"] = float(metric_scores.mean())
            record[f"cv_{metric_name}_std"] = float(metric_scores.std(ddof=1))
        record["fit_time_mean_seconds"] = float(scores["fit_time"].mean())
        comparison_records.append(record)

    comparison = pd.DataFrame(comparison_records)
    comparison = comparison.sort_values(
        [SELECTION_METRIC, "cv_average_precision_mean"],
        ascending=False,
    ).reset_index(drop=True)
    comparison.insert(0, "rank", range(1, len(comparison) + 1))
    return comparison


def fit_best_pipeline(
    pipelines: dict[str, Pipeline],
    comparison: pd.DataFrame,
    train_features: pd.DataFrame,
    train_target: pd.Series,
) -> tuple[str, Pipeline]:
    """Ajusta no treino o pipeline vencedor da validação cruzada."""
    if comparison.empty:
        raise ValueError("A comparação de modelos está vazia.")
    best_model_name = str(comparison.iloc[0]["model"])
    best_pipeline = pipelines[best_model_name]
    best_pipeline.fit(train_features, train_target)
    return best_model_name, best_pipeline


def _holdout_customer_hash(
    dataframe: pd.DataFrame,
    holdout_indices: pd.Index,
) -> str:
    customer_ids = (
        dataframe.loc[holdout_indices, IDENTIFIER_COLUMN]
        .astype(str)
        .sort_values()
        .tolist()
    )
    payload = "\n".join(customer_ids).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def save_training_artifacts(
    best_pipeline: Pipeline,
    comparison: pd.DataFrame,
    metadata: dict[str, Any],
    model_path: Path,
    comparison_path: Path,
    metadata_path: Path,
) -> tuple[Path, Path, Path]:
    """Persiste pipeline, comparação e metadados do treinamento."""
    resolved_model_path = _resolve_path(model_path)
    resolved_comparison_path = _resolve_path(comparison_path)
    resolved_metadata_path = _resolve_path(metadata_path)

    for path in (
        resolved_model_path,
        resolved_comparison_path,
        resolved_metadata_path,
    ):
        path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(best_pipeline, resolved_model_path)
    comparison.to_csv(
        resolved_comparison_path,
        index=False,
        encoding="utf-8",
        float_format="%.6f",
    )
    with resolved_metadata_path.open("w", encoding="utf-8") as metadata_file:
        json.dump(metadata, metadata_file, ensure_ascii=False, indent=2)

    return (
        resolved_model_path,
        resolved_comparison_path,
        resolved_metadata_path,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compara modelos e treina o melhor pipeline do ChurnGuard."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT_PATH,
        help="Tabela de features usada na modelagem.",
    )
    parser.add_argument(
        "--model-output",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Destino do melhor pipeline treinado.",
    )
    parser.add_argument(
        "--comparison-output",
        type=Path,
        default=DEFAULT_COMPARISON_PATH,
        help="Destino da comparação de validação cruzada.",
    )
    parser.add_argument(
        "--metadata-output",
        type=Path,
        default=DEFAULT_METADATA_PATH,
        help="Destino dos metadados de treinamento.",
    )
    parser.add_argument("--test-size", type=float, default=0.20)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument(
        "--n-jobs",
        type=int,
        default=-1,
        help="Processos paralelos usados pela validação cruzada.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    feature_dataframe = load_feature_data(args.input)
    (
        train_features,
        test_features,
        train_target,
        test_target,
    ) = split_features_target(
        feature_dataframe,
        test_size=args.test_size,
        random_state=args.random_state,
    )
    pipelines, numeric_columns, categorical_columns = build_model_pipelines(
        train_features,
        random_state=args.random_state,
    )
    comparison = compare_models(
        pipelines,
        train_features,
        train_target,
        cv_folds=args.cv_folds,
        random_state=args.random_state,
        n_jobs=args.n_jobs,
    )
    best_model_name, best_pipeline = fit_best_pipeline(
        pipelines,
        comparison,
        train_features,
        train_target,
    )

    best_row = comparison.iloc[0]
    metadata = {
        "project": "ChurnGuard — Customer Churn Prediction",
        "scikit_learn_version": sklearn.__version__,
        "input_path": _portable_path(args.input),
        "rows_total": int(len(feature_dataframe)),
        "rows_train": int(len(train_features)),
        "rows_holdout": int(len(test_features)),
        "test_size": args.test_size,
        "random_state": args.random_state,
        "cv_folds": args.cv_folds,
        "selection_metric": SELECTION_METRIC,
        "best_model": best_model_name,
        "best_cv_roc_auc": float(best_row["cv_roc_auc_mean"]),
        "best_cv_average_precision": float(
            best_row["cv_average_precision_mean"]
        ),
        "best_cv_recall": float(best_row["cv_recall_mean"]),
        "feature_count": int(train_features.shape[1]),
        "numeric_features": numeric_columns,
        "categorical_features": categorical_columns,
        "train_churn_rate": float(train_target.mean()),
        "holdout_churn_rate": float(test_target.mean()),
        "holdout_customer_ids_sha256": _holdout_customer_hash(
            feature_dataframe,
            test_features.index,
        ),
        "model_fitted_on": "training_split_only",
        "holdout_evaluated": False,
    }
    model_path, comparison_path, metadata_path = save_training_artifacts(
        best_pipeline,
        comparison,
        metadata,
        model_path=args.model_output,
        comparison_path=args.comparison_output,
        metadata_path=args.metadata_output,
    )

    display_columns = [
        "rank",
        "model",
        "cv_roc_auc_mean",
        "cv_average_precision_mean",
        "cv_recall_mean",
        "cv_f1_mean",
    ]
    print("\nComparação por validação cruzada:")
    print(comparison[display_columns].to_string(index=False))
    print(f"\nMelhor modelo: {best_model_name}")
    print(f"Pipeline: {model_path}")
    print(f"Comparação: {comparison_path}")
    print(f"Metadados: {metadata_path}")
    print(
        f"Holdout reservado: {len(test_features)} clientes "
        "(não avaliado nesta etapa)"
    )


if __name__ == "__main__":
    main()
