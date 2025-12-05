# Сгенерировать тестовую базу матчей для быстрых тестов
import random, json, os, sys, time
OUT = os.path.join("data","simulated_matches.json")
os.makedirs("data", exist_ok=True)
n = int(sys.argv[1]) if len(sys.argv)>1 else 5000
hero_pool = list(range(1,121))
matches = []
now = int(time.time())
for i in range(n):
    radiant = random.sample(hero_pool,5)
    dire = random.sample([h for h in hero_pool if h not in radiant],5)
    radiant_win = random.random() < 0.5
    players = []
    for idx,h in enumerate(radiant+dire):
        player_slot = idx if idx<5 else 128+(idx-5)
        players.append({
            "accountId": 1000000 + random.randint(1,20000),
            "playerSlot": player_slot,
            "heroId": h,
            "kills": random.randint(0,20),
            "deaths": random.randint(0,15),
            "assists": random.randint(0,30),
            "abilityUpgrades": [random.randint(1,30) for _ in range(random.randint(5,18))],
            "itemPurchases": [{"itemId": random.randint(1,1200), "time": random.randint(60,2400)} for _ in range(random.randint(3,10))]
        })
    matches.append({
        "id": 10000000 + i,
        "startTime": now - random.randint(0, 90*24*3600),
        "radiantTeam": {"id": random.randint(1,3000), "name": f"TeamR{random.randint(1,999)}"},
        "direTeam": {"id": random.randint(3001,8000), "name": f"TeamD{random.randint(1,999)}"},
        "radiantWin": radiant_win,
        "players": players
    })
json.dump(matches, open(OUT,"w",encoding="utf-8"), ensure_ascii=False, indent=2)
print("Simulated", n, "matches ->", OUT)
