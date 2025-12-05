# main.py
# -*- coding: utf-8 -*-
import argparse
import json
from data_loader import update_team_data, load_json
from stats_engine import StatsEngine
from draft_engine import DraftEngine
from live_engine import LiveEngine
from mc_simulation import monte_carlo

def parse_heroes_arg(s):
    # accept "1,2,3" or "1 2 3"
    if not s:
        return []
    s = s.replace(",", " ")
    return [int(x) for x in s.split() if x.strip().isdigit()]

def main():
    p = argparse.ArgumentParser(description="DotA Insight Pro — Local runner")
    p.add_argument("--team-r", type=int, required=True, help="Radiant team id")
    p.add_argument("--team-d", type=int, required=True, help="Dire team id")
    p.add_argument("--radiant", type=str, required=True, help="Radiant heroes list, e.g. '1,14,99,126,53'")
    p.add_argument("--dire", type=str, required=True, help="Dire heroes list")
    p.add_argument("--networth", type=int, default=0, help="Current networth diff (radiant - dire)")
    p.add_argument("--mc", type=int, default=0, help="MC iterations override (optional)")
    args = p.parse_args()

    radiant_heroes = parse_heroes_arg(args.radiant)
    dire_heroes = parse_heroes_arg(args.dire)

    print("Fetching and updating team data (this may take some seconds)...")
    update_team_data(args.team_r)
    update_team_data(args.team_d)

    stats_r = StatsEngine(args.team_r)
    stats_d = StatsEngine(args.team_d)

    print("Computing draft score...")
    draft = DraftEngine(radiant_heroes, dire_heroes).draft_score()
    print("Draft components:", json.dumps(draft, indent=2))

    # Live engine base probability
    le = LiveEngine(draft, team_wr_r=stats_r.team_wr(), team_wr_d=stats_d.team_wr())
    p_live = le.live_win_probability(networth_diff=args.networth)
    print(f"Live estimated probability (radiant): {p_live:.4f}")

    # Monte Carlo
    mc_iters = args.mc if args.mc and args.mc > 0 else None
    if mc_iters:
        print(f"Running Monte Carlo with {mc_iters} iterations (this may take time)...")
    else:
        print("Running Monte Carlo with default iterations from config (may be long)...")
    p_mc = monte_carlo(p_live, n=mc_iters)
    print(f"Monte Carlo estimated probability (radiant): {p_mc:.4f}")

    # Hero pools
    pool_r = stats_r.hero_pool()
    pool_d = stats_d.hero_pool()
    print("Top radiant hero pool (sample):", dict(list(pool_r.items())[:8]))
    print("Top dire hero pool (sample):", dict(list(pool_d.items())[:8]))

if __name__ == "__main__":
    main()