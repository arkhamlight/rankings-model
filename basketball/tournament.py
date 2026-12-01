"""76-team NCAA tournament: projected bracket today + Monte Carlo odds for every team.

Same rules as the workbook's Bracket and Tournament Sim tabs:
  * 32 automatic bids: each conference champion is drawn with chance proportional to
    EXP(k x rating) among its tournament-eligible teams.
  * Ratings get rest-of-season noise (normal, SD = rest_of_season_sd) for selection and seeding.
  * 44 at-large bids: best noisy ratings among the top-100 pool that didn't win an auto bid.
  * Opening round: the 12 lowest AQs play each other (6 games), and so do the 12 lowest at-larges.
  * 64 entries seeded on the S-curve; games use today's ratings:
    P(A beats B) = Phi((rating A - rating B) x points_per_rating / game_sd_pts).
"""
import math
import random

# Bracket order of the 64 entries by seed rank (1 = best overall). Each region is 16 slots;
# consecutive slots play each other, winners keep pairing (region 1 & 4 meet in the Final Four,
# regions 2 & 3 in the other semifinal). Copied from the workbook.
SLOT_RANKS = [1, 64, 32, 33, 17, 48, 16, 49, 24, 41, 9, 56, 25, 40, 8, 57,
              2, 63, 31, 34, 18, 47, 15, 50, 23, 42, 10, 55, 26, 39, 7, 58,
              3, 62, 30, 35, 19, 46, 14, 51, 22, 43, 11, 54, 27, 38, 6, 59,
              4, 61, 29, 36, 20, 45, 13, 52, 21, 44, 12, 53, 28, 37, 5, 60]
SEED_ORDER = [1, 16, 8, 9, 5, 12, 4, 13, 6, 11, 3, 14, 7, 10, 2, 15]


def _phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _setup(S, ratings, teams):
    T = S["tournament"]
    by = {d["team"]: d for d in ratings}
    # Every team in team-list order; teams with no games get rating -1 (like the workbook).
    info = []
    for i, (t, c, elig) in enumerate(teams):
        d = by.get(t)
        info.append(dict(idx=i, team=t, conf=c, eligible=elig, games=d["games"] if d else 0,
                         rating=d["rating"] if d else -1.0))
    confs = []
    seen = {}
    for x in info:
        if x["conf"] not in seen:
            seen[x["conf"]] = len(confs)
            confs.append((x["conf"], []))
        confs[seen[x["conf"]]][1].append(x["idx"])
    k = T["conf_tourney_k"]
    conf_draw = []
    for c, members in confs:
        w = [math.exp(k * info[i]["rating"]) if info[i]["eligible"] else 0.0 for i in members]
        tot = sum(w)
        if tot <= 0:
            continue
        cum, acc = [], 0.0
        for x in w:
            acc += x / tot
            cum.append(acc)
        conf_draw.append((c, members, cum, [x / tot for x in w]))
    elig = [x for x in info if x["eligible"]]
    elig.sort(key=lambda x: -(x["rating"] + x["idx"] / 1e7))
    pool = [x["idx"] for x in elig[:T["at_large_pool"]]]
    return info, conf_draw, pool


def project_today(S, ratings, teams):
    """The field and bracket if the season ended today (no randomness)."""
    T = S["tournament"]
    n_aq_open, n_al_open = T["opening_round_aq"], T["opening_round_at_large"]
    info, _, _ = _setup(S, ratings, teams)
    key = {x["idx"]: (x["rating"] + (x["idx"] + 30) / 1e9) for x in info}  # workbook tiebreak
    ok = [x for x in info if x["eligible"] and x["games"] > 0]
    aq = {}
    for x in ok:
        c = x["conf"]
        if c not in aq or key[x["idx"]] > key[aq[c]]:
            aq[c] = x["idx"]
    aq_ids = sorted(aq.values(), key=lambda i: -key[i])
    n_al = T["field_size"] - len(aq_ids)
    al_ids = sorted([x["idx"] for x in ok if x["idx"] not in set(aq_ids)], key=lambda i: -key[i])[:n_al]
    direct_aq, open_aq = aq_ids[:len(aq_ids) - n_aq_open], aq_ids[len(aq_ids) - n_aq_open:]
    direct_al, open_al = al_ids[:n_al - n_al_open], al_ids[n_al - n_al_open:]
    pairs = [open_aq[i:i + 2] for i in range(0, len(open_aq), 2)] + [open_al[i:i + 2] for i in range(0, len(open_al), 2)]
    ppu, sd = T["points_per_rating"], T["game_sd_pts"]
    entities = [dict(teams=[i], rating=info[i]["rating"]) for i in direct_aq + direct_al]
    for a, b in pairs:
        entities.append(dict(teams=[a, b], rating=(info[a]["rating"] + info[b]["rating"]) / 2,
                             p_first=_phi((info[a]["rating"] - info[b]["rating"]) * ppu / sd)))
    entities.sort(key=lambda e: -e["rating"])
    regions = [[None] * 16 for _ in range(4)]
    for rank, e in enumerate(entities, 1):
        seed = (rank - 1) // 4 + 1
        pos = (rank - 1) % 4
        region = pos if seed % 2 == 1 else 3 - pos
        e["seed"], e["region"] = seed, region + 1
        regions[region][SEED_ORDER.index(seed)] = e

    def label(e):
        names = [info[i]["team"] for i in e["teams"]]
        return names[0] if len(names) == 1 else f"{names[0]} / {names[1]}"

    out_regions = [[dict(seed=e["seed"], team=label(e),
                         auto=all(i in aq.values() for i in e["teams"]),
                         first_four=len(e["teams"]) == 2,
                         p_first=e.get("p_first"))
                    for e in reg] for reg in regions]
    field = []
    for i in aq_ids + al_ids:
        e = next(e for e in entities if i in e["teams"])
        field.append(dict(team=info[i]["team"], conf=info[i]["conf"], rating=info[i]["rating"],
                          bid="Auto" if i in aq.values() else "At-large", seed=e["seed"], region=e["region"],
                          first_four=len(e["teams"]) == 2))
    field.sort(key=lambda f: (f["seed"], f["region"]))
    last_in = [info[i]["team"] for i in al_ids[-4:]]
    first_out = [info[i]["team"] for i in sorted([x["idx"] for x in ok if x["idx"] not in set(aq_ids) | set(al_ids)],
                                                     key=lambda i: -key[i])[:4]]
    return dict(regions=out_regions, field=field, last_in=last_in, first_out=first_out)


