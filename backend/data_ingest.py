# backend/data_ingest.py
# Обёртки для STRATZ (GraphQL) и OpenDota, с retry, кэшом и нормализацией output
import requests, os, json, time
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from config import STRATZ_API_TOKEN, OPENDOTA_API_KEY, DATA_DIR, RATE_LIMIT_SLEEP, MAX_RETRIES, BATCH_SIZE
from backend.utils import info, error

os.makedirs(DATA_DIR, exist_ok=True)
CACHE_DIR = os.path.join(DATA_DIR, "raw")
os.makedirs(CACHE_DIR, exist_ok=True)

def create_session(retries=3, backoff=0.5):
    s = requests.Session()
    retry = Retry(total=retries, backoff_factor=backoff, status_forcelist=(429,500,502,503,504), allowed_methods=frozenset(['GET','POST']))
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    return s

SESSION = create_session(retries=MAX_RETRIES)

# STRATZ GraphQL fetch
STRATZ_GRAPHQL = "https://api.stratz.com/graphql"
def fetch_matches_stratz(limit=BATCH_SIZE, offset=0):
    """
    returns list of matches in Stratz schema (or empty list)
    """
    token = STRATZ_API_TOKEN
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    query = """
    query($take:Int,$skip:Int){
      matches(take:$take, skip:$skip) {
        id
        startTime
        radiantTeam { id name }
        direTeam { id name }
        radiantWin
        duration
        players {
          accountId
          heroId
          playerSlot
          kills
          deaths
          assists
          gpm
          xpm
          abilityUpgrades
          itemPurchases { itemId time }
        }
      }
    }
    """
    variables = {"take": limit, "skip": offset}
    try:
        r = SESSION.post(STRATZ_GRAPHQL, json={"query": query, "variables": variables}, headers=headers, timeout=30)
        if r.status_code == 200:
            data = r.json().get("data", {}).get("matches", [])
            return data
        else:
            error(f"Stratz fetch error {r.status_code}: {r.text[:200]}")
            return []
    except Exception as e:
        error(f"Stratz exception: {e}")
        return []

# OpenDota proMatches fallback (limited info; use match details for detail)
OPENDOTA_BASE = "https://api.opendota.com/api"
def fetch_pro_matches_opendota(limit=BATCH_SIZE, offset=0):
    try:
        params = {"limit": limit}
        r = SESSION.get(f"{OPENDOTA_BASE}/proMatches", params=params, timeout=20)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        error(f"OpenDota proMatches error: {e}")
    return []

def fetch_match_detail_opendota(match_id):
    try:
        r = SESSION.get(f"{OPENDOTA_BASE}/matches/{match_id}", timeout=30)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        error(f"OpenDota match detail error: {e}")
    return None

# Normalizer: converts Stratz/OpenDota raw into our normalized structure for DB
def normalize_stratz_match(m):
    try:
        nm = {
            "match_id": int(m.get("id")),
            "start_time": int(m.get("startTime") or 0),
            "radiant_team": (m.get("radiantTeam") or {}).get("id"),
            "dire_team": (m.get("direTeam") or {}).get("id"),
            "radiant_win": bool(m.get("radiantWin")),
            "duration": m.get("duration"),
            "raw": m,
            "players": []
        }
        for p in m.get("players", []):
            pm = {
                "account_id": p.get("accountId"),
                "player_slot": p.get("playerSlot"),
                "hero_id": p.get("heroId"),
                "kills": p.get("kills"),
                "deaths": p.get("deaths"),
                "assists": p.get("assists"),
                "gpm": p.get("gpm"),
                "xpm": p.get("xpm"),
                "item_purchases": p.get("itemPurchases") or [],
                "ability_upgrades": p.get("abilityUpgrades") or []
            }
            nm["players"].append(pm)
        return nm
    except Exception as e:
        error(f"normalize_stratz_match error: {e}")
        return None

def normalize_opendota_match(m):
    # expects the detailed match object from OpenDota /matches/{id}
    try:
        nm = {
            "match_id": int(m.get("match_id")),
            "start_time": int(m.get("start_time") or 0),
            "radiant_team": None,
            "dire_team": None,
            "radiant_win": bool(m.get("radiant_win")),
            "duration": int(m.get("duration") or 0),
            "raw": m,
            "players": []
        }
        nm["radiant_team"] = (m.get("radiant_team_id") or m.get("radiant_team", {}).get("team_id"))
        nm["dire_team"] = (m.get("dire_team_id") or m.get("dire_team", {}).get("team_id"))
        for p in m.get("players", []):
            pm = {
                "account_id": p.get("account_id") or p.get("accountId"),
                "player_slot": p.get("player_slot") or p.get("playerSlot"),
                "hero_id": p.get("hero_id") or p.get("heroId") or p.get("hero_id"),
                "kills": p.get("kills",0),
                "deaths": p.get("deaths",0),
                "assists": p.get("assists",0),
                "gpm": p.get("gold_per_min"),
                "xpm": p.get("xp_per_min"),
                "item_purchases": [],   # OpenDota has item_uses / purchase logs; skipping detailed parse here
                "ability_upgrades": p.get("ability_upgrades") or []
            }
            nm["players"].append(pm)
        return nm
    except Exception as e:
        error(f"normalize_opendota_match error: {e}")
        return None
