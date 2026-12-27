"""Causal quarter backtest; only records observed before each target tip-off."""
from datetime import datetime, timezone
from statistics import mean
from quarter_research import parse_game, predict


def _observed_at(game):
    raw = game.get("__observed_at")
    if not isinstance(raw, str):
        return None
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if value.tzinfo is None:
        return None
    return value.astimezone(timezone.utc)


def evaluate(games, season):
    # Repeated daily snapshots are expected. Keep the earliest valid observation
    # of each completed game's unchanged scoreline; reject conflicting scores.
    rows = {}
    rejected = 0
    missing_provenance = 0
    for game in games:
        row = parse_game(game, season)
        observed = _observed_at(game)
        if row is None:
            rejected += 1
            continue
        if observed is None:
            rejected += 1
            missing_provenance += 1
            continue
        gid, tip, *rest = row
        row = (gid, tip.astimezone(timezone.utc), *rest)
        if gid in rows:
            previous_row, previous_observed = rows[gid]
            if previous_row != row:
                raise ValueError("Conflicting duplicate game")
            if observed < previous_observed:
                rows[gid] = (row, observed)
        else:
            rows[gid] = (row, observed)

    ordered = sorted(rows.values(), key=lambda item: (item[0][1], item[0][0]))
    errors = [[] for _ in range(4)]
    skipped = 0
    for target, _target_observed in ordered:
        _, tip, home, away, hs, aws = target
        history = [row for row, observed in ordered
                   if row[1] < tip and observed <= tip]
        estimate = predict(history, home, away, tip)
        if estimate is None:
            skipped += 1
        else:
            for i, (h, a) in enumerate(estimate):
                errors[i].extend((abs(h-hs[i]), abs(a-aws[i])))

    evaluated = len(ordered) - skipped
    return {
        "valid_games": len(ordered),
        "rejected_records": rejected,
        "missing_provenance_records": missing_provenance,
        "teams": len({t for item, _ in ordered for t in item[2:4]}),
        "evaluated_games": evaluated,
        "skipped_games": skipped,
        "quarter_mae": [mean(e) if e else None for e in errors],
        "causal_observation_gate": True,
    }
