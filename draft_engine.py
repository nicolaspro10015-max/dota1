# draft_engine.py
import math
import json
import os
from collections import defaultdict

PAIRWISE_PATH = os.path.join("analytics", "pairwise_synergy.json")
COUNTER_PATH = os.path.join("analytics", "counter_matrix.json")

# Load if exists
_pairwise_cache = {}
_counter_cache = {}

def load_pairwise():
    global _pairwise_cache
    if _pairwise_cache:
        return _pairwise_cache
    if os.path.exists(PAIRWISE_PATH):
        try:
            _pairwise_cache = json.load(open(PAIRWISE_PATH, "r", encoding="utf-8"))
            return _pairwise_cache
        except:
            return {}
    return {}

def load_counter():
    global _counter_cache
    if _counter_cache:
        return _counter_cache
    if os.path.exists(COUNTER_PATH):
        try:
            _counter_cache = json.load(open(COUNTER_PATH, "r", encoding="utf-8"))
            return _counter_cache
        except:
            return {}
    return {}

def pair_key(a, b):
    a = int(a); b = int(b)
    if a <= b:
        return f"{a}_{b}"
    else:
        return f"{b}_{a}"

class DraftEngine:
    def __init__(self, radiant, dire, players_factor_r=0.5, players_factor_d=0.5):
        """
        radiant/dire: lists of hero ids (ints or strings)
        players_factor_*: optional multipliers (0..1) representing player->hero fit; can be refined
        """
        self.radiant = [int(x) for x in radiant]
        self.dire = [int(x) for x in dire]
        self.pairwise = load_pairwise()
        self.counter = load_counter()
        self.players_factor_r = float(players_factor_r)
        self.players_factor_d = float(players_factor_d)

    def team_synergy(self, heroes):
        # average pairwise winrate for all pairs
        if not heroes or len(heroes) < 2:
            return 0.5
        s = 0.0
        cnt = 0
        for i in range(len(heroes)):
            for j in range(i+1, len(heroes)):
                key = pair_key(heroes[i], heroes[j])
                rec = self.pairwise.get(key)
                if rec and isinstance(rec, dict):
                    wr = rec.get("winrate", 0.5)
                else:
                    wr = 0.5
                # simple adjust: if a hero has low global wr, reduce synergy influence
                s += float(wr)
                cnt += 1
        return s / cnt if cnt else 0.5

    def counter_strength(self, team, enemy):
        # for each pair team-hero vs enemy-hero, accumulate expected advantage (0..1 centered at 0.5)
        total = 0.0
        cnt = 0
        for a in team:
            for b in enemy:
                k = pair_key(a, b)
                rec = self.counter.get(k)
                if rec:
                    # rec might be {'games':n,'winrate_key0':0.6} meaning min(a,b) wins 60%
                    wr_key0 = rec.get("winrate_key0", None)
                    if wr_key0 is None:
                        # fallback to pairwise winrate
                        pr = self.pairwise.get(k)
                        if pr:
                            wr = pr.get("winrate", 0.5)
                            # assume advantage for a if a <= b
                            if int(a) <= int(b):
                                adv = wr
                            else:
                                adv = 1 - wr
                        else:
                            adv = 0.5
                    else:
                        # Need to align orientation: if min(a,b) == a then use wr_key0, else 1 - wr_key0
                        a_int = int(a); b_int = int(b)
                        if a_int <= b_int:
                            adv = wr_key0
                        else:
                            adv = 1.0 - wr_key0
                else:
                    adv = 0.5
                total += adv
                cnt += 1
        return total / cnt if cnt else 0.5

    def draft_score(self):
        syn_r = self.team_synergy(self.radiant)
        syn_d = self.team_synergy(self.dire)
        cnt_r = self.counter_strength(self.radiant, self.dire)
        cnt_d = self.counter_strength(self.dire, self.radiant)
        # meta score: average hero global winrates from pairwise (approx)
        meta_r = sum([self.pairwise.get(pair_key(h,h), {}).get("winrate", 0.5) for h in self.radiant]) / max(1, len(self.radiant))
        meta_d = sum([self.pairwise.get(pair_key(h,h), {}).get("winrate", 0.5) for h in self.dire]) / max(1, len(self.dire))
        # combine with weights to 0..1
        w_syn = 0.30; w_cnt = 0.35; w_meta = 0.20; w_players = 0.15
        raw_r = syn_r*w_syn + cnt_r*w_cnt + meta_r*w_meta + self.players_factor_r*w_players
        raw_d = syn_d*w_syn + cnt_d*w_cnt + meta_d*w_meta + self.players_factor_d*w_players
        # scale 0..1000
        score_r = int(max(0, min(1, raw_r)) * 1000)
        score_d = int(max(0, min(1, raw_d)) * 1000)
        # probability via logistic
        prob_r = 1.0 / (1.0 + math.exp(-(score_r - score_d) / 200.0))
        return {
            "radiant_score": score_r,
            "dire_score": score_d,
            "radiant_prob": prob_r,
            "components": {
                "syn_r": syn_r, "syn_d": syn_d,
                "cnt_r": cnt_r, "cnt_d": cnt_d,
                "meta_r": meta_r, "meta_d": meta_d
            }
        }