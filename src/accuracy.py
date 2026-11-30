"""The Accuracy tab: how often the app's predictions turned out right this season.

The problem: the predictions keep changing
------------------------------------------
Every finished game changes the numbers. When the Pacers beat the 76ers, the Pacers'
Elo rating goes up (and the 76ers' goes down), their "recent margin" changes, and once
there are enough games the model retrains on the new result too. So the Pacers' chance
in their *next* game, against the Bulls, is a little different the day after. A game
played in March has had a different prediction almost every day since October.

So "was the prediction right?" needs one rule for *which* prediction counts. We use the
same rule as public forecasters (FiveThirtyEight and others): the last one before the
game. Concretely, each game is judged by the prediction the app showed on the morning
of game day, which is what "Upcoming & picks" said right before tip-off. It's the
prediction made with the most information, and every game gets one.

(The other possible rule, "freeze every prediction on one day and check them all later",
judges a March game by what the app thought in November, before it knew who was any good.
It also makes you wait months for an answer. The morning-of rule doesn't.)

Why nothing has to be written down
----------------------------------
The app never saves its predictions. It doesn't need to: the prediction for a game
only depends on games finished before that day, and the model is deterministic (same
games in, same numbers out). So we can replay the season and rebuild, for every
finished game, exactly the prediction the app made that morning:

  1. model.replay_season() already walks through the games in order and writes down
     each game's features (Elo gap, recent margin gap, rest gap) as they were *before*
     tip-off. A team plays at most once a day, so "before tip-off" is the same as "that
     morning".
  2. For each game day, train the model on the games finished before that day only, the
     way the app did that morning. Before MIN_TRAINING_GAMES games had finished, the app
     used plain Elo; the replay does the same (model.train_model returns None then).
  3. Ask that model for the game's home-win probability, and compare its pick with the
     real winner.

One caveat, said plainly on the website too: the replay uses today's code. If the model
itself is changed one day (new features, new settings), the whole track record is
recomputed with the new model, so it then shows how the *new* model would have done.
That's usually what you want to know, but it means this isn't a frozen log of
what an older version of the website once said.

Only games that count are judged: regular season, the NBA Cup final, the play-in and the
playoffs (model.COUNTED_STAGES). Preseason is left out, like everywhere else in the app.
"""
import datetime as dt

import numpy as np
import pandas as pd

import model

# The confidence groups for "when it's this sure, how often is it right?" (calibration).
# Confidence is the chance given to the team the model picked, so always 50% or more.
# Each group is [low, high): 0.5 <= confidence < 0.6 is the first one. The last group
# also takes 100% itself (it can't happen in practice, but no game should fall through).
CONFIDENCE_BANDS = [(0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 1.0)]

# The columns pregame_predictions() returns, in order (also used for an empty table).
COLUMNS = ["game_id", "date", "stage", "away", "away_name", "away_score", "home", "home_name", "home_score",
           "winner", "home_win_prob", "pick", "confidence", "correct", "method", "record_pick"]


def pregame_predictions(games, start_elo=None):
    """Every finished game with the prediction the app made the morning of game day.

    start_elo: the opening-night ratings the app used (model.load_start_elo), so the
    replay starts exactly where the app did. None = every team at 1500.

    Returns a DataFrame, oldest game first, one row per finished game, with:
      - the game itself: game_id, date, stage, both teams, the final score, the winner;
      - home_win_prob: the home team's chance to win, as the app gave it that morning;
      - pick and confidence: the team the app picked (home if home_win_prob >= 0.5,
        the same rule as forecast.py) and the chance it gave that team;
      - correct: True if the pick won;
      - method: "elo" while the app was still using plain Elo (fewer than
        MIN_TRAINING_GAMES finished games), "model" once the trained model took over;
      - record_pick: the team with the better record before the game (a baseline to
        compare with; see better_record_picks).
    """
    games = model.add_rest_days(games)  # the features need each team's rest days
    # The features as they were before each finished game, in the order they were played.
    training, _ = model.replay_season(games, start_elo)
    if training.empty:
        return pd.DataFrame(columns=COLUMNS)

    # Add the date, teams and score of each game (replay_season keeps only the numbers).
    info = games.set_index("game_id")[["date", "stage", "away", "away_name", "away_score",
                                       "home", "home_name", "home_score", "winner"]]
    table = training.join(info, on="game_id").reset_index(drop=True)

    home_win_prob = np.empty(len(table))
    method = np.empty(len(table), dtype=object)
    # groupby(...).indices: {game day: the row positions of that day's games}.
    for day, positions in table.groupby("date").indices.items():
        # What the app knew that morning: every game finished on an earlier day.
        known = table[table["date"] < day]
        trained = model.train_model(known)  # None while there are too few games: plain Elo
        home_win_prob[positions] = model.predict(trained, table.iloc[positions])
        method[positions] = "elo" if trained is None else "model"

    table["home_win_prob"] = home_win_prob
    table["method"] = method
    home_picked = table["home_win_prob"] >= 0.5
    table["pick"] = table["home"].where(home_picked, table["away"])
    table["confidence"] = table["home_win_prob"].where(home_picked, 1 - table["home_win_prob"])
    table["correct"] = table["pick"] == table["winner"]
    table["record_pick"] = better_record_picks(table)
    return table[COLUMNS]


