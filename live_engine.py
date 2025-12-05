# live_engine.py
import numpy as np

class LiveEngine:
    def __init__(self, draft_components, team_wr_r=0.5, team_wr_d=0.5):
        """
        draft_components: dict returned by DraftEngine.draft_score()
        team_wr_r/d: team winrates (0..1) from historical data
        """
        self.draft = draft_components
        self.team_wr_r = float(team_wr_r)
        self.team_wr_d = float(team_wr_d)

    def live_base_prob(self, networth_diff=0):
        """
        networth_diff: radiant_networth - dire_networth
        returns base probability for radiant before MC
        """
        # start from draft radiance probability if provided
        if "radiant_prob" in self.draft:
            base = float(self.draft["radiant_prob"])
        else:
            # fallback: simple function of draft scores
            sr = self.draft.get("radiant_score", 500)
            sd = self.draft.get("dire_score", 500)
            base = 1.0 / (1.0 + np.exp(-(sr - sd) / 200.0))
        # adjust by networth: convert networth diff to a soft multiplier
        net_adj = np.tanh(networth_diff / 7000.0) * 0.15  # networth swing up to ±0.15
        base = base + net_adj
        # adjust by historical form difference (team WR)
        wr_adj = (self.team_wr_r - self.team_wr_d) * 0.1  # up to ±0.1
        base = base + wr_adj
        # clamp
        base = max(0.01, min(0.99, base))
        return base

    def live_win_probability(self, networth_diff=0):
        return float(self.live_base_prob(networth_diff))