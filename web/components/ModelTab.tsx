"use client";

// The Model tab: what the model learned and the Elo power ratings.
// Everything here comes from /api/overview, which SettingsProvider has already loaded,
// so this tab makes no request of its own.
//
// (How often the picks were right used to be measured here, on the last 30% of finished
// games. It has its own tab now, Accuracy, which judges every game by the pick the app
// made that morning; see src/accuracy.py. This tab links there instead.)

import Link from "next/link";
import { useSettings } from "./SettingsProvider";
import Table, { Caption, Heading, LoadingOrError, type Column } from "./Table";
import Team from "./Team";
import { signed } from "@/lib/format";
import type { Rating } from "@/lib/types";

/** Names for the model's weights, in the same order as model.FEATURES in Python. */
const FEATURE_LABELS = ["Elo gap", "Recent margin gap", "Rest days gap"];

/** An average team's Elo rating; above it means better than average. (Teams start the
 *  season near it, from last season's ratings pulled back toward it: see src/model.py.) */
const AVERAGE_ELO = 1500;

// ---------- Elo: a bar growing left or right from the average ----------

/**
 * A diverging bar for one team's Elo: right of the center line (gold) for better than
 * average, left of it (periwinkle) for worse. `scale` is the biggest distance from 1500
 * among all teams, so the best or worst team fills its half and the rest are in proportion.
 */
function EloBar({ elo, scale }: { elo: number; scale: number }) {
  const diff = elo - AVERAGE_ELO;
  const width = scale > 0 ? (Math.abs(diff) / scale) * 50 : 0; // percent of the whole bar
  const above = diff >= 0;
  return (
    <span aria-hidden className="relative block h-3 w-32 sm:w-44">
      {/* The center line: 1500, an average team. */}
      <span className="absolute inset-y-[-3px] left-1/2 w-px bg-muted" />
      <span
        className={`absolute inset-y-0 ${above ? "left-1/2 rounded-r bg-pick-deep" : "right-1/2 rounded-l bg-metric"}`}
        style={{ width: `${width}%` }}
      />
    </span>
  );
}

export default function ModelTab() {
  const { overview } = useSettings();
  const info = overview.data;
  if (!info) return <LoadingOrError error={overview.error} what="model details" />;

  const { weights, ratings } = info;
  // How far the farthest team is from average, for scaling the Elo bars.
  const eloScale = Math.max(0, ...ratings.map((r) => Math.abs(r.elo - AVERAGE_ELO)));

  const ratingColumns: Column<Rating>[] = [
    // Ratings arrive sorted best first, so the position is the rank.
    { header: "Rank", cell: (_r, index) => index + 1, numeric: true, className: "w-12 text-muted" },
    { header: "Team", cell: (r) => <Team code={r.team} name={r.name} compact /> },
    { header: "Conf", cell: (r) => r.conference, className: "text-muted" },
    { header: "Elo", cell: (r) => r.elo.toFixed(0), numeric: true },
    { header: "vs. average", cell: (r) => <EloBar elo={r.elo} scale={eloScale} /> },
    { header: "Avg margin, last 10", cell: (r) => signed(r.margin), numeric: true },
  ];

  return (
    <div className="space-y-14">
      <section aria-labelledby="how-heading" className="max-w-prose space-y-3 text-[15px]">
        <Heading id="how-heading" className="mb-2">
          How it picks
        </Heading>
        <p>
          Every game gets a chance to win from three numbers: the gap between the two teams&apos; Elo ratings, the gap
          in their average margin over the last 10 games, and the gap in days of rest. Until{" "}
          {info.min_training_games} games have finished, the chance comes from the Elo ratings alone. After that, a
          model trained on every finished game decides how much each number counts, and it learns again after every
          new result.
        </p>
        <p>
          {/* elo_start is null if there was no ratings file for this season (see model.load_start_elo). */}
          {info.elo_start
            ? `Elo ratings don't start from scratch: each team opened the season at its final ${info.elo_start.from_season} rating, pulled ${Math.round(info.elo_start.regress * 100)}% of the way back toward ${AVERAGE_ELO} (an average team), because rosters change over the summer. `
            : `This season every team started at ${AVERAGE_ELO} (an average team). `}
          After each game the winner takes rating points from the loser: more for an upset, and more for a big win
          than a close one.
        </p>
        <p>
          How often it&apos;s right, game by game:{" "}
          <Link href="/accuracy" className="font-medium text-pick underline-offset-4 hover:underline">
            see Accuracy
          </Link>
          .
        </p>
      </section>

      {/* weights is null early in the season, when the app uses plain Elo instead of the trained model. */}
      {weights && (
        <section aria-labelledby="weights-heading" className="max-w-md">
          <Heading id="weights-heading" className="mb-2">
            What the model learned
          </Heading>
          <Caption>A positive weight helps the home team. A bigger weight matters more per unit.</Caption>
          <Table
            columns={[
              { header: "Feature", cell: (i: number) => FEATURE_LABELS[i] },
              { header: "Weight", cell: (i: number) => signed(weights[i], 4), numeric: true },
            ]}
            rows={weights.map((_, i) => i)} // one row per weight, identified by its position
            rowKey={(i) => String(i)}
            maxHeight="none"
            label="Model weights"
          />
        </section>
      )}

      <section aria-labelledby="ratings-heading">
        <Heading id="ratings-heading" className="mb-2">
          Power ratings
        </Heading>
        <Caption>
          Elo ratings: {AVERAGE_ELO} is an average team. Teams gain points for wins and lose them for losses. The
          bar shows how far above or below average each one is.
        </Caption>
        {/* The legend for the bar's two colors, so the colors are never the only clue. */}
        <ul className="mb-4 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
          <li className="flex items-center gap-2">
            <span aria-hidden className="inline-block h-2.5 w-5 rounded-sm bg-pick-deep" />
            Above average
          </li>
          <li className="flex items-center gap-2">
            <span aria-hidden className="inline-block h-2.5 w-5 rounded-sm bg-metric" />
            Below average
          </li>
        </ul>
        <Table columns={ratingColumns} rows={ratings} rowKey={(r) => r.team} label="Elo power ratings" />
      </section>
    </div>
  );
}
