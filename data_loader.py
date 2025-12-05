# data_loader.py
import json
import os
import time
from datetime import datetime, timedelta
from api_client import APIClient
from config import DATABASE_PATH, DAYS_RANGE, RATE_LIMIT_SLEEP

client = APIClient()

def ensure_dir():
    if not os.path.exists(DATABASE_PATH):
        os.makedirs(DATABASE_PATH, exist_ok=True)

def save_json(name, data):
    ensure_dir()
    path = os.path.join(DATABASE_PATH, f"{name}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_json(name):
    path = os.path.join(DATABASE_PATH, f"{name}.json")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except:
                return None
    return None

def update_team_data(team_id, limit=200):
    """
    Fetch recent matches for team_id (summary), then fetch full match details to extract
    heroes and player info. Save two files:
      - team_{team_id}_matches.json  (list of full match objects)
      - team_{team_id}_players.json  (list of current roster players)
    """
    ensure_dir()
    cutoff = datetime.utcnow() - timedelta(days=DAYS_RANGE)

    # 1) fetch recent matches (summary)
    summaries = client.get_recent_matches(team_id, limit=limit) or []
    # filter by start_time if present
    filtered_ids = []
    for s in summaries:
        st = s.get("start_time") or s.get("startTime") or s.get("starttime")
        if st:
            try:
                st_dt = datetime.utcfromtimestamp(int(st))
                if st_dt >= cutoff:
                    mid = s.get("match_id") or s.get("id")
                    if mid:
                        filtered_ids.append(int(mid))
            except Exception:
                # if cannot parse timestamp, include it
                mid = s.get("match_id") or s.get("id")
                if mid:
                    filtered_ids.append(int(mid))
        else:
            mid = s.get("match_id") or s.get("id")
            if mid:
                filtered_ids.append(int(mid))

    full_matches = []
    # fetch detailed matches (OpenDota) sequentially with small sleep to respect rate limits
    for i, mid in enumerate(filtered_ids):
        detail = client.get_match(mid)
        if detail:
            full_matches.append(detail)
        else:
            # skip if not found
            pass
        # small sleep:
        time.sleep(RATE_LIMIT_SLEEP)

    # 2) fetch team players (current roster) if available
    players = client.get_team_players(team_id) or []

    # Save files
    save_json(f"team_{team_id}_matches", full_matches)
    save_json(f"team_{team_id}_players", players)
    return True