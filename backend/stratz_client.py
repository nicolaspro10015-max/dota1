import requests, os, json
from .utils import info, error
from config import STRATZ_API_TOKEN, DATA_DIR

STRATZ_GRAPHQL = "https://api.stratz.com/graphql"
CACHE_DIR = os.path.join(DATA_DIR, "cache_stratz")
os.makedirs(CACHE_DIR, exist_ok=True)

class StratzClient:
    def __init__(self, token=None):
        self.token = token or STRATZ_API_TOKEN
        self.session = requests.Session()
        if self.token:
            self.session.headers.update({"Authorization": f"Bearer {self.token}"})

    def _cache_get(self, key):
        p = os.path.join(CACHE_DIR, f"{key}.json")
        if os.path.exists(p):
            try: return json.load(open(p,"r",encoding="utf-8"))
            except: return None
        return None
    def _cache_set(self, key, data):
        p = os.path.join(CACHE_DIR, f"{key}.json")
        json.dump(data, open(p,"w",encoding="utf-8"), ensure_ascii=False, indent=2)

    def fetch_matches(self, limit=100, offset=0):
        key = f"matches_{limit}_{offset}"
        c = self._cache_get(key)
        if c: return c
        query = '''
        query($take:Int,$skip:Int){
          matches(take:$take, skip:$skip) {
            id
            startTime
            radiantTeam { id name }
            direTeam { id name }
            radiantWin
            players {
              accountId
              heroId
              playerSlot
              kills
              deaths
              assists
              abilityUpgradesArr: abilityUpgrades
              itemPurchases {
                itemId
                time
              }
            }
          }
        }
        '''
        try:
            resp = self.session.post(STRATZ_GRAPHQL, json={"query":query, "variables":{"take":limit,"skip":offset}}, timeout=30)
            if resp.status_code==200:
                data = resp.json().get("data",{}).get("matches",[])
                self._cache_set(key, data); info(f"Stratz: fetched {len(data)} (offset {offset})")
                return data
            else:
                error(f"Stratz error {resp.status_code}")
        except Exception as e:
            error(f"Stratz exception: {e}")
        return []
