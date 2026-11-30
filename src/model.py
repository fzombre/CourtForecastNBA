"""Step 2: the machine-learning model that gives each game a win probability.

How it works, in plain words:

1. We walk through every finished game in date order, like replaying the season.
   Before each game we write down what we knew about both teams *at that moment*:
     - Elo rating: a single "how strong is this team" number (explained below)
     - Recent margin: average points won or lost by over the last 10 games
     - Rest: days since the team's previous game (tired teams lose more)
   Then we write down who actually won, and update the teams' numbers.

2. That gives us a table of (what we knew before the game, who won).
   A logistic regression learns from it how much each of those numbers matters.
   Logistic regression is a simple ML model that outputs a probability (0 to 1).

3. For a future game we fill in today's numbers for both teams and ask the model
   for the probability that the home team wins.

Elo in one paragraph: 1500 is an average team. After each game the winner takes
points from the loser. Beating a strong team earns more than beating a weak one,
because the win was less expected, and winning big earns more than squeaking by.
Over time, good teams float up and bad teams sink. Chess has used this idea since
the 1960s.

Where the season starts: not at 1500 for everyone. A team that was great last spring
is probably still good in October, so each team starts from its final rating of last
season, pulled a quarter of the way back toward 1500 (rosters change over the summer,
and teams drift toward average). Those 30 starting numbers are saved once a year in
data/elo_start.json by scripts/build_elo_start.py; see load_start_elo. Tested on real
seasons, this one change took the early-season picks from 59% right to 67% (GUIDE.md).

Preseason games are left out: teams rest their stars, so the results say little.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from data import TEAMS

ELO_START = 1500      # an average team's rating (and everyone's, without last season's numbers)
ELO_K = 20            # how far ratings move after one game (before the margin-of-victory multiplier)
ELO_HOME_EDGE = 70    # home court is worth about this many Elo points
ELO_REGRESS = 0.25    # between seasons, each rating moves this share of the way back to 1500

# The opening-night ratings for the current season (see load_start_elo). It's in git, so
# the deployed site has it too: Vercel can't download last season from NBA.com.
ELO_START_FILE = Path(__file__).resolve().parent.parent / "data" / "elo_start.json"
FORM_GAMES = 10       # "recent margin" looks at this many past games
MAX_REST_DAYS = 3     # 3+ days of rest all count as "fully rested"
MIN_TRAINING_GAMES = 300  # below this (about the first 3-4 weeks), use plain Elo instead

FEATURES = ["elo_diff", "margin_diff", "rest_diff"]

# Stages whose results count when rating teams.
COUNTED_STAGES = ["Regular Season", "NBA Cup Final", "Play-In", "Playoffs"]


def elo_win_probability(elo_diff):
    """Classic Elo formula: chance that the home team wins, given (home Elo - away Elo)."""
    return 1 / (1 + 10 ** (-(elo_diff + ELO_HOME_EDGE) / 400))


def elo_change(home_elo, away_elo, home_score, away_score):
    """Points the home team gains from one finished game (negative: points it loses).

    The away team moves by the same amount the other way, so ratings always add up.

    Plain Elo: ELO_K x (result - expected). A 40% underdog that wins gains 20 x 0.6 = 12.

    Margin of victory (the version FiveThirtyEight used for its NBA Elo) scales that by:
        ln(margin + 1)                    a 20-point win moves ratings about twice as far
                                          as a 3-point win (ln 21 = 3.0 vs. ln 4 = 1.4)
      x 2.2 / (winner's edge x 0.001 + 2.2)
                                          ...but less when the winner was the big favorite.
    The second part matters: favorites win big more often, so without it their ratings
    would keep inflating ("autocorrelation"). The winner's edge counts home court too.
    Tested on all 1,322 games of 2025-26 (everyone from 1500): 67.1% of winners picked
    with it, 65.6% without.
    """
    diff = home_elo - away_elo
    home_won = home_score > away_score
    expected = elo_win_probability(diff)
    winner_edge = (diff + ELO_HOME_EDGE) if home_won else -(diff + ELO_HOME_EDGE)
    multiplier = math.log(abs(home_score - away_score) + 1) * 2.2 / (winner_edge * 0.001 + 2.2)
    return ELO_K * multiplier * ((1 if home_won else 0) - expected)


def regress_to_mean(final_elo):
    """Last season's final ratings -> this season's opening-night ratings.

    Each team keeps three quarters of its distance from 1500 (ELO_REGRESS = 0.25):
    a 1650 team starts at 1612.5, a 1380 team at 1410.
    """
    return {team: ELO_START + (1 - ELO_REGRESS) * (final_elo[team] - ELO_START) for team in TEAMS}


def load_start_elo(season, path=None):
    """Opening-night ratings for `season` ("2026-27"), from data/elo_start.json.

    Returns {team: rating}, or None if there's no file or it was made for another
    season. None means everyone starts at 1500, the way the app worked before; so a
    new season without a fresh file still works, just less well in its first weeks.
    (scripts/update_data.py makes the file for a new season by itself.)
    """
    path = path or ELO_START_FILE
    try:
        saved = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):  # no file, or a broken one
        return None
    if saved.get("season") != season or set(saved.get("elo", {})) != set(TEAMS):
        return None
    return {team: float(rating) for team, rating in saved["elo"].items()}


def save_start_elo(season, last_season_games, path=None):
    """Replay last season's finished games and save this season's opening-night ratings.

    season: the season the ratings are for ("2026-27"); last_season_games: the games
    table of the season before (data.parse_games). Last season itself is replayed from
    1500, which is plenty: 82 games settle every team's rating. Returns the dict saved.
    """
    finished = add_rest_days(last_season_games)  # replay_season needs the rest columns
    _, final = replay_season(finished)
    saved = {
        "season": season,
        "from_season": f"{int(season[:4]) - 1}-{season[2:4]}",  # "2026-27" -> "2025-26"
        "regress": ELO_REGRESS,
        "games": int((finished["played"] & finished["stage"].isin(COUNTED_STAGES)).sum()),
        "elo": {team: round(rating, 1) for team, rating in
                regress_to_mean({t: final[t]["elo"] for t in TEAMS}).items()},
    }
    Path(path or ELO_START_FILE).write_text(json.dumps(saved, indent=1), encoding="utf-8")
    return saved


def add_rest_days(games):
    """Add home_rest and away_rest: days since each team's previous game (capped)."""
    games = games.copy()
    counted = games[games["stage"].isin(COUNTED_STAGES)]

    # One row per (game, team) so we can look at each team's games in order.
    long = pd.concat([
        counted[["game_id", "date", "home"]].rename(columns={"home": "team"}),
        counted[["game_id", "date", "away"]].rename(columns={"away": "team"}),
    ])
    long["date"] = pd.to_datetime(long["date"])
    long = long.sort_values("date")
    long["rest"] = long.groupby("team")["date"].diff().dt.days
    long["rest"] = long["rest"].fillna(MAX_REST_DAYS).clip(upper=MAX_REST_DAYS)
    rest = long.set_index(["game_id", "team"])["rest"]

    games["home_rest"] = [rest.get((g, t), MAX_REST_DAYS) for g, t in zip(games["game_id"], games["home"])]
    games["away_rest"] = [rest.get((g, t), MAX_REST_DAYS) for g, t in zip(games["game_id"], games["away"])]
    return games


def replay_season(games, start_elo=None):
    """Walk through finished games in order. Returns (training table, final team ratings).

    The training table has the features as they were *before* each game plus
    `home_win` (1 or 0). The ratings dict holds each team's Elo and recent
    margins as of today.

    start_elo: each team's rating on opening night (load_start_elo), or None to start
    everyone at 1500.
    """
    elo = dict(start_elo) if start_elo else {team: ELO_START for team in TEAMS}
    margins = {team: [] for team in TEAMS}  # list of point margins, newest last

    finished = games[games["played"] & games["stage"].isin(COUNTED_STAGES)]
    rows = []
    for game in finished.itertuples():
        # 1. Write down what we knew before tip-off.
        rows.append({
            "game_id": game.game_id,
            "elo_diff": elo[game.home] - elo[game.away],
            "margin_diff": recent_margin(margins[game.home]) - recent_margin(margins[game.away]),
            "rest_diff": game.home_rest - game.away_rest,
            "home_win": int(game.home_score > game.away_score),
        })

        # 2. Update Elo: the winner takes points from the loser (more for a bigger win).
        change = elo_change(elo[game.home], elo[game.away], game.home_score, game.away_score)
        elo[game.home] += change
        elo[game.away] -= change

        # 3. Remember the margin for "recent form".
        margin = game.home_score - game.away_score
        margins[game.home].append(margin)
        margins[game.away].append(-margin)

    ratings = {team: {"elo": elo[team], "margin": recent_margin(margins[team])} for team in TEAMS}
    return pd.DataFrame(rows, columns=["game_id"] + FEATURES + ["home_win"]), ratings


def recent_margin(margin_list):
    """Average margin over the last FORM_GAMES games (0 if the team hasn't played)."""
    recent = margin_list[-FORM_GAMES:]
    return sum(recent) / len(recent) if recent else 0.0


def train_model(training):
    """Fit a logistic regression. Returns None if there isn't enough data yet."""
    if len(training) < MIN_TRAINING_GAMES or training["home_win"].nunique() < 2:
        return None
    model = LogisticRegression()
    model.fit(training[FEATURES], training["home_win"])
    return model


def predict(model, features):
    """Home-win probability for each row of `features` (a DataFrame with FEATURES)."""
    if model is None:
        return elo_win_probability(features["elo_diff"]).to_numpy()
    return model.predict_proba(features[FEATURES])[:, 1]


def features_for_upcoming(games, ratings):
    """Today's features for games that haven't been played yet."""
    upcoming = games[~games["played"]].copy()
    upcoming["elo_diff"] = upcoming["home"].map(lambda t: ratings[t]["elo"]) - upcoming["away"].map(lambda t: ratings[t]["elo"])
    upcoming["margin_diff"] = upcoming["home"].map(lambda t: ratings[t]["margin"]) - upcoming["away"].map(lambda t: ratings[t]["margin"])
    upcoming["rest_diff"] = upcoming["home_rest"] - upcoming["away_rest"]
    return upcoming


def matchup_matrix(model, ratings):
    """30x30 table: matrix[i][j] = chance team i beats team j when i is at home.

    The playoff simulator uses this because playoff matchups aren't on the
    schedule yet. Rest is set to equal for both teams.
    """
    rows = []
    for home in TEAMS:
        for away in TEAMS:
            rows.append({
                "elo_diff": ratings[home]["elo"] - ratings[away]["elo"],
                "margin_diff": ratings[home]["margin"] - ratings[away]["margin"],
                "rest_diff": 0,
            })
    probs = predict(model, pd.DataFrame(rows))
    return probs.reshape(len(TEAMS), len(TEAMS))


def backtest_accuracy(training):
    """How often would the model have picked the winner? Train on the first 70%
    of games, then test on the last 30% (games it has never seen).

    A quick one-number test, shown on the Streamlit app's Model tab. The Next.js website
    uses the fuller accuracy.py instead, which judges every finished game by the pick the
    app made the morning of that game.
    """
    split = int(len(training) * 0.7)
    train, test = training.iloc[:split], training.iloc[split:]
    model = train_model(train)
    if model is None or len(test) == 0:
        return None
    picks = predict(model, test) > 0.5
    return {
        "model": float(np.mean(picks == test["home_win"])),
        "always_home": float(test["home_win"].mean()),
        "test_games": len(test),
    }
