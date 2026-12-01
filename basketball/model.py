"""Men's college basketball power ratings (ported from CBB_Power_Rankings.xlsx).

All 365 Division I teams are rated from game results only (no preseason input),
plus an optional blend of opponent-adjusted team-stat ranks. Every knob lives
in settings.json.
"""
import csv
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _read_csv(name):
    with open(os.path.join(HERE, "data", name), newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_inputs():
    settings = json.load(open(os.path.join(HERE, "settings.json")))
    games = []
    for r in _read_csv("games.csv"):
        if not (r.get("away") and r.get("home") and r.get("away_pts") and r.get("home_pts")):
            continue
        games.append(dict(week=int(r["week"]), away=r["away"].strip(), away_pts=int(r["away_pts"]),
                          home=r["home"].strip(), home_pts=int(r["home_pts"]),
                          neutral=(r.get("neutral") or "").strip().upper() == "Y"))
    teams = [(r["team"], r["conference"], (r.get("tournament_eligible") or "Y").strip().upper() == "Y")
             for r in _read_csv("teams.csv")]
    stats = {r["team"]: r for r in _read_csv("team_stats.csv")}
    return settings, games, teams, stats


def team_rows(S, games, names):
    """One row per team per game (away side first, then home), like the Calc sheet."""
    rows = []
    for g in games:
        for side in (0, 1):
            team, pf, opp, pa = ((g["away"], g["away_pts"], g["home"], g["home_pts"]) if side == 0
                                 else (g["home"], g["home_pts"], g["away"], g["away_pts"]))
            # +1 home, -1 road, 0 neutral. The workbook never fills this in (its location column
            # is empty), so it is switched off unless settings "use_location" is true.
            loc = 0 if (g["neutral"] or not S.get("use_location")) else (-1 if side == 0 else 1)
            rows.append(dict(week=g["week"], team=team, opp=opp, margin=pf - pa, win=1 if pf > pa else 0,
                             loc=loc, d1=opp in names))
    return rows


def game_value(S, r, opp_str):
    m = r["margin"]
    cap = S["margin_cap"]
    v = (r["win"] * S["win_weight"] * opp_str
         - (1 - r["win"]) * S["loss_weight"] * max(0.0, 1 - opp_str)
         + S["margin_weight"] * max(-cap, min(cap, m - r["loc"] * S["home_court_pts"])) / cap)
    c = S["close_game_pts"]
    if r["win"] == 1 and r["d1"] and m <= c and opp_str < S["bad_team_threshold"]:
        v -= S["penalty_narrow_win"]
    if r["win"] == 0 and r["d1"] and -m <= c and opp_str >= S["good_team_threshold"]:
        v += S["reward_close_loss"]
    if not r["d1"] and (r["win"] == 0 or m < S["non_d1_full_credit_margin"]):
        v -= S["penalty_non_d1"]
    return v


STAT_KEYS = ["scoring_off", "scoring_def", "fg_pct_off", "fg_pct_def", "turnover_margin", "rebound_margin"]


def stats_composite(S, teams, stats, rows):
    """Opponent-adjusted stat percentiles -> one 0-1 composite per team (0.5 when no stats entered)."""
    n = S["d1_teams"]
    pct = {}
    for t, _, _ in teams:
        s = stats.get(t, {})
        p = {}
        for k in STAT_KEYS:
            v = (s.get(k + "_rank") or "").strip()
            p[k] = None if v == "" else (n - float(v)) / (n - 1)
        pct[t] = p
    w = S["stats_weights"]
    k_adj = S["stats_opp_adjust"]
    low = S.get("stats_non_d1_pct", 0.3)
    by_team = {}
    for r in rows:
        by_team.setdefault(r["team"], []).append(r)
    pairs = {"scoring_off": "scoring_def", "scoring_def": "scoring_off",
             "fg_pct_off": "fg_pct_def", "fg_pct_def": "fg_pct_off"}
    out = {}
    for t, _, _ in teams:
        P = pct[t]
        adj = {}
        for k in STAT_KEYS:
            if P[k] is None:
                adj[k] = 0.5
                continue
            adj[k] = P[k]
            if k in pairs:
                vals = []
                for r in by_team.get(t, []):
                    if r["d1"]:
                        ov = pct[r["opp"]][pairs[k]]
                        vals.append(0.5 if ov is None else ov)
                    else:
                        vals.append(low)
                if vals:
                    adj[k] = P[k] + k_adj * (sum(vals) / len(vals) - 0.5)
        out[t] = sum(w[k] * adj[k] for k in STAT_KEYS) / sum(w.values())
    return out


def rate(S, games, teams, stats):
    names = [t for t, _, _ in teams]
    nameset = set(names)
    mult = S["conference_multipliers"]
    conf = {t: c for t, c, _ in teams}
    rows = team_rows(S, games, nameset)
    cur_wk = max(g["week"] for g in games)
    for r in rows:
        r["wt"] = S["recency_decay"] ** (cur_wk - r["week"])
    floor = S["rating_floor"]
    by_team = {t: [] for t in names}
    for r in rows:
        if r["team"] in by_team:
            by_team[r["team"]].append(r)
    gp = {t: len(v) for t, v in by_team.items()}
    wins = {t: sum(r["win"] for r in v) for t, v in by_team.items()}

    strength = {t: floor + (1 - floor) * (wins[t] / gp[t] if gp[t] else 0.5) for t in names}
    for _pass in range(4):
        for r in rows:
            base = strength[r["opp"]] * mult[conf[r["opp"]]] if r["d1"] else S["non_d1_strength"]
            r["opp_str"] = (1 - r["loc"] * S["location_strength_adj"]) * base
        scores = {}
        for t in names:
            mine = by_team[t]
            if not mine:
                continue
            wsum = sum(r["wt"] for r in mine)
            val = sum(game_value(S, r, r["opp_str"]) * r["wt"] for r in mine) / wsum
            sos = sum(r["opp_str"] * r["wt"] for r in mine) / wsum
            scores[t] = val + S["sos_weight"] * sos
        lo, hi = min(scores.values()), max(scores.values())
        strength = {t: (floor + (1 - floor) * (scores[t] - lo) / (hi - lo) if t in scores and hi > lo
                        else floor + (1 - floor) * 0.5) for t in names}

    comp = stats_composite(S, teams, stats, rows)
    out = []
    for t, c, elig in teams:
        mine = by_team[t]
        if not mine:
            continue
        wsum = sum(r["wt"] for r in mine)
        out.append(dict(team=t, conference=c, eligible=elig, games=len(mine), wins=wins[t],
                        losses=len(mine) - wins[t], results_rating=scores[t], stats_composite=comp[t],
                        rating=scores[t] + S["stats_weight"] * (comp[t] - 0.5),
                        sos=sum(r["opp_str"] * r["wt"] for r in mine) / wsum))
    out.sort(key=lambda d: -d["rating"])  # stable: ties keep team-list order, like the workbook
    for i, d in enumerate(out, 1):
        d["rank"] = i
    return out, rows, cur_wk