def simulate(S, ratings, teams, seed=None):
    T = S["tournament"]
    n = T["simulations"]
    rng = random.Random(seed)
    gauss, rnd = rng.gauss, rng.random
    info, conf_draw, pool = _setup(S, ratings, teams)
    rating = [x["rating"] for x in info]
    sig = T["rest_of_season_sd"]
    scale = T["points_per_rating"] / T["game_sd_pts"]
    n_aq = len(conf_draw)
    n_al = T["field_size"] - n_aq
    n_aq_open, n_al_open = T["opening_round_aq"], T["opening_round_at_large"]
    slot_idx = [r - 1 for r in SLOT_RANKS]
    N = len(info)
    cnt = {k: [0] * N for k in ("make", "auto", "atl", "r64", "r32", "s16", "e8", "f4", "final", "champ")}
    seed_sum = [0] * N
    p_cache = {}

    def play(a, b):
        key = (a, b)
        p = p_cache.get(key)
        if p is None:
            p = p_cache[key] = _phi((rating[a] - rating[b]) * scale)
        return a if rnd() < p else b

    from bisect import bisect_left
    for _ in range(n):
        aqs = []
        for _c, members, cum, _w in conf_draw:
            j = bisect_left(cum, rnd())
            aqs.append(members[min(j, len(members) - 1)])
        aq_set = set(aqs)
        aq_val = sorted(((rating[i] + gauss(0, sig), i) for i in aqs), reverse=True)
        al_val = sorted(((rating[i] + gauss(0, sig), i) for i in pool if i not in aq_set), reverse=True)[:n_al]
        for i in aqs:
            cnt["auto"][i] += 1
            cnt["make"][i] += 1
        for _v, i in al_val:
            cnt["atl"][i] += 1
            cnt["make"][i] += 1
        entries = aq_val[:n_aq - n_aq_open] + al_val[:n_al - n_al_open]
        for group in (aq_val[n_aq - n_aq_open:], al_val[n_al - n_al_open:]):
            for k in range(0, len(group), 2):
                (va, a), (vb, b) = group[k], group[k + 1]
                entries.append(((va + vb) / 2, play(a, b)))
        entries.sort(reverse=True)
        for rank, (_v, i) in enumerate(entries):
            seed_sum[i] += rank // 4 + 1
        alive = [entries[r][1] for r in slot_idx]
        for i in alive:
            cnt["r64"][i] += 1
        for rnd_name in ("r32", "s16", "e8", "f4"):
            alive = [play(alive[k], alive[k + 1]) for k in range(0, len(alive), 2)]
            for i in alive:
                cnt[rnd_name][i] += 1
        semis = [play(alive[0], alive[3]), play(alive[1], alive[2])]
        for i in semis:
            cnt["final"][i] += 1
        cnt["champ"][play(semis[0], semis[1])] += 1

    out = []
    for x in info:
        i = x["idx"]
        d = {k: cnt[k][i] / n for k in cnt}
        d.update(team=x["team"], conf=x["conf"], rating=x["rating"], games=x["games"], eligible=x["eligible"],
                 avg_seed=seed_sum[i] / cnt["r64"][i] if cnt["r64"][i] else None)
        out.append(d)
    out.sort(key=lambda d: (-d["champ"], -d["f4"], -d["make"], -d["rating"]))
    return out, n
