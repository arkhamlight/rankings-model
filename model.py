"""College football power rating model (ported from CFB_Power_Rankings.xlsx).

Ratings come only from game results (no preseason input), plus an optional
blend of opponent-adjusted team-stat ranks. Every knob lives in settings.json.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _read_csv(name):
    with open(os.path.join(HERE, "data", name), newline="") as f:
        return list(csv.DictReader(f))


def load_inputs():
    settings = json.load(open(os.path.join(HERE, "settings.json")))
    games = [
        dict(week=int(r["week"]), away=r["away"], away_pts=int(r["away_pts"]),
             home=r["home"], home_pts=int(r["home_pts"]), neutral=r["neutral"].strip().upper() == "Y")
        for r in _read_csv("games.csv")
    ]
    teams = [(r["team"], r["conference"]) for r in _read_csv("teams.csv")]
    other = {r["team"]: r["level"] for r in _read_csv("other_opponents.csv")}
    stats = {r["team"]: r for r in _read_csv("team_stats.csv")}
    rivals = {(r["team_a"], r["team_b"]) for r in _read_csv("rivalries.csv")}
    rivals |= {(b, a) for a, b in rivals}
    voters = [dict(name=r["voter"], bad=float(r["bad_loss_weight"]), close=float(r["close_loss_reward"]),
                   rival=float(r["rivalry_loss_comp"]), decay=float(r["recency_decay"]))
              for r in _read_csv("voters.csv")]
    g5 = [(r["team"], int(r["equivalent_p4_rank"])) for r in _read_csv("g5_contenders.csv")]
    return settings, games, teams, other, stats, rivals, voters, g5


def team_rows(games, teams, other):
    """One row per team per game (away side first, then home), like the Calc sheet."""
    names = {t for t, _ in teams}
    rows = []
    for g in games:
        for side in (0, 1):
            team, pf, opp, pa = ((g["away"], g["away_pts"], g["home"], g["home_pts"]) if side == 0
                                 else (g["home"], g["home_pts"], g["away"], g["away_pts"]))
            loc = 0 if g["neutral"] else (-1 if side == 0 else 1)
            level = "P4" if opp in names else other.get(opp, "FCS")
            rows.append(dict(week=g["week"], team=team, opp=opp, margin=pf - pa, win=1 if pf > pa else 0,
                             loc=loc, level=level))
    # loss number in season order (earlier weeks first, then row order within a week)
    seen = {}
    for r in sorted(enumerate(rows), key=lambda x: (x[1]["week"], x[0])):
        row = r[1]
        if row["win"] == 0:
            seen[row["team"]] = seen.get(row["team"], 0) + 1
            row["loss_no"] = seen[row["team"]]
        else:
            row["loss_no"] = 0
    return rows


def game_value(S, r, opp_str):
    clamp = max(-S["margin_cap"], min(S["margin_cap"], r["margin"] - r["loc"] * S["home_field_pts"]))
    v = (r["win"] * S["win_weight"] * opp_str
         - (1 - r["win"]) * S["loss_weight"] * max(0.0, 1 - opp_str)
         + S["margin_weight"] * clamp / S["margin_cap"])
    c = S["close_game_pts"]
    if r["win"] == 1 and r["level"] == "P4" and opp_str < S["bad_team_threshold"]:
        v -= S["penalty_narrow_win"] * max(0, c + 1 - r["margin"]) / c
    if r["win"] == 0 and r["level"] == "P4" and opp_str >= S["good_team_threshold"]:
        v += S["reward_close_loss"] * max(0, c + 1 + r["margin"]) / c
    if r["level"] == "G5":
        f = S["full_credit_margin_g5"]
        v -= S["penalty_g5"] * (1 if r["win"] == 0 else max(0, f - r["margin"]) / f)
    if r["level"] == "FCS":
        f = S["full_credit_margin_fcs"]
        v -= S["penalty_fcs"] * (1 if r["win"] == 0 else max(0, f - r["margin"]) / f)
    if r["loss_no"] > 1:
        v -= S["loss_escalation"] * (r["loss_no"] - 1)
    return v


def stats_composite(S, teams, stats, rows):
    """Opponent-adjusted stat percentiles -> one 0-1 composite per team."""
    n = S["fbs_teams"]
    pct = {}
    for t, _ in teams:
        s = stats.get(t)
        if not s:
            pct[t] = None
            continue
        def p(k):
            v = s.get(k, "")
            return 0.5 if v in ("", None) else (n - float(v)) / (n - 1)
        pct[t] = dict(ro=p("rush_off_rank"), rd=p("rush_def_rank"), po=p("pass_off_rank"),
                      pd=p("pass_def_rank"), to=p("turnover_margin_rank"), pen=p("fewest_penalty_yds_rank"))
    out = {}
    w = S["stats_weights"]
    for t, _ in teams:
        if pct[t] is None:
            out[t] = 0.5
            continue
        mine = [r for r in rows if r["team"] == t]
        def opp_avg(key):
            vals = []
            for r in mine:
                if r["level"] == "P4":
                    vals.append(pct[r["opp"]][key] if pct.get(r["opp"]) else 0.5)
                else:
                    vals.append(S["stats_g5_pct"] if r["level"] == "G5" else S["stats_fcs_pct"])
            return sum(vals) / len(vals) if vals else 0.5
        k = S["stats_opp_adjust"]
        P = pct[t]
        adj = dict(ro=P["ro"] + k * (opp_avg("rd") - 0.5), rd=P["rd"] + k * (opp_avg("ro") - 0.5),
                   po=P["po"] + k * (opp_avg("pd") - 0.5), pd=P["pd"] + k * (opp_avg("po") - 0.5))
        num = (w["rush_off"] * adj["ro"] + w["rush_def"] * adj["rd"] + w["pass_off"] * adj["po"]
               + w["pass_def"] * adj["pd"] + w["turnover_margin"] * P["to"] + w["penalties"] * P["pen"])
        out[t] = num / sum(w.values())
    return out


def rate(settings, games, teams, other, stats):
    S = settings
    mult = S["conference_multipliers"]
    conf = dict(teams)
    rows = team_rows(games, teams, other)
    cur_wk = max(g["week"] for g in games)
    for r in rows:
        r["wt"] = S["recency_decay"] ** (cur_wk - r["week"])
    floor = S["rating_floor"]
    by_team = {t: [r for r in rows if r["team"] == t] for t, _ in teams}
    games_played = {t: len(v) for t, v in by_team.items()}
    wins = {t: sum(r["win"] for r in v) for t, v in by_team.items()}

    strength = {t: floor + (1 - floor) * (wins[t] / games_played[t] if games_played[t] else 0.5) for t, _ in teams}
    scores = {}
    for _pass in range(4):
        opp_s = []
        for r in rows:
            if r["level"] == "P4":
                base = strength[r["opp"]] * mult[conf[r["opp"]]]
            else:
                base = S["g5_strength"] if r["level"] == "G5" else S["fcs_strength"]
            opp_s.append((1 - r["loc"] * S["location_strength_adj"]) * base)
        for r, s in zip(rows, opp_s):
            r["opp_str"] = s
        scores = {}
        for t, _ in teams:
            mine = by_team[t]
            if not mine:
                continue
            wsum = sum(r["wt"] for r in mine)
            val = sum(game_value(S, r, r["opp_str"]) * r["wt"] for r in mine) / wsum
            sos = sum(r["opp_str"] * r["wt"] * (1 if r["win"] else S["sos_credit_for_losses"]) for r in mine) / wsum
            scores[t] = val + S["sos_weight"] * sos
        lo, hi = min(scores.values()), max(scores.values())
        strength = {t: (floor + (1 - floor) * (scores[t] - lo) / (hi - lo) if t in scores and hi > lo
                        else floor + (1 - floor) * 0.5) for t, _ in teams}

    comp = stats_composite(S, teams, stats, rows)
    out = []
    for t, c in teams:
        mine = by_team[t]
        if not mine:
            continue
        wsum = sum(r["wt"] for r in mine)
        out.append(dict(team=t, conference=c, games=len(mine), wins=wins[t], losses=len(mine) - wins[t],
                        results_rating=scores[t], stats_composite=comp[t],
                        rating=scores[t] + S["stats_weight"] * (comp[t] - 0.5),
                        sos=sum(r["opp_str"] * r["wt"] for r in mine) / wsum,
                        conf_mult=mult[c]))
    out.sort(key=lambda d: -d["rating"])  # stable: ties keep team-list order, like the workbook
    for i, d in enumerate(out, 1):
        d["rank"] = i
    return out, rows, comp, cur_wk
