"""Read-only free Games API audit. Never publish raw data or credentials."""
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from quarter_backtest import evaluate
from quarter_provenance import stamp_observed, provenance_report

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
    report = evaluate(finals, season)
    report.update(season=season, fetched_at=now.isoformat(), fetched_records=len(games), final_records=len(finals), provenance=provenance_report(games))
    print(json.dumps(report, sort_keys=True))
    if report["teams"] != 30 or not report["evaluated_games"] or report["rejected_records"]:
        raise SystemExit("Coverage or validation gate failed")

if __name__ == "__main__":
    main()
