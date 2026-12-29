"""Refresh the isolated V8.0 Beta public game-history snapshot from BALLDONTLIE."""
import gzip
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE = "https://api.balldontlie.io/v1/games"
KEY = os.environ.get("BDL_API_KEY", "").strip()
if not KEY:
    raise SystemExit("BDL_API_KEY secret is missing; refusing to publish stale data.")

now = datetime.now(timezone.utc)
season = now.year if now.month >= 9 else now.year - 1
rows = []
cursor = None
seen = set()
next_request = 0.0
session = requests.Session()
session.headers.update({"Authorization": KEY, "Accept": "application/json"})

while True:
    wait = next_request - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    params = {"seasons[]": season, "per_page": 100}
    if cursor is not None:
        params["cursor"] = cursor

    response = None
    for attempt in range(4):
        response = session.get(BASE, params=params, timeout=35)
        next_request = time.monotonic() + 13.0
        if response.status_code != 429:
            break
        if attempt == 3:
            response.raise_for_status()
        try:
            retry_after = max(13.0, float(response.headers.get("Retry-After", "65")))
        except ValueError:
            retry_after = 65.0
        time.sleep(retry_after)
        next_request = time.monotonic()

    response.raise_for_status()
    payload = response.json()
    page = payload.get("data")
    if not isinstance(page, list):
        raise ValueError("Unexpected BALLDONTLIE games response.")
    rows.extend(page)
    cursor = payload.get("meta", {}).get("next_cursor")
    if cursor is None:
        break
    if cursor in seen:
        raise ValueError("Repeated pagination cursor; refusing incomplete snapshot.")
    seen.add(cursor)

if len(rows) < 200:
    raise ValueError(f"Only {len(rows)} games returned; refusing to replace the snapshot.")

obj = {
    "season": season,
    "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "games": rows,
}
folder = Path("data")
folder.mkdir(parents=True, exist_ok=True)
target = folder / f"history_{season}.json.gz"
temp = target.with_suffix(".tmp")
temp.write_bytes(
    gzip.compress(
        json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
        mtime=0,
    )
)
temp.replace(target)
print(f"BETA_HISTORY_REFRESH_PASS season={season} games={len(rows)} updated={obj['updated']}")
