# mc_simulation.py
import numpy as np
from config import MONTE_CARLO_ITER

def simulate_one(p):
    return np.random.rand() < p

def monte_carlo(p, n=None):
    """
    Monte Carlo estimate of probability given single-match probability p.
    n: number of iterations (None -> use MONTE_CARLO_ITER from config)
    """
    n_iter = int(n) if n else int(MONTE_CARLO_ITER)
    # vectorized approach for speed if memory allows
    # but to keep memory low, run in chunks
    wins = 0
    chunk = 100000  # process in chunks
    done = 0
    while done < n_iter:
        cur = min(chunk, n_iter - done)
        r = np.random.rand(cur)
        wins += int((r < p).sum())
        done += cur
    return wins / n_iter