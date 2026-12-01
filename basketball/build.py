"""Basketball: ratings -> projected bracket -> tournament odds -> docs/basketball/data.js

Usage (from the project folder):  python3 build.py        (builds football and basketball)
                                   python3 basketball/build.py   (basketball only)
"""
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from model import load_inputs, rate  # noqa: E402
from tournament import project_today, simulate  # noqa: E402


def r4(x):
    return None if x is None else round(x, 4)


def main():
    S, games, teams, stats = load_inputs()
    names = {t for t, _, _ in teams}
    unknown = sorted({n for g in games for n in (g["away"], g["home"]) if n not in names})
    ratings, rows, week = rate(S, games, teams, stats)
    today = project_today(S, ratings, teams)
    odds, n_sims = simulate(S, ratings, teams, seed=S["tournament"].get("random_seed"))
    record = {d["team"]: f'{d["wins"]}-{d["losses"]}' for d in ratings}

    data = {
        "meta": {"title": S.get("site_title", "College Basketball Power Rankings"), "week": week,
                 "games": len(games), "updated": datetime.date.today().isoformat(), "simulations": n_sims},
        "rankings": [dict(rank=d["rank"], team=d["team"], conf=d["conference"], record=record[d["team"]],
                          rating=r4(d["rating"]), sos=r4(d["sos"])) for d in ratings],
        "odds": [dict(team=d["team"], conf=d["conf"], record=record.get(d["team"], "0-0"),
                      make=r4(d["make"]), auto=r4(d["auto"]), atl=r4(d["atl"]),
                      avg_seed=None if d["avg_seed"] is None else round(d["avg_seed"], 1),
                      r64=r4(d["r64"]), r32=r4(d["r32"]), s16=r4(d["s16"]), e8=r4(d["e8"]),
                      f4=r4(d["f4"]), final=r4(d["final"]), champ=r4(d["champ"]))
                 for d in odds if d["make"] > 0],
        "bracket": today["regions"],
        "last_in": today["last_in"],
        "first_out": today["first_out"],
    }
    out_dir = os.path.join(HERE, "..", "docs", "basketball")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "data.js")
    with open(out, "w") as f:
        f.write("window.MODEL_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")

    print(f"Basketball through week {week}: {len(games)} games, {len(ratings)} rated teams, "
          f"{n_sims:,} tournament simulations")
    print("Top 5:", ", ".join(f'{d["rank"]}. {d["team"]}' for d in ratings[:5]))
    print("Title odds:", ", ".join(f'{d["team"]} {d["champ"]:.1%}' for d in odds[:5]))
    # Names not on teams.csv count as non-Division I. Flag the ones that look like typos of a D1 name.
    import difflib
    suspects = [(n, difflib.get_close_matches(n, list(names), 1, 0.9)) for n in unknown]
    suspects = [(n, m[0]) for n, m in suspects if m]
    print(f"{len(unknown)} non-Division I opponents.")
    for n, m in suspects:
        print(f"  Check spelling: '{n}' isn't on teams.csv. Did you mean '{m}'?")


if __name__ == "__main__":
    main()
