import requests, os, json
from .utils import info, error
from config import OPENDOTA_API_KEY, DATA_DIR

BASE = "https://api.opendota.com/api"
CACHE_DIR = os.path.join(DATA_DIR, "cache_opendota")
os.makedirs(CACHE_DIR, exist_ok=True)

def cache_get(name):
    path = os.path.join(CACHE_DIR, f"{name}.json")
    if os.path.exists(path):
        try: return json.load(open(path, "r", encoding="utf-8"))
        except: return None
    return None

def cache_set(name, data):
    path = os.path.join(CACHE_DIR, f"{name}.json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def get_pro_matches(limit=100):
    c = cache_get(f"pro_{limit}")
    if c: return c
    try:
        r = requests.get(f"{BASE}/proMatches", params={"limit":limit}, timeout=15)
        if r.status_code==200:
            data = r.json()
            cache_set(f"pro_{limit}", data); info(f"OpenDota: fetched pro {len(data)}")
            return data
    except Exception as e:
        error(f"OpenDota error: {e}")
    return []
def get_match_details(match_id):
    c = cache_get(f"match_{match_id}")
    if c: return c
    try:
        r = requests.get(f"{BASE}/matches/{match_id}", timeout=15)
        if r.status_code==200:
            data = r.json(); cache_set(f"match_{match_id}", data); return data
    except Exception as e:
        error(f"OpenDota match error: {e}")
    return None
