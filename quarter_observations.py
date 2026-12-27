"""Append-only acquisition snapshots for causal quarter backtests."""
import json
import os
import tempfile


def merge_observations(existing, incoming):
    """Keep every distinct (game id, observed-at) snapshot; never backdate."""
    merged = {}
    for item in list(existing) + list(incoming):
        gid = item.get("id")
        observed = item.get("__observed_at")
        if gid is None or not isinstance(observed, str) or not observed:
            raise ValueError("Observation requires game id and observed_at")
        key = (str(gid), observed)
        merged[key] = dict(item)
    return sorted(merged.values(), key=lambda x: (str(x["id"]), x["__observed_at"]))


def load_observations(path):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return []
    if not isinstance(data, list):
        raise ValueError("Observation store must be a JSON list")
    return data


def save_observations(path, observations):
    folder = os.path.dirname(path) or "."
    os.makedirs(folder, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".quarter-observations-", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(observations, handle, ensure_ascii=False, separators=(",", ":"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
