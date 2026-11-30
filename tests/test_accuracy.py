"""Checks for the Accuracy tab (src/accuracy.py).

The most important check is the first one: the replayed "morning of game day"
prediction must be exactly what the app itself showed that morning. We test that by
turning the clock back: mark a day's games (and everything after) as not played yet,
run the app's real forecast on that, and compare its predictions with the replay's.
Uses the made-up schedule from fake_schedule.py: 5 games a day, 70 days played. Counting
opening night as day 0, the morning of day 60 is the first with 300 finished games
(days 0-59), so the trained model makes the picks from day 60 on and plain Elo before.
"""
import datetime as dt

import numpy as np
import pandas as pd
import pytest

import accuracy
import model
from data import parse_games
from forecast import build_forecast
from tests.fake_schedule import fake_schedule

FIRST_DAY = dt.date(2026, 10, 20)  # the made-up season's opening night


@pytest.fixture(scope="module")
def games():
    table, _ = parse_games(fake_schedule())
    return table


@pytest.fixture(scope="module")
def predictions(games):
    return accuracy.pregame_predictions(games)


def as_of_morning(games, day):
    """The games table the app saw on the morning of `day`: that day and later not played yet."""
    earlier = games.copy()
    later = earlier["date"] >= day
    earlier.loc[later, "played"] = False
    earlier.loc[later, "status"] = 1
    earlier.loc[later, "winner"] = None
    return earlier


@pytest.mark.parametrize("day_number", [3, 30, 59, 60, 69])  # plain Elo (3, 30, 59), then the model (60, 69)
def test_replay_matches_what_the_app_said_that_morning(games, predictions, day_number):
    day = FIRST_DAY + dt.timedelta(days=day_number)
    that_morning = build_forecast(as_of_morning(games, day), n_sims=10, seed=0)["upcoming"]
    said = that_morning.set_index("game_id")["home_win_prob"]

    replayed = predictions[predictions["date"] == day].set_index("game_id")["home_win_prob"]
    assert len(replayed) == 5
    assert np.allclose(replayed, said.loc[replayed.index], atol=1e-12)


def test_replay_matches_with_start_ratings_too(games):
    # Opening-night ratings from "last season" (here: made-up, BOS strong, WAS weak): the
    # replay must start from them exactly as the app's forecast does.
    start = {team: 1500.0 for team in model.TEAMS} | {"BOS": 1650.0, "WAS": 1350.0}
    replayed = accuracy.pregame_predictions(games, start_elo=start)
    for day_number in (0, 60):   # opening night (plain Elo) and the first trained-model day
        day = FIRST_DAY + dt.timedelta(days=day_number)
        that_morning = build_forecast(as_of_morning(games, day), n_sims=10, seed=0, start_elo=start)["upcoming"]
        said = that_morning.set_index("game_id")["home_win_prob"]
        mine = replayed[replayed["date"] == day].set_index("game_id")["home_win_prob"]
        assert np.allclose(mine, said.loc[mine.index], atol=1e-12)


def test_elo_until_enough_games_then_the_model(predictions):
    # The morning of day 60 knows days 0-59: 60 days x 5 games = 300 = MIN_TRAINING_GAMES.
    first_model_day = predictions.loc[predictions["method"] == "model", "date"].min()
    assert first_model_day == FIRST_DAY + dt.timedelta(days=60)
    assert (predictions["date"] < first_model_day).sum() == model.MIN_TRAINING_GAMES
    assert (predictions.loc[predictions["date"] < first_model_day, "method"] == "elo").all()
    assert (predictions.loc[predictions["date"] >= first_model_day, "method"] == "model").all()


def test_picks_confidence_and_correct(predictions):
    assert len(predictions) == 350                       # every finished game, judged once
    home_picked = predictions["pick"] == predictions["home"]
    assert (home_picked == (predictions["home_win_prob"] >= 0.5)).all()
    assert predictions["confidence"].between(0.5, 1).all()
    assert (predictions["correct"] == (predictions["pick"] == predictions["winner"])).all()
    # The first night, every team is at 1500, so the home edge alone decides: home picked.
    assert home_picked[predictions["date"] == FIRST_DAY].all()


def test_summary_adds_up(predictions):
    summary = accuracy.summarize(predictions)
    assert summary["games"] == 350
    assert summary["correct"] == predictions["correct"].sum()
    assert summary["accuracy"] == pytest.approx(summary["correct"] / 350)
    assert sum(band["games"] for band in summary["by_confidence"]) == 350   # every game in exactly one group
    assert sum(week["games"] for week in summary["by_week"]) == 350
    assert summary["by_week"][0]["week_start"] == "2026-10-19"              # the Monday before opening night
    assert summary["first_date"] == "2026-10-20"
    assert summary["model_since"] is not None


def test_summary_of_nothing_is_none():
    assert accuracy.summarize(pd.DataFrame(columns=accuracy.COLUMNS)) is None


def test_better_record_picks():
    # Four games in order. Each line's comment gives both records *before* that game
    # and the pick; a team that hasn't played yet counts as .500.
    table = pd.DataFrame([
        {"home": "A", "away": "B", "winner": "A"},   # A 0-0, B 0-0: a tie goes to the home team, A
        {"home": "C", "away": "A", "winner": "C"},   # C 0-0 (.500), A 1-0: A
        {"home": "B", "away": "C", "winner": "C"},   # B 0-1, C 1-0: C
        {"home": "A", "away": "C", "winner": "A"},   # A 1-1 (.500), C 2-0: C
    ])
    assert accuracy.better_record_picks(table) == ["A", "A", "C", "C"]


def test_week_start():
    assert accuracy.week_start(dt.date(2026, 11, 26)) == dt.date(2026, 11, 23)   # Thursday -> Monday
    assert accuracy.week_start(dt.date(2026, 11, 23)) == dt.date(2026, 11, 23)   # a Monday stays
    assert accuracy.week_start(dt.date(2026, 11, 29)) == dt.date(2026, 11, 23)   # Sunday -> the Monday before
