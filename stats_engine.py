# stats_engine.py
import numpy as np
from collections import defaultdict, Counter
from data_loader import load_json

class StatsEngine:
    def __init__(self, team_id):
        self.team_id = team_id
        self.matches = load_json(f"team_{team_id}_matches") or []
        self.players = load_json(f"team_{team_id}_players") or []

    def team_wr(self):
        # compute winrate from matches list; many match objects from /matches/{id} have 'radiant_win'
        wins = 0
        total = 0
        for m in self.matches:
            if "radiant_win" in m:
                total += 1
                # Determine whether team was radiant or dire in this match
                radiant_team_id = m.get("radiant_team_id") or (m.get("radiant_team") or {}).get("team_id")
                dire_team_id = m.get("dire_team_id") or (m.get("dire_team") or {}).get("team_id")
                if radiant_team_id and radiant_team_id == self.team_id:
                    if m.get("radiant_win"):
                        wins += 1
                elif dire_team_id and dire_team_id == self.team_id:
                    if not m.get("radiant_win"):
                        wins += 1
                else:
                    # Fallback: try to infer from players list: if majority of team's known players are radiant, assume
                    # skip ambiguous
                    pass
        return wins / total if total else 0.0

    def hero_pool(self):
        """
        Build hero pool aggregated across matches:
        returns dict hero_id -> {"games":int, "wins":int, "impact":float}
        Impact = kills+assists-deaths aggregated as a simple proxy
        """
        pool = defaultdict(lambda: {"games": 0, "wins": 0, "impact": 0})
        for m in self.matches:
            # m['players'] is list of player objects with hero_id (OpenDota: 'hero_id')
            players = m.get("players") or []
            # determine which side this team is on in this match
            radiant_team_id = m.get("radiant_team_id") or (m.get("radiant_team") or {}).get("team_id")
            dire_team_id = m.get("dire_team_id") or (m.get("dire_team") or {}).get("team_id")
            team_side = None
            if radiant_team_id == self.team_id:
                team_side = "radiant"
            elif dire_team_id == self.team_id:
                team_side = "dire"
            # if unknown, try to detect by players matching team roster (best-effort)
            for p in players:
                hero = p.get("hero_id") or p.get("heroId") or p.get("hero")
                if hero is None:
                    continue
                player_slot = p.get("player_slot") or p.get("playerSlot") or p.get("player_slot")
                # decide which team this player belongs to using player_slot
                p_is_radiant = (player_slot is not None and int(player_slot) < 128)
                on_team = False
                if team_side == "radiant" and p_is_radiant:
                    on_team = True
                elif team_side == "dire" and not p_is_radiant:
                    on_team = True
                else:
                    # if team_side unknown, try to include all players that match known roster (skip for now)
                    on_team = False
                if on_team:
                    pool[int(hero)]["games"] += 1
                    died = p.get("deaths", 0) or 0
                    kills = p.get("kills", 0) or 0
                    assists = p.get("assists", 0) or 0
                    impact = kills + assists - died
                    pool[int(hero)]["impact"] += impact
                    # win check
                    if ("radiant_win" in m):
                        if team_side == "radiant" and m.get("radiant_win"):
                            pool[int(hero)]["wins"] += 1
                        if team_side == "dire" and not m.get("radiant_win"):
                            pool[int(hero)]["wins"] += 1
        # convert to normal dict
        return {k: v for k, v in pool.items()}

    def lane_winrates_first10(self):
        # Placeholder: needs per-match first-10-min gold/xp delta extraction
        # We'll return empty for now or approximate from matches if available
        return {}