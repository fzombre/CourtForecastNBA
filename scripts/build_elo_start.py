"""Makes data/elo_start.json: every team's Elo rating on opening night of this season.

Why: a team that was great last spring is probably still good in October. Instead of
starting every team at 1500 (average), the model starts each one from its final rating of
last season, pulled a quarter of the way back toward 1500 (model.ELO_REGRESS), because
rosters change over the summer. On real games that took the early-season picks from
59% right to 67%. See model.load_start_elo and GUIDE.md.

The file is in git, so the deployed site (which can't reach NBA.com) has it too.

You rarely need to run this yourself: scripts/update_data.py makes the file by itself
the first time it runs in a new season. To make it by hand, from the project folder:

    python scripts/build_elo_start.py             # for the current season
    python scripts/build_elo_start.py 2026-27     # for a given season (uses 2025-26's games)
"""
import argparse
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "src"))  # so we can import the app's own modules

import espn  # noqa: E402
import model  # noqa: E402
from data import current_season, download_schedule, parse_games  # noqa: E402


def previous_season(season):
    """"2026-27" -> "2025-26"."""
    first = int(season[:4]) - 1
    return f"{first}-{(first + 1) % 100:02d}"


def download_last_season(season):
    """The games of the season before `season`: NBA.com first, then ESPN.

    save=False: last season's schedule must not replace the saved copy of this season's.
    """
    last = previous_season(season)
    try:
        raw = download_schedule(last, save=False)
    except Exception as error:  # NBA.com blocked or down: ESPN has old seasons too
        print(f"NBA.com didn't answer ({type(error).__name__}), trying ESPN...")
        raw = espn.download_schedule(last)
    games, _ = parse_games(raw)
    return games


def build(season=None):
    """Download last season, replay it, save this season's starting ratings. Returns the saved dict."""
    season = season or current_season()
    games = download_last_season(season)
    # A season whose playoffs aren't finished would give ratings from the middle of it.
    unfinished = games[~games["played"] & games["stage"].isin(["Regular Season", "Play-In", "Playoffs"])]
    if len(unfinished):
        print(f"Warning: {len(unfinished)} games of {previous_season(season)} aren't finished yet; "
              "the ratings are as of the last finished game.")
    saved = model.save_start_elo(season, games)
    return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("season", nargs="?", help='the season to make ratings for, e.g. "2026-27" (default: this one)')
    saved = build(parser.parse_args().season)
    best = sorted(saved["elo"].items(), key=lambda item: item[1], reverse=True)
    print(f"Saved {model.ELO_START_FILE.relative_to(PROJECT).as_posix()}: {saved['season']} opening-night Elo, "
          f"from {saved['games']} games of {saved['from_season']}.")
    print("Top 3:", ", ".join(f"{team} {elo:.0f}" for team, elo in best[:3]),
          "| Bottom 3:", ", ".join(f"{team} {elo:.0f}" for team, elo in best[-3:]))


if __name__ == "__main__":
    main()
