import unittest
from datetime import datetime, timedelta, timezone
from quarter_backtest import evaluate


def fixture(i, day, score=25, observed_offset=timedelta(hours=3)):
    g = dict(id=i, season=2026, status="Final", datetime=day.isoformat(),
             __observed_at=(day + observed_offset).isoformat(),
             home_team={"id":1}, visitor_team={"id":2},
             home_team_score=score*4, visitor_team_score=score*4-4)
    for q in range(1,5):
        g[f"home_q{q}"]=score
        g[f"visitor_q{q}"]=score-1
    return g


class BacktestTests(unittest.TestCase):
    def setUp(self):
        start=datetime(2026,10,20,tzinfo=timezone.utc)
        self.games=[fixture(i,start+timedelta(days=i)) for i in range(6)]

    def test_warmup_and_order(self):
        result=evaluate(list(reversed(self.games)),2026)
        self.assertEqual(result["evaluated_games"],1)
        self.assertEqual(result["skipped_games"],5)
        self.assertEqual(result["quarter_mae"],[0]*4)
        self.assertTrue(result["causal_observation_gate"])

    def test_duplicate(self):
        self.assertEqual(evaluate(self.games+[self.games[0]],2026)["valid_games"],6)
        altered=dict(self.games[0],home_q1=26,home_team_score=101)
        with self.assertRaises(ValueError):
            evaluate(self.games+[altered],2026)

    def test_repeated_daily_snapshot_uses_earliest_observation(self):
        later = dict(self.games[0], __observed_at="2026-12-28T00:00:00+00:00")
        result = evaluate(self.games + [later], 2026)
        self.assertEqual(result["valid_games"], 6)
        self.assertEqual(result["evaluated_games"], 1)

    def test_missing_and_same_day(self):
        games=[dict(g,datetime=self.games[0]["datetime"],
                    __observed_at=self.games[0]["__observed_at"]) for g in self.games]
        self.assertEqual(evaluate(games,2026)["evaluated_games"],0)
        del games[0]["home_q1"]
        result=evaluate(games,2026)
        self.assertEqual(result["rejected_records"],1)
        self.assertEqual(result["quarter_mae"],[None]*4)

    def test_batch_downloaded_history_is_not_backtest_eligible(self):
        start=datetime(2026,10,20,tzinfo=timezone.utc)
        batch_time=datetime(2026,12,24,tzinfo=timezone.utc)
        games=[fixture(i,start+timedelta(days=i),observed_offset=batch_time-(start+timedelta(days=i)))
               for i in range(8)]
        result=evaluate(games,2026)
        self.assertEqual(result["evaluated_games"],0)
        self.assertEqual(result["skipped_games"],8)
        self.assertEqual(result["quarter_mae"],[None]*4)

    def test_missing_observation_time_is_rejected(self):
        games=[dict(g) for g in self.games]
        del games[0]["__observed_at"]
        result=evaluate(games,2026)
        self.assertEqual(result["missing_provenance_records"],1)
        self.assertEqual(result["rejected_records"],1)


if __name__=="__main__":
    unittest.main()
