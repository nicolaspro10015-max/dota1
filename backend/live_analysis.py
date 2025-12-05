# LiveAnalyzer: gets live matches, runs draft_score + MC + historical factors
import json, math
from .draft_analysis import draft_score
from .compute_analytics import build as compute_analytics_build
from .mc_simulator import simulate_series
from .utils import info
import requests

def get_live_from_opendota():
    try:
        r = requests.get("https://api.opendota.com/api/live", timeout=10)
        if r.status_code==200:
            return r.json()
    except Exception as e:
        info(f"Live fetch error: {e}")
    return []

def analyze_live_matches(limit=20):
    raw = get_live_from_opendota()[:limit]
    out = []
    for m in raw:
        # try to extract picks; many live endpoints don't expose picks, fallback to players
        radiant_picks = []
        dire_picks = []
        r = m.get("radiant") or {}
        d = m.get("dire") or {}
        picks_r = r.get("picks") or []
        for p in picks_r:
            if isinstance(p, dict): radiant_picks.append(p.get("hero_id"))
        picks_d = d.get("picks") or []
        for p in picks_d:
            if isinstance(p, dict): dire_picks.append(p.get("hero_id"))
        # fallback players list
        if not radiant_picks or not dire_picks:
            players = m.get("players") or []
            for p in players:
                slot = p.get("player_slot",0)
                if slot < 128: radiant_picks.append(p.get("hero_id"))
                else: dire_picks.append(p.get("hero_id"))
        if not radiant_picks or not dire_picks:
            continue
        draft = draft_score(radiant_picks, dire_picks)
        # MC simulate series BO3
        prob_series = simulate_series(draft["radiant_score"], draft["dire_score"], n=2000, best_of=3)
        out.append({
            "match_id": m.get("match_id"),
            "radiant_name": (r.get("team_name") or r.get("name") or "Radiant"),
            "dire_name": (d.get("team_name") or d.get("name") or "Dire"),
            "radiant_prob": round(draft["radiant_prob"],4),
            "series_prob_radiant": round(prob_series,4),
            "components": draft["components"]
        })
    return out

if __name__=="__main__":
    info("Analyzing live matches (sample)...")
    res = analyze_live_matches()
    print(json.dumps(res, indent=2, ensure_ascii=False))
