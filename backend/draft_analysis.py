# Draft analysis: score 0..1000 using pairwise, counters, hero_meta, player hero pool, head2head
import os, json, math
ANALYTICS = os.path.join("data","analytics")
PAIR = os.path.join(ANALYTICS,"pairwise_synergy.json")
COUNTER = os.path.join(ANALYTICS,"counter_matrix.json")
HERO = os.path.join(ANALYTICS,"hero_meta.json")
def load(path):
    try:
        return json.load(open(path,"r",encoding="utf-8"))
    except:
        return {}
pairwise = load(PAIR)
counter = load(COUNTER)
hero_meta = load(HERO)

def team_synergy(heroes):
    n=len(heroes)
    if n<2: return 0.5
    s=0; c=0
    for i in range(n):
        for j in range(i+1,n):
            a,b = sorted([int(heroes[i]), int(heroes[j])])
            key=f"{a}_{b}"
            rec = pairwise.get(key)
            val = rec["winrate"] if rec else 0.5
            # adjust by hero meta: if one hero has very low wr, reduce synergy effect
            h1 = hero_meta.get(str(heroes[i]), {}).get("winrate",0.5)
            h2 = hero_meta.get(str(heroes[j]), {}).get("winrate",0.5)
            adjust = min(h1,h2)/0.5 if min(h1,h2)>0 else 0.5
            s += val * adjust
            c += 1
    return s/c if c else 0.5

def counter_strength(team, enemy):
    total=0; cnt=0
    for a in team:
        for b in enemy:
            key = f"{min(int(a),int(b))}_{max(int(a),int(b))}"
            rec = counter.get(key)
            if rec:
                wr_key0 = rec.get("winrate_key0",0.5)
                # orientation
                if int(a) <= int(b):
                    total += wr_key0
                else:
                    total += (1-wr_key0)
            else:
                total += 0.5
            cnt +=1
    return total/max(1,cnt)

def draft_score(radiant, dire, head2head=0.0, players_factor_r=0.5, players_factor_d=0.5):
    syn_r = team_synergy(radiant); syn_d = team_synergy(dire)
    cnt_r = counter_strength(radiant, dire); cnt_d = counter_strength(dire, radiant)
    meta_r = sum(hero_meta.get(str(h),{}).get("winrate",0.5) for h in radiant)/max(1,len(radiant))
    meta_d = sum(hero_meta.get(str(h),{}).get("winrate",0.5) for h in dire)/max(1,len(dire))
    w_syn=0.30; w_cnt=0.35; w_meta=0.20; w_players=0.15
    raw_r = syn_r*w_syn + cnt_r*w_cnt + meta_r*w_meta + players_factor_r*w_players + head2head
    raw_d = syn_d*w_syn + cnt_d*w_cnt + meta_d*w_meta + players_factor_d*w_players
    score_r = int(raw_r*1000)
    score_d = int(raw_d*1000)
    prob_r = 1/(1+math.exp(-(score_r-score_d)/200))
    return {"radiant_score":score_r,"dire_score":score_d,"radiant_prob":round(prob_r,4),
            "components":{"syn_r":syn_r,"cnt_r":cnt_r,"meta_r":meta_r,"syn_d":syn_d,"cnt_d":cnt_d,"meta_d":meta_d}}
