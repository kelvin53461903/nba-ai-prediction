"""Acquisition-time provenance for quarter data.

BALLDONTLIE Games does not expose the historical first-publication timestamp.
A timestamp recorded by our collector proves only when this project observed a
record; it must not be backdated to the game tip-off time.
"""
from datetime import datetime, timezone

def stamp_observed(page, observed_at):
    if observed_at.tzinfo is None:
        raise ValueError("Timezone-aware observation timestamp required")
    value = observed_at.astimezone(timezone.utc).isoformat()
    stamped = []
    for game in page:
        item = dict(game)
        item["__observed_at"] = value
        stamped.append(item)
    return stamped

def provenance_report(games):
    total = len(games)
    observed = 0
    invalid = 0
    for game in games:
        raw = game.get("__observed_at")
        if not raw:
            continue
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                invalid += 1
            else:
                observed += 1
        except (TypeError, ValueError, AttributeError):
            invalid += 1
    return {
        "records": total,
        "observed_at_records": observed,
        "missing_observed_at_records": total - observed - invalid,
        "invalid_observed_at_records": invalid,
        "historical_first_seen_available": False,
        "retrospective_causal_backtest_supported": False,
    }
