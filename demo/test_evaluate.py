import json
import unittest
from pathlib import Path

from evaluate import evaluate


class Evaluation(unittest.TestCase):
    def setUp(self):
        self.report = json.loads(Path(__file__).with_name("decision2.json").read_text())

    def test_edges_and_cost(self):
        self.report["http_attempts_this_run"] += 1
        result = evaluate(self.report, [0, .8, 1], .1)
        low, default, high = result["metrics"]
        self.assertIsNone(low["precision"])
        self.assertEqual(low["fn"], 7)
        self.assertEqual((default["tp"], default["fp"], default["fn"]), (7, 0, 0))
        self.assertEqual(high["fp"], 26)
        self.assertAlmostEqual(result["decision_usd_with_retries_estimate"], .0015037 * 12 / 11)

    def test_duplicate(self):
        self.report["checks"].append(self.report["checks"][0])
        with self.assertRaises(ValueError):
            evaluate(self.report, [.8], None)
