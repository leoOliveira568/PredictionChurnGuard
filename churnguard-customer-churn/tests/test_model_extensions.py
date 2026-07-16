"""Testes unitários das extensões analíticas do ChurnGuard."""

from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from src.design_experiment import ExperimentParameters, two_proportion_sample_size
from src.model_insights import build_calibration_table
from src.monitor_model import calculate_psi
from src.predict_churn import build_scoring_table
from src.retention_strategy import ScenarioAssumptions, build_value_priority


class CalibrationTests(unittest.TestCase):
    def test_calibration_table_preserves_all_rows(self) -> None:
        target = pd.Series([0, 0, 0, 1, 1, 1])
        probabilities = np.array([0.05, 0.10, 0.20, 0.70, 0.80, 0.95])
        table = build_calibration_table(target, probabilities, n_bins=3)
        self.assertEqual(int(table["customers"].sum()), len(target))
        self.assertAlmostEqual(float(table["sample_share"].sum()), 1.0)


class RetentionStrategyTests(unittest.TestCase):
    def test_higher_risk_value_receives_first_rank(self) -> None:
        queue = pd.DataFrame(
            {
                "customer_id": ["A", "B"],
                "risk_segment": ["Alto risco", "Alto risco"],
                "churn_probability": [0.8, 0.4],
                "monthly_charges": [100.0, 50.0],
                "campaign_tier": ["1 - Imediata", "1 - Imediata"],
            }
        )
        result = build_value_priority(
            queue,
            ScenarioAssumptions(pilot_capacity=1),
        )
        self.assertEqual(result.iloc[0]["customer_id"], "A")
        self.assertTrue(bool(result.iloc[0]["selected_for_pilot"]))
        self.assertGreater(
            float(result.iloc[0]["scenario_net_value"]),
            float(result.iloc[1]["scenario_net_value"]),
        )

    def test_negative_net_value_is_not_selected(self) -> None:
        queue = pd.DataFrame(
            {
                "customer_id": ["A", "B"],
                "risk_segment": ["Alto risco", "Médio risco"],
                "churn_probability": [0.80, 0.10],
                "monthly_charges": [100.0, 20.0],
                "campaign_tier": ["1 - Imediata", "2 - Prioritária"],
            }
        )
        result = build_value_priority(
            queue,
            ScenarioAssumptions(contact_cost=50.0, pilot_capacity=2),
        )
        self.assertTrue(bool(result.loc[result["customer_id"].eq("A"), "selected_for_pilot"].iloc[0]))
        self.assertFalse(bool(result.loc[result["customer_id"].eq("B"), "selected_for_pilot"].iloc[0]))


class ExperimentTests(unittest.TestCase):
    def test_sample_size_is_positive_and_reacts_to_mde(self) -> None:
        smaller_effect = two_proportion_sample_size(
            ExperimentParameters(minimum_detectable_reduction=0.05)
        )
        larger_effect = two_proportion_sample_size(
            ExperimentParameters(minimum_detectable_reduction=0.10)
        )
        self.assertGreater(smaller_effect, larger_effect)
        self.assertGreater(larger_effect, 0)


class MonitoringTests(unittest.TestCase):
    def test_identical_distributions_have_zero_psi(self) -> None:
        distribution = {"a": 0.4, "b": 0.6}
        self.assertAlmostEqual(calculate_psi(distribution, distribution), 0.0)


class ScoringTests(unittest.TestCase):
    def test_scoring_table_assigns_segments_and_rank(self) -> None:
        dataframe = pd.DataFrame({"customer_id": ["A", "B", "C"]})
        result = build_scoring_table(
            dataframe,
            probabilities=np.array([0.10, 0.20, 0.80]),
            medium_threshold=0.15,
            high_threshold=0.30,
        )
        self.assertEqual(result.iloc[0]["customer_id"], "C")
        self.assertEqual(str(result.iloc[0]["risk_segment"]), "Alto risco")
        self.assertEqual(str(result.iloc[-1]["risk_segment"]), "Baixo risco")


if __name__ == "__main__":
    unittest.main()
