import unittest
from quarter_collect import coverage_gate


class CoverageGateTests(unittest.TestCase):
    def base(self):
        return {
            "teams": 30,
            "fetched_records": 1231,
            "final_records": 415,
            "rejected_records": 0,
            "evaluated_games": 0,
        }

    def test_bulk_historical_download_can_pass_coverage_without_fake_mae(self):
        report = self.base()
        self.assertTrue(coverage_gate(report))

    def test_incomplete_team_coverage_fails(self):
        report = self.base()
        report["teams"] = 29
        self.assertFalse(coverage_gate(report))

    def test_rejected_data_fails(self):
        report = self.base()
        report["rejected_records"] = 1
        self.assertFalse(coverage_gate(report))

    def test_empty_feed_fails(self):
        report = self.base()
        report["fetched_records"] = 0
        self.assertFalse(coverage_gate(report))


if __name__ == "__main__":
    unittest.main()
