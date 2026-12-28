import subprocess
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_cost_tracker_lite


class TestLiteRepo(unittest.TestCase):
    def test_help_flag(self) -> None:
        res = subprocess.run([sys.executable, str(ROOT / "ai_cost_tracker_lite.py"), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_sample_audit(self) -> None:
        res = ai_cost_tracker_lite.audit_usage_csv(ROOT / "samples" / "sample_ai_usage.csv", budget_usd=Decimal("15.00"))
        self.assertEqual(res["total_calls"], 6)
        self.assertAlmostEqual(res["total_cost_usd"], 15.0265, places=4)


if __name__ == "__main__":
    unittest.main()
