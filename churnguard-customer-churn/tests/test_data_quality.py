"""Testes do contrato de limpeza da base Telco."""

from __future__ import annotations

import unittest

import pandas as pd

from src.make_dataset import clean_customer_data


def raw_row(**overrides: object) -> pd.DataFrame:
    row: dict[str, object] = {
        "customerID": "0001-TESTE",
        "tenure": 0,
        "MonthlyCharges": 70.0,
        "TotalCharges": " ",
        "Churn": "No",
    }
    row.update(overrides)
    return pd.DataFrame([row])


class DataCleaningTests(unittest.TestCase):
    def test_zero_tenure_customer_receives_zero_total_charges(self) -> None:
        cleaned = clean_customer_data(raw_row())
        self.assertEqual(float(cleaned.loc[0, "total_charges"]), 0.0)
        self.assertEqual(int(cleaned.loc[0, "churn_binary"]), 0)

    def test_missing_total_charges_with_positive_tenure_fails_fast(self) -> None:
        with self.assertRaisesRegex(ValueError, "total_charges"):
            clean_customer_data(raw_row(tenure=3))

    def test_invalid_monthly_charge_is_not_silently_imputed(self) -> None:
        with self.assertRaisesRegex(ValueError, "monthly_charges"):
            clean_customer_data(raw_row(MonthlyCharges="inválido"))

    def test_invalid_total_charge_is_not_treated_as_new_customer(self) -> None:
        with self.assertRaisesRegex(ValueError, "total_charges"):
            clean_customer_data(raw_row(TotalCharges="inválido"))


if __name__ == "__main__":
    unittest.main()
