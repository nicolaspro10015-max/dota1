# backend/agg_90d.py
import os, json
from datetime import datetime, timedelta
from collections import defaultdict
from backend.db import Session, Match, Player
from config import DAYS_RANGE

OUT = os.path.join("aggregates")
os.makedirs(OUT, exist_ok=True)

def agg_team_player_90d():
    session = Session()
    cutoff = int((datetime.utcnow() - timedelta(days=DAYS_RANGE)).timestamp())
    matches = session.query(Match).filter(Match.start_time >= cutoff).all()
    # team aggregates
    team_agg = defaultdict(lambda: {"games":0,"wins":0,"kills":0,"deaths":0,"assists":0})
    player_agg = defaultdict(lambda: {"games":0,"wins":0,"kills":0,"deaths":0,"assists":0,"heroes":{}})
    for m in matches:
        session_p = Session()
        players = session_p.query(Player).filter(Player.match_id==m.match_id).all()
        session_p.close()
        radiant_id = m.radiant_team
        dire_id = m.dire_team
        radiant_win = False
        raw = m.raw or {}
        if raw.get("radiant_win") is not None:
            radiant_win = bool(raw.get("radiant_win"))
        else:
            radiant_win = bool(raw.get("radiantWin", False))
        # team-level
        if radiant_id:
            team_agg[int(radiant_id)]["games"] += 1
            if radiant_win:
                team_agg[int(radiant_id)]["wins"] += 1
        if dire_id:
            team_agg[int(dire_id)]["games"] += 1
            if not radiant_win:
                team_agg[int(dire_id)]["wins"] += 1
        # players
        for p in players:
            pid = p.account_id or 0
            player_agg[pid]["games"] += 1
            if (p.player_slot or 0) < 128:
                # radiant
                if radiant_win:
                    player_agg[pid]["wins"] += 1
            else:
                if not radiant_win:
                    player_agg[pid]["wins"] += 1
            player_agg[pid]["kills"] += (p.kills or 0)
            player_agg[pid]["deaths"] += (p.deaths or 0)
            player_agg[pid]["assists"] += (p.assists or 0)
            # hero pool
            hid = p.hero_id
            if hid:
                player_agg[pid]["heroes"].setdefault(int(hid),0)
                player_agg[pid]["heroes"][int(hid)] += 1
    session.close()
    # finalize and write
    # convert player hero maps to sorted lists
    for pid, v in player_agg.items():
        heroes = sorted(v["heroes"].items(), key=lambda x: x[1], reverse=True)
        player_agg[pid]["top_heroes"] = [{"hero_id":h,"games":g} for h,g in heroes[:10]]
        del player_agg[pid]["heroes"]

    with open(os.path.join(OUT,"team_stats_90d.json"), "w", encoding="utf-8") as f:
        json.dump(team_agg, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT,"player_stats_90d.json"), "w", encoding="utf-8") as f:
        json.dump(player_agg, f, ensure_ascii=False, indent=2)
    print("[agg_90d] wrote aggregates to", OUT)

if __name__ == "__main__":
    agg_team_player_90d()