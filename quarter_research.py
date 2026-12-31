"""Quarter research only; no database or network writes."""
from datetime import datetime, timezone, timedelta
from statistics import mean


def parse_game(g, season):
    if g.get("season") != season or g.get("postponed") or not str(g.get("status", "")).lower().startswith("final"):
        return None
    try:
        tip = datetime.fromisoformat(g["datetime"].replace("Z", "+00:00"))
        if tip.tzinfo is None:
            return None
        h, a = (g[k]["id"] for k in ("home_team", "visitor_team"))
        if h == a:
            return None
        scores = []
        for side in ("home", "visitor"):
            q = tuple(g[f"{side}_q{i}"] for i in range(1, 5))
            ot = tuple(g.get(f"{side}_ot{i}") for i in range(1, 4))
            total = g[f"{side}_team_score"]
            if any(type(v) is not int or v < 0 for v in q) or any(v is not None and (type(v) is not int or v < 0) for v in ot):
                return None
            if type(total) is not int or sum(q) + sum(v or 0 for v in ot) != total or total <= 0:
                return None
            scores.append(q)
        return (g["id"], tip, h, a, *scores)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None


def team_stats(rows, team, cutoff, venue=None, limit=None):
    # Exclude same UTC date and games inside a 12-hour embargo.
    if cutoff.tzinfo is None:
        raise ValueError("Timezone-aware cutoff required")
    games = sorted(
        (r for r in rows
         if r[1].astimezone(timezone.utc).date() < cutoff.astimezone(timezone.utc).date()
         and r[1] <= cutoff - timedelta(hours=12)
         and team in r[2:4]
         and (venue is None or r[2 if venue == "home" else 3] == team)),
        key=lambda r: r[1],
    )
    if limit is not None:
        games = games[-limit:]
    if not games:
        return None
    pairs = [(r[4], r[5]) if r[2] == team else (r[5], r[4]) for r in games]

    def avg(side):
        q = tuple(mean(p[side][i] for p in pairs) for i in range(4))
        return q + (q[0] + q[1], q[2] + q[3])

    return {"n": len(pairs), "for": avg(0), "against": avg(1)}


def _blend_team(rows, team, cutoff, venue):
    recent5 = team_stats(rows, team, cutoff, limit=5)
    recent10 = team_stats(rows, team, cutoff, limit=10)
    venue10 = team_stats(rows, team, cutoff, venue=venue, limit=10)
    # Fail closed when the recent sample or venue sample is inadequate.
    if not recent5 or not recent10 or not venue10 or recent5["n"] < 5 or recent10["n"] < 5 or venue10["n"] < 3:
        return None
    # Recent form receives the greatest weight; venue history is a smaller,
    # explicit adjustment. Q1-Q4 and both half totals are retained.
    def blend(key, i):
        return (0.50 * recent5[key][i] +
                0.30 * recent10[key][i] +
                0.20 * venue10[key][i])
    return {
        "for": tuple(blend("for", i) for i in range(6)),
        "against": tuple(blend("against", i) for i in range(6)),
        "n5": recent5["n"], "n10": recent10["n"], "venue_n": venue10["n"],
    }


def predict(rows, home, away, cutoff):
    h = _blend_team(rows, home, cutoff, "home")
    a = _blend_team(rows, away, cutoff, "away")
    if h is None or a is None:
        return None
    # Quarter estimates are adjusted within each half so their combined
    # projection agrees with the blended H1/H2 team totals.
    result = []
    for start in (0, 2):
        h_raw = [((h["for"][i] + a["against"][i]) / 2) for i in range(start, start + 2)]
        a_raw = [((a["for"][i] + h["against"][i]) / 2) for i in range(start, start + 2)]
        half_index = 4 if start == 0 else 5
        h_target = (h["for"][half_index] + a["against"][half_index]) / 2
        a_target = (a["for"][half_index] + h["against"][half_index]) / 2
        h_scale = h_target / sum(h_raw) if sum(h_raw) > 0 else 1.0
        a_scale = a_target / sum(a_raw) if sum(a_raw) > 0 else 1.0
        result.extend((h_raw[j] * h_scale, a_raw[j] * a_scale) for j in range(2))
    return tuple(result)
