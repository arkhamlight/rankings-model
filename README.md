# College Football + Basketball Power Rankings

Your two Excel models rebuilt in Python, with one website that has both sports.
The math matches the workbooks: football ratings and the simulated AP poll match
`CFB_Power_Rankings.xlsx`, and basketball ratings match `CBB_Power_Rankings.xlsx`
to 15 decimal places. A full rebuild, including 20,000 football playoff simulations
and 10,000 basketball tournament simulations, takes about 2 seconds.

## What's in here

| Path | What it is |
|---|---|
| `data/games.csv` | **Football games.** Update weekly. |
| `basketball/data/games.csv` | **Basketball games.** Update whenever you like. |
| `build.py` | Builds both sports. Run this after adding games. |
| `docs/` | The website. `docs/index.html` is football, `docs/basketball/index.html` is basketball. GitHub Pages serves this folder. |
| `settings.json`, `basketball/settings.json` | Every knob from each workbook's Settings tab. |
| `data/teams.csv`, `basketball/data/teams.csv` | Rated teams and conferences. Basketball has a `tournament_eligible` column (`N` for teams still transitioning to D1). |
| `data/team_stats.csv`, `basketball/data/team_stats.csv` | Optional national stat ranks (1 = best). Blank = average. |
| `data/other_opponents.csv`, `data/g5_contenders.csv`, `data/rivalries.csv`, `data/voters.csv` | Football only: G5 opponents, G6 playoff contenders, rivalries, the 25 poll voters. |
| `model.py`, `poll.py`, `playoff.py` | Football model, AP poll, 12-team playoff. |
| `basketball/model.py`, `basketball/tournament.py` | Basketball model and 76-team tournament. |

## Adding games

One line per game, away team first. Same format for both sports:

```
week,away,away_pts,home,home_pts,neutral
13,Michigan,24,Ohio State,27,
4,Duke,77,UConn,63,Y
```

Put `Y` in the last column only for a neutral site. Team names must match that sport's
`teams.csv` exactly.

- **Football:** only games with at least one Power 4 team or Notre Dame. Opponents not on
  `teams.csv` count as FCS unless listed as `G5` in `data/other_opponents.csv`.
- **Basketball:** every D1 game. Anyone not on `teams.csv` counts as non-Division I.
  Weeks run Monday to Sunday: week 1 = Nov 1–8, week 2 = Nov 9–15, week 3 = Nov 16–22, and so on.
  The build warns you if a name looks like a typo of a D1 team.

## Run it on your Mac (optional)

1. Open this folder in VS Code (File > Open Folder).
2. In VS Code's terminal (Terminal > New Terminal) run `python3 build.py`. No packages to install.
3. It prints each sport's top 5 and title odds. Double-click `docs/index.html` to see the site.

You don't have to run it yourself. If the site is on GitHub with the included workflow,
GitHub runs `build.py` for you every time a games file changes (see below).

## Put it online with GitHub Pages (free)

1. Make a free account at github.com and install **GitHub Desktop** (desktop.github.com).
2. In GitHub Desktop: File > Add Local Repository, choose this folder, create a repository when it asks,
   then click **Publish repository** and uncheck "Keep this code private".
3. On github.com, open the repository > **Settings** > **Pages**. Choose **Deploy from a branch**,
   branch **main**, folder **/docs**, and save.
4. Your site is live in a minute or two at `https://YOUR-USERNAME.github.io/REPOSITORY-NAME/`.
   Basketball is at `.../REPOSITORY-NAME/basketball/`, and each page links to the other.
5. Go to **Settings** > **Actions** > **General** > **Workflow permissions**, choose
   **Read and write permissions**, and save. This lets GitHub rebuild the site for you.

## Weekly routine (no Python needed)

1. On github.com, open `data/games.csv` (football) or `basketball/data/games.csv`.
2. Click the pencil icon, add the new lines at the bottom, click **Commit changes**.
3. GitHub rebuilds the site automatically. Watch it under the **Actions** tab; a green check
   means it's done. Refresh your site.

This works from your phone too.

## Changing the model

Edit `settings.json` (football) or `basketball/settings.json`, commit, and the site rebuilds.

Basketball notes, carried over from the workbook:
- `"use_location": false` — the workbook's home-court adjustment never actually ran (its location
  column was empty), so home/away and neutral sites currently don't change ratings. Set this to
  `true` to turn on the 3.5-point home-court adjustment. Rankings will shift a bit.
- Team stats are blended in only once you fill in `basketball/data/team_stats.csv`.
- `tournament.simulations` sets how many seasons are simulated (10,000 by default).
