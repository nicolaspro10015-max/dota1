# Monte Carlo simulator for match and series
import random, math
def simulate_match_once(score_r, score_d, scale=200, sigma=0.05):
    s_r = score_r + random.gauss(0, sigma*score_r)
    s_d = score_d + random.gauss(0, sigma*score_d)
    p = 1 / (1 + math.exp(-(s_r - s_d)/scale))
    return random.random() < p

def simulate_series(score_r, score_d, n=5000, best_of=3):
    wins = 0
    for _ in range(n):
        r_wins = 0; d_wins = 0
        while r_wins <= best_of//2 and d_wins <= best_of//2:
            if simulate_match_once(score_r, score_d):
                r_wins += 1
            else:
                d_wins += 1
            if r_wins > best_of//2 or d_wins > best_of//2:
                break
        if r_wins > d_wins:
            wins += 1
    return wins / n
