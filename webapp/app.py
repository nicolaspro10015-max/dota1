# webapp/app.py
from flask import Flask, render_template, jsonify, request
import os, json, time
from backend.compute_analytics import build_analytics
from backend.agg_90d import agg_team_player_90d
from draft_engine import DraftEngine
from live_engine import LiveEngine
from stats_engine import StatsEngine
from mc_simulation import monte_carlo

app = Flask(__name__, template_folder="templates", static_folder="static")

ANALYTICS_DIR = "analytics"
AGG_DIR = "aggregates"

def load_json_safe(p):
    try:
        if os.path.exists(p):
            return json.load(open(p, "r", encoding="utf-8"))
    except Exception as e:
        print("load_json_safe error", e)
    return {}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/analytics")
def api_analytics():
    data = {}
    for fname in ["hero_meta.json","pairwise_synergy.json","counter_matrix.json","talent_builds.json","item_timings.json","top_teams.json","player_hero_pool.json"]:
        p = os.path.join(ANALYTICS_DIR, fname)
        data[fname.replace(".json","")] = load_json_safe(p)
    return jsonify(data)

@app.route("/api/top_teams")
def api_top_teams():
    p = os.path.join(ANALYTICS_DIR,"top_teams.json")
    return jsonify(load_json_safe(p))

@app.route("/api/recompute_analytics", methods=["POST"])
def api_recompute():
    # trigger recompute (careful: heavy)
    build_analytics()
    agg_team_player_90d()
    return jsonify({"status":"ok","message":"analytics kicked"})

@app.route("/api/search")
def api_search():
    q = request.args.get("q","").strip().lower()
    # naive search across top_teams.json and aggregates
    results = {"teams":[], "players":[]}
    top = load_json_safe(os.path.join(ANALYTICS_DIR,"top_teams.json"))
    for item in top:
        if q and (q in str(item.get("team_id")) or q in str(item.get("team_id"))):
            results["teams"].append(item)
    # player search by id
    if q.isdigit():
        pid = int(q)
        pfile = os.path.join(AGG_DIR,"player_stats_90d.json")
        players = load_json_safe(pfile)
        if players and pid in players:
            results["players"].append(players[pid])
    return jsonify(results)

@app.route("/api/draft", methods=["GET"])
def api_draft():
    # params: radiant (csv), dire (csv), pf_r, pf_d
    rad = request.args.get("radiant","")
    dire = request.args.get("dire","")
    pf_r = float(request.args.get("pf_r", 0.5))
    pf_d = float(request.args.get("pf_d", 0.5))
    rad_list = [int(x) for x in rad.replace(",", " ").split() if x.strip().isdigit()]
    dire_list = [int(x) for x in dire.replace(",", " ").split() if x.strip().isdigit()]
    de = DraftEngine(rad_list, dire_list, players_factor_r=pf_r, players_factor_d=pf_d)
    res = de.draft_score()
    return jsonify(res)

@app.route("/api/live_analysis", methods=["GET"])
def api_live_analysis():
    # params: team_r, team_d, radiant (csv), dire (csv), networth, mc
    tr = int(request.args.get("team_r", 0))
    td = int(request.args.get("team_d", 0))
    rad = request.args.get("radiant","")
    dire = request.args.get("dire","")
    net = int(request.args.get("networth", 0))
    mc = int(request.args.get("mc", 0)) or None
    rad_list = [int(x) for x in rad.replace(",", " ").split() if x.strip().isdigit()]
    dire_list = [int(x) for x in dire.replace(",", " ").split() if x.strip().isdigit()]

    # update/load aggregated stats - assume aggregates exist
    stats_r = StatsEngine(tr)
    stats_d = StatsEngine(td)
    draft = DraftEngine(rad_list, dire_list).draft_score()
    le = LiveEngine(draft, team_wr_r=stats_r.team_wr(), team_wr_d=stats_d.team_wr())
    p_live = le.live_win_probability(networth_diff=net)
    p_mc = monte_carlo(p_live, n=mc) if mc else None

    out = {"draft": draft, "live_prob": p_live, "mc_prob": p_mc, "team_wr_r": stats_r.team_wr(), "team_wr_d": stats_d.team_wr()}
    return jsonify(out)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)