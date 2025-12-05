# api_client.py
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from config import OPEN_DOTA_API, SPECTRAL_API, RATE_LIMIT_SLEEP
import time

class APIClient:
    def __init__(self, timeout=20):
        self.od = OPEN_DOTA_API.rstrip("/")
        self.sp = SPECTRAL_API.rstrip("/") if SPECTRAL_API else None
        self.timeout = timeout
        self.session = requests.Session()
        retry = Retry(total=3, backoff_factor=0.5, status_forcelist=(429,500,502,503,504), allowed_methods=frozenset(['GET','POST']))
        self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self.session.mount("http://", HTTPAdapter(max_retries=retry))

    def _get(self, url, params=None):
        try:
            r = self.session.get(url, params=params, timeout=self.timeout)
            if r.status_code == 200:
                return r.json()
            else:
                # Simple handling: return None and caller can decide fallback
                return None
        except Exception as e:
            # Respect basic rate limiting and retry later if needed
            try:
                time.sleep(RATE_LIMIT_SLEEP)
            except:
                pass
            return None

    def get_recent_matches(self, team_id, limit=100):
        # GET /teams/{team_id}/matches
        url = f"{self.od}/teams/{team_id}/matches"
        return self._get(url, params={"limit": limit}) or []

    def get_player_heroes(self, player_id):
        url = f"{self.od}/players/{player_id}/heroes"
        return self._get(url) or []

    def get_team_players(self, team_id):
        url = f"{self.od}/teams/{team_id}/players"
        return self._get(url) or []

    def get_match(self, match_id):
        url = f"{self.od}/matches/{match_id}"
        return self._get(url)

    def get_spectral_meta(self):
        if not self.sp:
            return None
        url = f"{self.sp}/meta/heroes"
        return self._get(url)