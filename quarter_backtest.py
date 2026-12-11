"""Offline research; no network, persistence or production imports."""
from datetime import timezone
from statistics import mean
from quarter_research import parse_game, predict

def evaluate(games, season):
    rows = {}
    rejected = 0
    for game in games:
        row = parse_game(game, season)
        if row is None:
            rejected += 1
            continue
        gid, tip, *rest = row
        row = (gid, tip.astimezone(timezone.utc), *rest)
        if gid in rows and rows[gid] != row:
            raise ValueError("Conflicting duplicate game")
        rows[gid] = row
    ordered = sorted(rows.values(), key=lambda r: (r[1], r[0]))
    history = []
    errors = [[] for _ in range(4)]
    skipped = 0
    for row in ordered:
        _, tip, home, away, hs, aws = row
        estimate = predict(history, home, away, tip)
        if estimate is None:
            skipped += 1
        else:
            for i, (h, a) in enumerate(estimate):
                errors[i].extend((abs(h-hs[i]), abs(a-aws[i])))
        history.append(row)
    return {"valid_games": len(ordered), "rejected_records": rejected,
            "teams": len({t for r in ordered for t in r[2:4]}),
            "evaluated_games": len(ordered)-skipped, "skipped_games": skipped,
            "quarter_mae": [mean(e) if e else None for e in errors]}