def better_record_picks(table):
    """For each game (oldest first), the team with the better win % *before* that game.

    This is the "no model at all" guess most fans would make, so it's the fair thing to
    beat. Ties, including two teams that haven't played yet, go to the home team.
    Every counted game (regular season, Cup final, play-in, playoffs) adds to the record.
    """
    wins, played = {}, {}
    picks = []
    for game in table.itertuples():
        home_pct = wins.get(game.home, 0) / played[game.home] if played.get(game.home) else 0.5
        away_pct = wins.get(game.away, 0) / played[game.away] if played.get(game.away) else 0.5
        picks.append(game.away if away_pct > home_pct else game.home)
        # Then add this game to both records, for the games that come after it.
        for team in (game.home, game.away):
            played[team] = played.get(team, 0) + 1
        wins[game.winner] = wins.get(game.winner, 0) + 1
    return picks


def week_start(day):
    """The Monday of the week a date falls in, e.g. Thu Nov 26, 2026 -> Mon Nov 23, 2026."""
    return day - dt.timedelta(days=day.weekday())  # weekday(): Monday = 0 ... Sunday = 6


def summarize(predictions):
    """The numbers the Accuracy tab shows, from pregame_predictions().

    Returns None if no game has finished yet. Otherwise a dict with:
      - games, correct, accuracy: how many picks were right, overall;
      - baselines: what two no-model guesses would have scored on the same games
        ("always the home team" and "the team with the better record");
      - first_date / last_date: the range of game days judged;
      - model_since: the first day the trained model (not plain Elo) made the picks,
        or None while the app is still on plain Elo;
      - by_confidence: one entry per CONFIDENCE_BANDS group: how many picks fell in it,
        the average confidence the app gave them ("expected") and how often they were
        right ("actual"). A well-calibrated model is right about as often as it says:
        its 60-70% picks win roughly 65% of the time. expected/actual are None for an
        empty group;
      - by_week: picks and hits for each week (weeks start on Monday), oldest first.
    """
    if predictions.empty:
        return None

    correct = predictions["correct"]
    home_won = predictions["winner"] == predictions["home"]
    by_record = predictions["record_pick"] == predictions["winner"]
    model_days = predictions.loc[predictions["method"] == "model", "date"]

    bands = []
    for low, high in CONFIDENCE_BANDS:
        inside = (predictions["confidence"] >= low) & (
            (predictions["confidence"] < high) if high < 1 else (predictions["confidence"] <= high))
        group = predictions[inside]
        bands.append({
            "low": low,
            "high": high,
            "games": len(group),
            "expected": float(group["confidence"].mean()) if len(group) else None,
            "actual": float(group["correct"].mean()) if len(group) else None,
        })

    weeks = []
    for monday, group in predictions.groupby(predictions["date"].map(week_start)):
        weeks.append({
            "week_start": monday.isoformat(),  # "2026-11-23"
            "games": len(group),
            "correct": int(group["correct"].sum()),
            "accuracy": float(group["correct"].mean()),
        })

    return {
        "games": len(predictions),
        "correct": int(correct.sum()),
        "accuracy": float(correct.mean()),
        "baselines": {
            "always_home": float(home_won.mean()),
            "better_record": float(by_record.mean()),
        },
        "first_date": predictions["date"].min().isoformat(),
        "last_date": predictions["date"].max().isoformat(),
        "model_since": model_days.min().isoformat() if len(model_days) else None,
        "min_training_games": model.MIN_TRAINING_GAMES,
        "by_confidence": bands,
        "by_week": weeks,
    }
