"""Simulated AP poll: 25 voters re-score the same games with their own priorities."""


def simulate_poll(S, rows, ratings, rivals, voters, cur_wk, teams):
    comp = {d["team"]: d["stats_composite"] for d in ratings}
    c = S["close_game_pts"]
    base = []
    for r in rows:
        if r["team"] not in comp:
            continue
        s = r["opp_str"]  # final-pass opponent strength
        clamp = max(-S["margin_cap"], min(S["margin_cap"], r["margin"] - r["loc"] * S["home_field_pts"]))
        v = S["win_weight"] * r["win"] * s + S["margin_weight"] * clamp / S["margin_cap"]
        if r["win"] == 1 and r["level"] == "P4" and s < S["bad_team_threshold"]:
            v -= S["penalty_narrow_win"] * max(0, c + 1 - r["margin"]) / c
        if r["level"] == "G5":
            f = S["full_credit_margin_g5"]
            v -= S["penalty_g5"] * (1 if r["win"] == 0 else max(0, f - r["margin"]) / f)
        if r["level"] == "FCS":
            f = S["full_credit_margin_fcs"]
            v -= S["penalty_fcs"] * (1 if r["win"] == 0 else max(0, f - r["margin"]) / f)
        if r["loss_no"] > 1:
            v -= S["loss_escalation"] * (r["loss_no"] - 1)
        loss_cost = (1 - r["win"]) * max(0.0, 1 - s)
        close = (max(0, c + 1 + r["margin"]) / c) if (r["win"] == 0 and r["level"] == "P4" and s >= S["good_team_threshold"]) else 0
        rival = 1 if (r["win"] == 0 and (r["team"], r["opp"]) in rivals) else 0
        sos = S["sos_weight"] * s * (1 if r["win"] else S["sos_credit_for_losses"])
        base.append((r["team"], cur_wk - r["week"], v, loss_cost, close, rival, sos))

    # ties break by Teams-list order, as in the workbook
    tiebreak = {t: i for i, (t, _) in enumerate(teams)}
    ballots = []
    for vt in voters:
        num, den = {}, {}
        for team, ago, v, lc, cl, rv, sos in base:
            w = vt["decay"] ** ago
            num[team] = num.get(team, 0) + w * (v - vt["bad"] * lc + vt["close"] * cl + vt["rival"] * rv + sos)
            den[team] = den.get(team, 0) + w
        score = {t: num[t] / den[t] + S["stats_weight"] * (comp[t] - 0.5) for t in num}
        ranked = sorted(score, key=lambda t: (-score[t], tiebreak[t]))
        ballots.append({t: i + 1 for i, t in enumerate(ranked)})

    poll = []
    for t in comp:
        ranks = [b[t] for b in ballots]
        poll.append(dict(team=t, points=sum(26 - k for k in ranks if k <= 25), first=sum(1 for k in ranks if k == 1),
                         avg=sum(ranks) / len(ranks), high=min(ranks), low=max(ranks)))
    poll.sort(key=lambda d: (-(d["points"] * 1000 - d["avg"]), tiebreak[d["team"]]))
    for i, d in enumerate(poll, 1):
        d["rank"] = i
    top25 = [[t for t, k in sorted(b.items(), key=lambda x: x[1])][:25] for b in ballots]
    return poll, top25
