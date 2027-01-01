import unittest
from datetime import datetime, timezone, timedelta
from quarter_research import parse_game, team_stats, predict
from quarter_provenance import stamp_observed, provenance_report

class QuarterTests(unittest.TestCase):
    def test_validation(self):
        g=dict(id=1,season=2026,status="Final",datetime="2026-11-01T00:00:00Z",home_team={"id":1},visitor_team={"id":2},home_team_score=100,visitor_team_score=96)
        for i in range(1,5):
            g[f"home_q{i}"]=25
            g[f"visitor_q{i}"]=24
        self.assertIsNotNone(parse_game(g,2026))
        g["home_q1"]=None
        self.assertIsNone(parse_game(g,2026))
        g["home_q1"]=25
        g["home_team_score"]=101
        self.assertIsNone(parse_game(g,2026))
    def test_cutoff(self):
        t=datetime(2026,12,1,tzinfo=timezone.utc)
        rows=[(i,t-timedelta(days=i+1),1,2,(25,)*4,(20,)*4) for i in range(5)]
        rows.append((99,t,1,2,(99,)*4,(99,)*4))
        self.assertEqual(team_stats(rows,1,t)["for"],(25,25,25,25,50,50))
        self.assertEqual(predict(rows,1,2,t),((25.0,20.0),)*4)
        self.assertIsNone(predict(rows[:4],1,2,t))

    def test_venue_rolling_windows_and_halves(self):
        base=datetime(2026,11,1,tzinfo=timezone.utc)
        rows=[]
        for i in range(12):
            home=1 if i%2==0 else 2
            away=2 if home==1 else 1
            hs=(10+i,20+i,30+i,40+i)
            aws=(5,6,7,8)
            rows.append((i,base+timedelta(days=i),home,away,hs,aws))
        cutoff=base+timedelta(days=20)
        home_only=team_stats(rows,1,cutoff,venue="home")
        self.assertEqual(home_only["n"],6)
        self.assertEqual(home_only["for"][:4],tuple(sum(r[4][q] for r in rows if r[2]==1)/6 for q in range(4)))
        last5=team_stats(rows,1,cutoff,limit=5)
        self.assertEqual(last5["n"],5)
        self.assertEqual(last5["for"][4],last5["for"][0]+last5["for"][1])
        self.assertEqual(last5["for"][5],last5["for"][2]+last5["for"][3])
        self.assertEqual(team_stats(rows,1,cutoff,limit=10)["n"],10)


    def test_prediction_suppressed_for_missing_team_history(self):
        t=datetime(2026,12,10,tzinfo=timezone.utc)
        rows=[(i,t-timedelta(days=i+1),1,2,(25,)*4,(20,)*4) for i in range(4)]
        self.assertIsNone(predict(rows,1,2,t))
        rows.append((5,t-timedelta(days=5),3,4,(25,)*4,(20,)*4))
        self.assertIsNone(predict(rows,1,3,t))

    def test_no_same_day_or_embargoed_game_leakage(self):
        t=datetime(2026,12,10,20,tzinfo=timezone.utc)
        rows=[
            (1,t-timedelta(hours=3),1,2,(40,)*4,(40,)*4),
            (2,t-timedelta(days=1),1,2,(22,)*4,(20,)*4),
        ]
        stats=team_stats(rows,1,t)
        self.assertEqual(stats["n"],1)
        self.assertEqual(stats["for"],(22,22,22,22,44,44))

    def test_overtime_included_in_final_score_validation(self):
        g=dict(id=7,season=2026,status="Final",datetime="2026-11-01T00:00:00Z",
               home_team={"id":1},visitor_team={"id":2},
               home_team_score=105,visitor_team_score=96,
               home_q1=25,home_q2=25,home_q3=25,home_q4=25,home_ot1=5,
               visitor_q1=24,visitor_q2=24,visitor_q3=24,visitor_q4=24)
        self.assertIsNotNone(parse_game(g,2026))
        g["home_ot1"]=None
        self.assertIsNone(parse_game(g,2026))


    def test_observation_provenance_is_not_backdated(self):
        now=datetime(2026,12,21,1,0,tzinfo=timezone.utc)
        games=stamp_observed([{"id":1},{"id":2}],now)
        report=provenance_report(games)
        self.assertEqual(report["observed_at_records"],2)
        self.assertEqual(report["missing_observed_at_records"],0)
        self.assertFalse(report["historical_first_seen_available"])
        self.assertFalse(report["retrospective_causal_backtest_supported"])

    def test_missing_and_invalid_observation_timestamps_are_reported(self):
        report=provenance_report([{"id":1},{"id":2,"__observed_at":"not-a-date"},
                                  {"id":3,"__observed_at":"2026-12-21T01:00:00"}])
        self.assertEqual(report["missing_observed_at_records"],1)
        self.assertEqual(report["invalid_observed_at_records"],2)

    def test_timezone_and_embargo(self):
        t=datetime(2026,12,1,1,tzinfo=timezone.utc)
        rows=[(1,t-timedelta(hours=2),1,2,(99,)*4,(99,)*4),
              (2,t-timedelta(days=2),1,2,(25,)*4,(20,)*4)]
        self.assertEqual(team_stats(rows,1,t)["n"],1)
        self.assertEqual(team_stats(rows,1,t.astimezone(timezone(timedelta(hours=8))))["for"],(25,25,25,25,50,50))
        with self.assertRaises(ValueError):
            team_stats(rows,1,t.replace(tzinfo=None))

if __name__=="__main__":
    unittest.main()
