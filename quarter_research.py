"""Quarter research only; no database or network writes."""
from datetime import datetime, timezone, timedelta
from statistics import mean

def parse_game(g, season):
    if g.get("season") != season or g.get("postponed") or not str(g.get("status","")).lower().startswith("final"):
        return None
    try:
        tip = datetime.fromisoformat(g["datetime"].replace("Z","+00:00"))
        if tip.tzinfo is None:
            return None
        h,a = (g[k]["id"] for k in ("home_team","visitor_team"))
        if h == a:
            return None
        scores = []
        for side in ("home","visitor"):
            q = tuple(g[f"{side}_q{i}"] for i in range(1,5))
            ot = tuple(g.get(f"{side}_ot{i}") for i in range(1,4))
            total = g[f"{side}_team_score"]
            if any(type(v) is not int or v < 0 for v in q) or any(v is not None and (type(v) is not int or v < 0) for v in ot):
                return None
            if type(total) is not int or sum(q)+sum(v or 0 for v in ot)!=total or total<=0:
                return None
            scores.append(q)
        return (g["id"],tip,h,a,*scores)
    except (KeyError,TypeError,ValueError,AttributeError):
        return None

def team_stats(rows, team, cutoff, venue=None, limit=None):
    # UTC prior-day cutoff plus 12-hour embargo reduces unfinished-game leakage.
    if cutoff.tzinfo is None:
        raise ValueError('Timezone-aware cutoff required')
    games = sorted((r for r in rows if r[1].astimezone(timezone.utc).date()<cutoff.astimezone(timezone.utc).date() and r[1]<=cutoff-timedelta(hours=12) and team in r[2:4] and (venue is None or r[2 if venue=="home" else 3]==team)),key=lambda r:r[1])
    if limit is not None:
        games=games[-limit:]
    if not games:
        return None
    pairs=[(r[4],r[5]) if r[2]==team else (r[5],r[4]) for r in games]
    def avg(side):
        q=tuple(mean(p[side][i] for p in pairs) for i in range(4))
        return q+(q[0]+q[1],q[2]+q[3])
    return {"n":len(pairs),"for":avg(0),"against":avg(1)}

def predict(rows, home, away, cutoff):
    h=team_stats(rows,home,cutoff,"home",10)
    a=team_stats(rows,away,cutoff,"away",10)
    if not h or not a or min(h["n"],a["n"])<5:
        return None
    return tuple(((h["for"][i]+a["against"][i])/2,(a["for"][i]+h["against"][i])/2) for i in range(4))
