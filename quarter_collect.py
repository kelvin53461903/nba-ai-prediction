"""Read-only free Games API audit with append-only observation history."""
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from quarter_backtest import evaluate
from quarter_provenance import stamp_observed, provenance_report
from quarter_observations import load_observations, merge_observations, save_observations


def coverage_gate(report):
    """Validate feed coverage separately from causal backtest availability."""
    return (
        report.get("teams") == 30
        and report.get("fetched_records", 0) > 0
        and report.get("final_records", 0) > 0
        and report.get("rejected_records", 0) == 0
    )


def collect(season, key, fetch=None, sleep=time.sleep):
    if not key:
        raise ValueError("Missing BDL_API_KEY")

    def request(params):
        url = "https://api.balldontlie.io/v1/games?" + urlencode(params)
        try:
            with urlopen(Request(url, headers={"Authorization": key}), timeout=30) as response:
                return json.load(response)
        except HTTPError as exc:
            raise RuntimeError(f"Games API HTTP {exc.code}") from None
        except URLError:
            raise RuntimeError("Games API connection failed") from None

    fetch = fetch or request
    params = {"seasons[]": season, "per_page": 100}
    games, seen = [], set()
    for _ in range(40):
        page = fetch(dict(params))
        if not isinstance(page.get("data"), list) or not isinstance(page.get("meta"), dict):
            raise ValueError("Invalid API page")
        games.extend(stamp_observed(page["data"], datetime.now(timezone.utc)))
        cursor = page["meta"].get("next_cursor")
        if cursor is None:
            return games
        if type(cursor) is not int or cursor in seen:
            raise ValueError("Invalid or repeated cursor")
        seen.add(cursor)
        params["cursor"] = cursor
        sleep(16)
    raise RuntimeError("Pagination limit reached; incomplete season")


def main():
    now = datetime.now(timezone.utc)
    season = now.year if now.month >= 10 else now.year - 1
    games = collect(season, os.environ.get("BDL_API_KEY"))
    finals = [g for g in games if str(g.get("status", "")).lower().startswith("final")]
    store_path = os.environ.get(
        "QUARTER_OBSERVATIONS", ".quarter_observations/observations.json"
    )
    previous = load_observations(store_path)
    observations = merge_observations(previous, games)
    save_observations(store_path, observations)
    # Keep all lifecycle snapshots in the store, but only completed games are
    # eligible targets/history rows for the score-based causal backtest.
    completed_observations = [
        g for g in observations
        if str(g.get("status", "")).lower().startswith("final")
    ]
    report = evaluate(completed_observations, season)
    report.update(
        season=season,
        fetched_at=now.isoformat(),
        fetched_records=len(games),
        final_records=len(finals),
        observation_snapshots=len(observations),
        completed_observation_snapshots=len(completed_observations),
        provenance=provenance_report(observations),
        backtest_status="available" if report["evaluated_games"] else "insufficient_causal_observations",
    )
    print(json.dumps(report, sort_keys=True))
    if not coverage_gate(report):
        raise SystemExit("Coverage or data-integrity gate failed")


if __name__ == "__main__":
    main()
