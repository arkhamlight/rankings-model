"""12-team College Football Playoff: projected field + Monte Carlo odds.

Rules modelled (2026-27): the highest-rated team in each Power 4 conference and the best
Group of 6 contender get automatic bids; Notre Dame gets in if ranked in the top 12;
at-large teams fill the field to 12. Straight seeding 1-12 by rating; seeds 1-4 get byes;
seeds 5-8 host first-round games; no re-seeding.
"""
import random
from statistics import NormalDist

PHI = NormalDist().cdf


def build_pool(P, ratings, g5):
    pool = [dict(team=d["team"], group=d["conference"], rating=d["rating"]) for d in ratings[:P["pool_size"]]]
    by_rank = [d["rating"] for d in ratings]
    for team, eq_rank in g5:
        pool.append(dict(team=team, group="G5", rating=by_rank[min(eq_rank, len(by_rank)) - 1]))
    return pool


def select_and_seed(pool, draws):
    n = len(pool)
    order = sorted(range(n), key=lambda i: -draws[i])
    rank = {i: k + 1 for k, i in enumerate(order)}
    best = {}
    for i in range(n):
        g = pool[i]["group"]
        if g != "Independent" and (g not in best or draws[i] > draws[best[g]]):
            best[g] = i
    auto = set(best.values())
    auto |= {i for i in range(n) if pool[i]["group"] == "Independent" and pool[i]["team"] == "Notre Dame" and rank[i] <= 12}
    slots = 12 - len(auto)
    at_large = [i for i in order if i not in auto][:slots]
    field = sorted(auto | set(at_large), key=lambda i: rank[i])
    return field, auto  # field[k] is seed k+1


def play(P, draws, a, b, home_a=0.0):
    p = PHI(((draws[a] - draws[b]) * P["points_per_rating_unit"] + home_a) / P["game_sd"])
    return a if random.random() < p else b


def run_bracket(P, draws, seeds):
    s = lambda k: seeds[k - 1]
    h = P["home_field_first_round"]
    r1 = [play(P, draws, s(5), s(12), h), play(P, draws, s(6), s(11), h),
          play(P, draws, s(7), s(10), h), play(P, draws, s(8), s(9), h)]
    qf = [play(P, draws, s(1), r1[3]), play(P, draws, s(2), r1[2]),
          play(P, draws, s(3), r1[1]), play(P, draws, s(4), r1[0])]
    sf = [play(P, draws, qf[0], qf[3]), play(P, draws, qf[1], qf[2])]
    champ = play(P, draws, sf[0], sf[1])
    return r1, qf, sf, champ


def simulate(settings, ratings, g5, seed=None):
    P = settings["playoff"]
    if seed is not None:
        random.seed(seed)
    pool = build_pool(P, ratings, g5)
    n = len(pool)
    base = [t["rating"] for t in pool]

    # "If the season ended today": no rest-of-season noise
    field, auto = select_and_seed(pool, base)
    today = [dict(seed=k + 1, team=pool[i]["team"], group=pool[i]["group"], rating=base[i],
                  bid="Auto" if i in auto else "At-large") for k, i in enumerate(field)]

    N = P["simulations"]
    c = {k: [0] * n for k in ("make", "auto", "bye", "seed_sum", "qf", "sf", "final", "title")}
    for _ in range(N):
        draws = [b + random.gauss(0, P["rest_of_season_noise"]) for b in base]
        seeds, auto = select_and_seed(pool, draws)
        for k, i in enumerate(seeds):
            c["make"][i] += 1
            c["seed_sum"][i] += k + 1
            if k < 4:
                c["bye"][i] += 1
                c["qf"][i] += 1
        for i in auto:
            c["auto"][i] += 1
        r1, qf, sf, champ = run_bracket(P, draws, seeds)
        for i in r1:
            c["qf"][i] += 1
        for i in qf:
            c["sf"][i] += 1
        for i in sf:
            c["final"][i] += 1
        c["title"][champ] += 1
    odds = []
    for i, t in enumerate(pool):
        mk = c["make"][i]
        odds.append(dict(team=t["team"], group=t["group"], rating=t["rating"], make=mk / N, auto=c["auto"][i] / N,
                         bye=c["bye"][i] / N, avg_seed=(c["seed_sum"][i] / mk) if mk else None,
                         qf=c["qf"][i] / N, sf=c["sf"][i] / N, final=c["final"][i] / N, title=c["title"][i] / N))
    odds.sort(key=lambda d: (-d["title"], -d["make"], -d["rating"]))
    return today, odds, N
