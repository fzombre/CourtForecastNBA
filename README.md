# CourtForecastNBA

**Predicts every remaining game of the NBA season, the final standings, the playoffs, the champion and the MVP, and keeps an honest scorecard of how often it's right.**

**[Open the live site →](https://court-forecast-nba.vercel.app)**

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-ML-F7931E?logo=scikitlearn&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-frontend-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-typed-3178C6?logo=typescript&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-deployed-000000?logo=vercel&logoColor=white)

![Upcoming & picks: every game left, with each team's chance to win](docs/screenshots/upcoming.png)

---

## What it is

CourtForecastNBA is a web app that downloads the live NBA schedule and results, rates every team, and turns
those ratings into predictions:

- **Every game:** who's likely to win, and how likely.
- **The season:** each team's expected record, playoff chances and title odds, from 10,000 simulated seasons.
- **The MVP race:** who would win today, and who's most likely to win in April.
- **Its own track record:** every finished game is checked against the pick the app made that morning.

Everything updates by itself as games finish. No manual data entry.

## Results in numbers

| | |
|---|---|
| **67.1%** | of game winners picked correctly across all **1,322 games** of the 2025–26 season, about what betting-market favorites achieve |
| **59.3% → 67.0%** | early-season accuracy before and after two model improvements (2026–27, first 270 games) |
| **28 of 30** | past seasons in which the real MVP was in the model's top 3 (#1 in 16), tested with each season hidden from training |
| **10,000** | simulated seasons behind every playoff and title percentage, in about 2 seconds |
| **0 mismatches** | between the backup data source (ESPN) and NBA.com, checked across 1,266 games |
| **47** | automated tests |

This season's live accuracy is on the [Accuracy tab](https://court-forecast-nba.vercel.app/accuracy) and changes as games finish.

---

## Features

### Upcoming & picks (the home page)
Every game left on the schedule, day by day. Each bar shows both teams' chances; the gold side is the model's pick.
Filter by team, and load 4, 50 or every remaining day at once. Live games appear at the top with the score.

### Accuracy: how often it's right
Every finished game is judged by the pick shown **the morning of that game**: the last prediction before tip-off.
The tab shows the hit rate next to two guesses that need no model (*always the home team*, *the team with the better
record*), whether the model is right as often as it claims to be, week-by-week results, and a full log of every
pick marked ✓ Right or ✗ Wrong.

No prediction is ever written down. The app **rebuilds** each morning's pick by replaying the season with only the
games played before that day. The tests check that the rebuilt picks match what the app showed, exactly.

![Accuracy tab: hit rate, confidence check and week by week](docs/screenshots/accuracy.png)

### Playoff odds
Each team's chance to make the playoffs, win each round and take the title, from 10,000 simulations of the rest of
the regular season, the play-in tournament and every playoff series.

![Playoff odds: title favorite and every team's chances by round](docs/screenshots/playoff-odds.png)

### MVP race
Two views of the MVP race: **the ladder today** (who wins if the season ended now) and **the chance to win**, which
plays the season out, including injuries, the NBA's 65-game eligibility rule and hot starts cooling off. The model
learned from 30 years of MVP voting.

![MVP race: the favorite, chance to win and today's ladder](docs/screenshots/mvp.png)

### Standings and predicted standings
Live East and West standings, and the record the model expects each team to have on any future date, up to the
last day of the regular season.

<table>
  <tr>
    <td><img src="docs/screenshots/standings.png" alt="Live standings by conference"></td>
    <td><img src="docs/screenshots/predicted.png" alt="Predicted standings on a chosen date"></td>
  </tr>
</table>

### Also included
- **Results:** every finished game, newest first, filterable by type (regular season, NBA Cup, play-in, playoffs).
- **Model:** how the model picks, what it learned, and power ratings for all 30 teams.
- **Works on phones:** every page adapts to small screens.

<img src="docs/screenshots/phone.png" alt="The home page on a phone" width="260">

---

## How it works

```mermaid
flowchart LR
    S["NBA schedule & scores<br/>(NBA.com, or ESPN)"] --> E["Elo ratings<br/>+ recent form + rest"]
    E --> L["Logistic regression<br/>win chance for every game"]
    L --> M["Monte Carlo<br/>10,000 seasons"]
    M --> O["Standings, playoff<br/>and title odds"]
    L --> A["Accuracy replay"]
    P["Player stats<br/>(NBA.com)"] --> V["MVP model"]
    M --> V
```

1. **Rate every team (Elo).** Each team has one strength number; 1500 is average. After every game the winner takes
   points from the loser: more for an upset, and more for a big win than a close one. Teams start the season from
   last season's final rating, pulled a quarter of the way back toward average (rosters change over the summer).
2. **Predict each game (logistic regression).** Three numbers describe a matchup: the rating gap, the gap in recent
   scoring margin, and the gap in days of rest. A logistic regression trained on this season's finished games turns
   them into a win probability. Until 300 games have been played, it uses the Elo formula alone.
3. **Simulate the season (Monte Carlo).** Using those probabilities, the app plays out every remaining game, the
   play-in and the playoffs 10,000 times. A team's title odds are simply the share of simulations it wins.
4. **Predict the MVP.** A conditional logit model, trained on 6,800+ player-seasons and every MVP vote since 1996–97,
   weighs points, rebounds, assists, shooting efficiency, plus/minus and team record. It then plays out the rest
   of the season for each contender.

For a plain-language walkthrough of every piece, see **[GUIDE.md](GUIDE.md)**.

---

## Tech stack

| Part | Tools |
|---|---|
| Data & models | Python, pandas, NumPy, scikit-learn, SciPy, [nba_api](https://github.com/swar/nba_api) |
| Backend | FastAPI (REST API) |
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| Testing | pytest |
| Hosting | Vercel (two projects: the API and the website) |

An older all-Python version of the interface, built with Streamlit, is still included (`src/app.py`).

## Architecture

```
Browser ──> Next.js website (Vercel) ──/api/...──> FastAPI (Vercel) ──> NBA.com or ESPN
```

- **Two Vercel projects from one repo:** the API (root folder, FastAPI) and the website (`web/`). The website
  forwards every `/api/...` request to the API's address, set in its `API_URL` environment variable. Every push to
  GitHub redeploys both.
- **Data sources with a fallback:** stats.nba.com doesn't answer cloud servers, so the deployed API gets the schedule
  and live scores from ESPN instead (verified game for game against NBA.com). On a home computer it uses NBA.com
  first.
- **Caching:** the API keeps the schedule and the simulation in memory, downloads again at most every 10 minutes,
  and recomputes only when new results arrive.

## Project structure

```
src/                 Python backend
  data.py            downloads the schedule (NBA.com, ESPN as backup) and builds the table of games
  espn.py            the ESPN backup source
  model.py           Elo ratings, features and the logistic regression
  simulate.py        Monte Carlo: season, play-in and playoffs
  forecast.py        runs the steps above in order
  accuracy.py        rebuilds each morning's pick and scores it (Accuracy tab)
  players.py         player stats for the MVP race
  mvp.py             the MVP model and the MVP race simulation
  api.py             the FastAPI web API the website talks to
  app.py             the older Streamlit interface
web/                 Next.js website (pages in web/app, components in web/components)
tests/               automated tests on made-up data (no internet needed)
scripts/             data tools: daily update, yearly rebuilds, download checks
data/                saved data; three files are kept in git:
  elo_start.json         each team's rating on opening night
  players_snapshot.json  the player stats the deployed site reads
  mvp_history.csv        30 seasons of player stats and MVP winners
docs/screenshots/    the images in this README
GUIDE.md             a plain-language guide to how everything works
```

---

## Run it locally

You need **Python 3.10+** and **Node.js 20+**. On Windows, use `py` wherever you see `python` if `python` isn't
found or opens the Microsoft Store.

**1. Set up the Python backend** (once):
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows (PowerShell: .\.venv\Scripts\Activate.ps1)
# source .venv/bin/activate     # Mac / Linux
pip install -r requirements.txt
```

**2. Start the API** (in the project folder, with the virtual environment active):
```bash
python -m uvicorn api:app --app-dir src --port 8000
```

**3. Start the website** (in a second terminal):
```bash
cd web
npm install       # first time only
npm run dev
```

Open **http://localhost:3000**. Stop either one with **Ctrl + C**.

<details>
<summary>Troubleshooting and other options</summary>

- **"running scripts is disabled on this system"** when activating on Windows: run
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.
- **Check that the NBA download works:** `python scripts/check_data.py`
- **The older Streamlit interface:** `streamlit run src/app.py`, then open http://localhost:8501
- **Browse the API by hand:** with the API running, open http://127.0.0.1:8000/docs

</details>

### Run the tests
```bash
pip install -r requirements-dev.txt
python -m pytest
```

### Keep the deployed site's data fresh
The deployed site can't reach NBA.com, so player stats for the MVP tab come from `data/players_snapshot.json`.
Update it from your own computer (once a day is plenty):

```bash
python scripts/update_data.py           # download today's stats; then commit and push the file
python scripts/update_data.py --push    # or let it commit and push the data files for you
```

The same script makes `data/elo_start.json` the first time it runs in a new season. Its comments explain how to
run it every day automatically with Windows Task Scheduler.

---

## Limitations and next steps

- **No injury information:** a team missing its best player is still rated at full strength.
- **The MVP model sees only box-score numbers,** not storylines or reputation, so its ladder can differ from the
  NBA's official one.
- **Playoff series already played aren't locked in yet,** and ties in the standings use a coin flip, not the NBA's
  tiebreaker rules.
- **Planned:** comparing picks against real betting odds, storing each day's predictions in a database, and
  continuous integration (tests on every push).

See the "Honest limitations" section of [GUIDE.md](GUIDE.md) for more.
