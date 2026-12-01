"""Run everything for both sports.

Football:   ratings -> simulated AP poll -> playoff odds -> docs/data.js
Basketball: ratings -> projected bracket -> tournament odds -> docs/basketball/data.js

Usage:  python3 build.py
Then open docs/index.html in a browser (or push to GitHub Pages).
"""
import datetime
import json
import os

from model import load_inputs, rate
from playoff import simulate
from poll import simulate_poll

HERE = os.path.dirname(os.path.abspath(__file__))


def r3(x):
    return None if x is None else round(x, 4)


def main():
    settings, games, teams, other, stats, rivals, voters, g5 = load_inputs()
    ratings, rows, comp, week = rate(settings, games, teams, other, stats)
    poll, ballots = simulate_poll(settings, rows, ratings, rivals, voters, week, teams)
    today, odds, n_sims = simulate(settings, ratings, g5, seed=settings["playoff"].get("random_seed"))

    record = {d["team"]: f'{d["wins"]}-{d["losses"]}' for d in ratings}
    model_rank = {d["team"]: d["rank"] for d in ratings}
    data = {
        "meta": {
            "title": settings.get("site_title", "College Football Power Rankings"),
            "week": week,
            "games": len(games),
            "updated": datetime.date.today().isoformat(),
            "simulations": n_sims,
        },
        "rankings": [dict(rank=d["rank"], team=d["team"], conf=d["conference"], record=record[d["team"]],
                          rating=r3(d["rating"]), results=r3(d["results_rating"]), stats=r3(d["stats_composite"]),
                          sos=r3(d["sos"])) for d in ratings],
        "poll": [dict(rank=d["rank"], team=d["team"], record=record[d["team"]], points=d["points"], first=d["first"],
                      avg=round(d["avg"], 1), high=d["high"], low=d["low"], model=model_rank[d["team"]])
                 for d in poll[:25]],
        "others": [dict(team=d["team"], points=d["points"]) for d in poll[25:] if d["points"] > 0],
        "bracket": [dict(seed=d["seed"], team=d["team"], group=d["group"], bid=d["bid"],
                         record=record.get(d["team"], "")) for d in today],
        "odds": [dict(team=d["team"], group=d["group"], record=record.get(d["team"], ""), make=r3(d["make"]),
                      auto=r3(d["auto"]), bye=r3(d["bye"]), avg_seed=None if d["avg_seed"] is None else round(d["avg_seed"], 1),
                      qf=r3(d["qf"]), sf=r3(d["sf"]), final=r3(d["final"]), title=r3(d["title"]))
                 for d in odds if d["make"] > 0],
    }
    out = os.path.join(HERE, "docs", "data.js")
    with open(out, "w") as f:
        f.write("window.MODEL_DATA = " + json.dumps(data, indent=1) + ";\n")

    print(f"Through week {week}: {len(games)} games, {len(ratings)} rated teams, {n_sims:,} playoff simulations")
    print("Top 5:", ", ".join(f'{d["rank"]}. {d["team"]}' for d in ratings[:5]))
    print("Title odds:", ", ".join(f'{d["team"]} {d["title"]:.1%}' for d in odds[:5]))
    print(f"Wrote {os.path.relpath(out, HERE)}")


if __name__ == "__main__":
    main()
    from colors import write_colors
    print(f"Wrote docs/colors.js ({write_colors()} teams' colors)")
    print()
    import subprocess
    import sys
    subprocess.run([sys.executable, os.path.join(HERE, "basketball", "build.py")], check=True)
