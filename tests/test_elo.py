"""Checks for the two Elo improvements in model.py: margin of victory, and starting each
season from last season's ratings (data/elo_start.json). Runs on made-up games only."""
import json

import pandas as pd
import pytest

import model
from data import TEAMS, parse_games
from tests.fake_schedule import fake_schedule


def test_bigger_wins_move_ratings_more():
    by_1 = model.elo_change(1500, 1500, 101, 100)
    by_20 = model.elo_change(1500, 1500, 120, 100)
    assert 0 < by_1 < by_20                       # both are wins; the blowout counts more
    assert model.elo_change(1500, 1500, 100, 120) < 0   # a home loss costs points


def test_favorites_gain_less_from_the_same_win():
    # The same 15-point home win: the big favorite gains less than the underdog would.
    favorite = model.elo_change(1700, 1400, 115, 100)
    underdog = model.elo_change(1400, 1700, 115, 100)
    assert 0 < favorite < underdog


def test_regress_to_mean():
    start = model.regress_to_mean({team: 1700 for team in TEAMS} | {"BOS": 1300, "NYK": 1500})
    assert start["LAL"] == 1650   # 200 above average keeps 3/4: 150
    assert start["BOS"] == 1350   # 200 below keeps 3/4 too
    assert start["NYK"] == 1500   # average stays average


def test_replay_starts_from_the_given_ratings():
    games, _ = parse_games(fake_schedule())
    games = model.add_rest_days(games)
    start = {team: 1500 for team in TEAMS} | {"BOS": 1700}
    training, _ = model.replay_season(games, start)
    first = games[games["played"]].iloc[0]
    expected_gap = start[first["home"]] - start[first["away"]]
    assert training.iloc[0]["elo_diff"] == expected_gap     # opening night uses the start ratings
    # Without start ratings, everyone is level on opening night.
    plain, _ = model.replay_season(games)
    assert plain.iloc[0]["elo_diff"] == 0


def test_save_and_load_start_elo(tmp_path):
    path = tmp_path / "elo_start.json"
    assert model.load_start_elo("2026-27", path) is None          # no file yet: everyone at 1500

    last_season, _ = parse_games(fake_schedule())                  # stands in for 2025-26
    saved = model.save_start_elo("2026-27", last_season, path)
    assert saved["from_season"] == "2025-26"
    assert saved["games"] == 350

    loaded = model.load_start_elo("2026-27", path)
    assert set(loaded) == set(TEAMS)
    assert sum(loaded.values()) == pytest.approx(1500 * 30, abs=1)  # Elo is zero-sum: the average stays 1500
    assert model.load_start_elo("2027-28", path) is None           # made for another season: not used

    path.write_text(json.dumps({"season": "2026-27", "elo": {"BOS": 1600}}), encoding="utf-8")
    assert model.load_start_elo("2026-27", path) is None           # teams missing: not used
