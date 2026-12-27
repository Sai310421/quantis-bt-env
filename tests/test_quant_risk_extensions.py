import unittest
from quant_risk_extensions import FactorShock, LinearExposure, scenario_pnl, stress_grid


class ScenarioRiskTests(unittest.TestCase):
    def test_long_gold_shock(self):
        self.assertEqual(scenario_pnl([LinearExposure("XAUUSD", 100)],
                                      [FactorShock("XAUUSD", -10)]), -1000)

    def test_hedged_portfolio_net(self):
        self.assertEqual(scenario_pnl([LinearExposure("XAUUSD", 100),
                                       LinearExposure("XAUUSD", -90)],
                                      [FactorShock("XAUUSD", -20)]), -200)

    def test_grid(self):
        result = stress_grid([LinearExposure("XAUUSD", 10)], {
            "down": [FactorShock("XAUUSD", -5)],
            "up": [FactorShock("XAUUSD", 5)]})
        self.assertEqual(result, {"down": -50, "up": 50})

    def test_missing_factor_rejected(self):
        with self.assertRaisesRegex(ValueError, "missing shock"):
            scenario_pnl([LinearExposure("USDJPY", 1)], [FactorShock("XAUUSD", 1)])

    def test_duplicates_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            scenario_pnl([], [FactorShock("XAUUSD", 1), FactorShock("XAUUSD", 2)])

    def test_nonfinite_rejected(self):
        with self.assertRaises(ValueError):
            FactorShock("XAUUSD", float("nan"))
        with self.assertRaises(ValueError):
            LinearExposure("XAUUSD", float("inf"))

    def test_zero_exposure(self):
        self.assertEqual(scenario_pnl([], [FactorShock("XAUUSD", 10)]), 0)

    def test_empty_scenarios_rejected(self):
        with self.assertRaises(ValueError):
            stress_grid([], {})

    def test_blank_name_rejected(self):
        with self.assertRaises(ValueError):
            stress_grid([], {"": [FactorShock("XAUUSD", 1)]})


if __name__ == "__main__":
    unittest.main()
