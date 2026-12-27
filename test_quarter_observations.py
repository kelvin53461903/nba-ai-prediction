import unittest
from quarter_observations import merge_observations


class ObservationStoreTests(unittest.TestCase):
    def test_append_keeps_distinct_daily_observations(self):
        first = {"id": 7, "__observed_at": "2026-12-26T01:00:00+00:00", "status": "Final"}
        second = {"id": 7, "__observed_at": "2026-12-27T01:00:00+00:00", "status": "Final"}
        rows = merge_observations([first], [second])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["__observed_at"], first["__observed_at"])

    def test_exact_retry_is_idempotent(self):
        row = {"id": 7, "__observed_at": "2026-12-26T01:00:00+00:00"}
        self.assertEqual(merge_observations([row], [row]), [row])

    def test_missing_provenance_is_rejected(self):
        with self.assertRaises(ValueError):
            merge_observations([], [{"id": 7}])

    def test_different_snapshots_do_not_overwrite_first_seen(self):
        old = {"id": 7, "__observed_at": "2026-12-26T01:00:00+00:00", "home_q1": 20}
        new = {"id": 7, "__observed_at": "2026-12-27T01:00:00+00:00", "home_q1": 22}
        rows = merge_observations([old], [new])
        self.assertEqual(rows[0]["home_q1"], 20)
        self.assertEqual(rows[1]["home_q1"], 22)


if __name__ == "__main__":
    unittest.main()
