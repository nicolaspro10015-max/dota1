# backend/compute_analytics.py
import os, json, math, statistics
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from backend.db import Session, Match, Player
from config import DAYS_RANGE, DB_PATH

OUT = os.path.join("analytics")
os.makedirs(OUT, exist_ok=True)

def fetch_matches_90d():
    session = Session()
    cutoff = int((datetime.utcnow() - timedelta(days=DAYS_RANGE)).timestamp())
    q = session.query(Match).filter(Match.start_time >= cutoff).all()
    session.close()
    return q

def build_analytics():
    matches = fetch_matches_90d()
    print(f"[compute_analytics] Found {len(matches)} matches in last {DAYS_RANGE} days")

    # containers
    hero_totals = defaultdict(lambda: {"games":0,"wins":0})
    pairwise = defaultdict(lambda: {"games":0,"wins":0})
    counter = defaultdict(lambda: {"games":0,"wins_key0":0})
    talents = defaultdict(Counter)
    item_timings = defaultdict(list)
    team_stats = defaultdict(lambda: {"games":0,"wins":0,"networth_diff_total":0})
    player_hero_pool = defaultdict(lambda: defaultdict(lambda: {"games":0,"wins":0,"impact":0}))

    for m in matches:
        raw = m.raw or {}
        radiant_win = bool(raw.get("radiant_win")) if raw.get("radiant_win") is not None else bool(raw.get("radiantWin"))
        # collect heroes and players via Player table for reliability
        session = Session()
        pls = session.query(Player).filter(Player.match_id==m.match_id).all()
        session.close()
        radiant_heroes = []
        dire_heroes = []
        # map players to teams by player_slot (<128 radiant)
        for p in pls:
            hid = p.hero_id
            if hid is None:
                continue
            if p.player_slot is None:
                continue
            if int(p.player_slot) < 128:
                radiant_heroes.append((hid,p))
            else:
                dire_heroes.append((hid,p))

            # hero totals (per-player)
            hero_totals[hid]["games"] += 1
            # impact proxy: kills+assists - deaths
            impact = (p.kills or 0) + (p.assists or 0) - (p.deaths or 0)
            player_hero_pool[p.account_id][hid]["games"] += 1
            player_hero_pool[p.account_id][hid]["impact"] += impact
            if radiant_win and int(p.player_slot) < 128:
                hero_totals[hid]["wins"] += 1
                player_hero_pool[p.account_id][hid]["wins"] += 1
            if (not radiant_win) and int(p.player_slot) >= 128:
                hero_totals[hid]["wins"] += 1
                player_hero_pool[p.account_id][hid]["wins"] += 1
            # talents and item timings if present in raw player object
            rawp = p.raw or {}
            # ability_upgrades (OpenDota: ability_upgrades)
            seq = rawp.get("ability_upgrades") or rawp.get("abilityUpgrades") or rawp.get("abilityUpgradesArr")
            if seq:
                try:
                    seq_key = tuple(int(x) for x in seq[:10])
                    talents[hid][seq_key] += 1
                except:
                    pass
            # item purchases
            its = rawp.get("item_purchases") or rawp.get("itemPurchases") or []
            for it in its:
                # some formats: {"itemId": id, "time": t}
                t = None
                if isinstance(it, dict):
                    t = it.get("time") or it.get("time_seconds") or it.get("timeStamp")
                if t is not None:
                    item_timings[hid].append(int(t))

        # pairwise synergy within team
        # radiant
        rlist = [int(x[0]) for x in radiant_heroes]
        dlist = [int(x[0]) for x in dire_heroes]
        for i in range(len(rlist)):
            for j in range(i+1, len(rlist)):
                a,b = sorted([rlist[i], rlist[j]])
                key = f"{a}_{b}"
                pairwise[key]["games"] += 1
                # if radiant won -> this pair won
                if radiant_win:
                    pairwise[key]["wins"] += 1
        for i in range(len(dlist)):
            for j in range(i+1, len(dlist)):
                a,b = sorted([dlist[i], dlist[j]])
                key = f"{a}_{b}"
                pairwise[key]["games"] += 1
                if not radiant_win:
                    pairwise[key]["wins"] += 1

        # counters: cross-team pairs
        for a in rlist:
            for b in dlist:
                a0,b0 = min(a,b), max(a,b)
                key = f"{a0}_{b0}"
                counter[key]["games"] += 1
                # define wins_key0 as number of wins for hero with id == a0
                # if radiant won and a0==a then wins_key0 +=1 else if dire won and a0==b then wins_key0 +=1
                if radiant_win:
                    # radiant heroes won
                    if a0 == a:
                        counter[key]["wins_key0"] += 1
                else:
                    # dire won
                    if a0 == b:
                        counter[key]["wins_key0"] += 1

        # team stats
        # record for radiant team id
        if m.radiant_team:
            tid = int(m.radiant_team)
            team_stats[tid]["games"] += 1
            if radiant_win:
                team_stats[tid]["wins"] += 1
        if m.dire_team:
            tid2 = int(m.dire_team)
            team_stats[tid2]["games"] += 1
            if not radiant_win:
                team_stats[tid2]["wins"] += 1

    # finalize outputs
    hero_meta = {}
    for hid, v in hero_totals.items():
        games = v["games"]
        wins = v["wins"]
        hero_meta[int(hid)] = {"games": games, "winrate": round(wins/games,4) if games else 0.0}
    pairwise_out = {}
    for k, v in pairwise.items():
        g = v["games"]
        w = v["wins"]
        pairwise_out[k] = {"games": g, "winrate": round(w/g,4) if g else 0.0}
    counter_out = {}
    for k, v in counter.items():
        g = v["games"]
        wk0 = v["wins_key0"]
        counter_out[k] = {"games": g, "winrate_key0": round(wk0/g,4) if g else 0.0}

    # talents top sequences
    talent_out = {}
    for hid, ct in talents.items():
        most = ct.most_common(6)
        talent_out[int(hid)] = [{"seq": list(seq), "count": c} for seq, c in most]

    # item timings median
    item_out = {}
    for hid, times in item_timings.items():
        if times:
            item_out[int(hid)] = {"median_time": int(statistics.median(times)), "count": len(times)}
        else:
            item_out[int(hid)] = {"median_time": None, "count": 0}

    # top teams rating simple metric: winrate * log(games)
    top_teams = []
    for tid, v in team_stats.items():
        g = v["games"]
        w = v["wins"]
        wr = w/g if g else 0.0
        score = wr * math.log(1+g)
        top_teams.append((tid,{"games":g,"wins":w,"winrate":round(wr,4),"score":round(score,4)}))
    top_teams_sorted = sorted(top_teams, key=lambda x: x[1]["score"], reverse=True)
    top_teams_out = [{"team_id": int(t[0]), **t[1]} for t in top_teams_sorted[:200]]

    # player hero pool structure -> convert to simple summary (top heroes per player)
    player_pool_out = {}
    for acc, pool in player_hero_pool.items():
        items = []
        for hid, val in pool.items():
            g = val["games"]
            wins = val.get("wins",0)
            impact = val.get("impact",0)
            items.append({"hero_id":int(hid),"games":g,"wins":wins,"impact":impact,"winrate": round(wins/g,4) if g else 0.0})
        items_sorted = sorted(items, key=lambda x:(x["games"], x["impact"]), reverse=True)
        player_pool_out[int(acc)] = items_sorted[:20]

    # write files
    with open(os.path.join(OUT, "hero_meta.json"), "w", encoding="utf-8") as f:
        json.dump(hero_meta, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "pairwise_synergy.json"), "w", encoding="utf-8") as f:
        json.dump(pairwise_out, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "counter_matrix.json"), "w", encoding="utf-8") as f:
        json.dump(counter_out, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "talent_builds.json"), "w", encoding="utf-8") as f:
        json.dump(talent_out, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "item_timings.json"), "w", encoding="utf-8") as f:
        json.dump(item_out, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "top_teams.json"), "w", encoding="utf-8") as f:
        json.dump(top_teams_out, f, ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "player_hero_pool.json"), "w", encoding="utf-8") as f:
        json.dump(player_pool_out, f, ensure_ascii=False, indent=2)

    print("[compute_analytics] Wrote analytics to", OUT)

if __name__ == "__main__":
    build_analytics()