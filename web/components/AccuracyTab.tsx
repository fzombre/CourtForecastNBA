"use client";

// The Accuracy tab: how often the model's game picks were right this season.
// Everything comes from /api/accuracy, which runs src/accuracy.py.
//
// Which prediction counts? The predictions change every day (each result moves the teams'
// ratings and retrains the model), so each game is judged by the last one before it: the
// pick shown on Upcoming & picks the morning of game day. The app never saved those picks;
// the API rebuilds them exactly by replaying the season (see the docstring of accuracy.py).
//
// From top to bottom:
//   1. The headline: share of picks that were right, next to two simple guesses that
//      need no model at all ("always the home team", "the team with the better record"),
//      so the number has something to be measured against.
//   2. "When it's sure, is it right?": picks grouped by the chance the model gave them.
//      A trustworthy model is right about as often as it says it will be.
//   3. "Week by week": the hit rate over the season.
//   4. "Every pick": the full log, day by day, filterable by right/wrong and by team.
//   5. "How it's checked": the rules above in plain words.
//   6. "Biggest misses": the wrong picks it was surest about, at the very bottom.

import { useMemo, useState } from "react";
import { useApi } from "./SettingsProvider";
import { Caption, Heading, Info, LoadingOrError } from "./Table";
import { Segmented, TeamPicker, Toolbar, type TeamOption } from "./Controls";
import GameDays from "./GameDays";
import Team, { TeamLogo } from "./Team";
import { CheckIcon, CrossIcon } from "./Icons";
import { pct, shortDate } from "@/lib/format";
import type { AccuracyReport, AccuracySummary, AccuracyWeek, ConfidenceBand, JudgedGame } from "@/lib/types";

/** How many wrong picks "Biggest misses" lists. */
const MISSES_SHOWN = 5;

/** The right/wrong filter of the "Every pick" list. */
const VERDICTS = ["All", "Right", "Wrong"] as const;
type Verdict = (typeof VERDICTS)[number]; // "All" | "Right" | "Wrong"

/**
 * How one percentage compares with another, in whole points, rounded the same way as the
 * labels next to the bars (so the sentence always matches the numbers on screen):
 *   (0.59, 0.52) -> "7 points better than",  (0.59, 0.65) -> "6 points worse than".
 */
function comparedWith(value: number, baseline: number): string {
  const gain = Math.round(value * 100) - Math.round(baseline * 100);
  if (gain === 0) return "the same as";
  const points = Math.abs(gain) === 1 ? "point" : "points";
  return gain > 0 ? `${gain} ${points} better than` : `${-gain} ${points} worse than`;
}

/** "Nov 20" -> the day before, "Nov 19", as "YYYY-MM-DD" text (for "plain Elo until ..."). */
function dayBefore(isoDate: string): string {
  const [year, month, day] = isoDate.split("-").map(Number);
  const date = new Date(year, month - 1, day - 1); // Date rolls "Dec 0" back to Nov 30 by itself
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

// ---------- Bars ----------

/**
 * One horizontal bar on a 0–100% scale, with its value at the tip. Bars start square at
 * the baseline (the left edge) and have a rounded end, per the chart style used across
 * the site. The emphasized bar (the model) is gold, the site's color for the model's
 * picks; the comparison guesses are muted.
 */
function HitRateBar({ label, value, emphasis }: { label: string; value: number; emphasis: boolean }) {
  return (
    <div className="grid grid-cols-[minmax(0,10rem)_1fr] items-center gap-4">
      <span className={`text-[15px] ${emphasis ? "font-semibold" : "text-muted"}`}>{label}</span>
      <span className="flex items-center gap-3">
        <span className="relative h-4 max-w-sm flex-1 rounded-r bg-track/50">
          <span
            className={`absolute inset-y-0 left-0 rounded-r ${emphasis ? "bg-pick" : "bg-muted/50"}`}
            style={{ width: `${value * 100}%` }}
          />
        </span>
        <span className={`w-10 text-right tabular-nums ${emphasis ? "font-semibold" : "text-muted"}`}>{pct(value)}</span>
      </span>
    </div>
  );
}

// ---------- 1. The headline ----------

function Headline({ summary }: { summary: AccuracySummary }) {
  const { accuracy, baselines } = summary;
  return (
    <section aria-labelledby="headline-heading" className="space-y-5">
      {/* The one framed strip on this page: the answer to "how often is it right?" */}
      <div className="flex flex-wrap items-center justify-between gap-x-12 gap-y-6 rounded-2xl border border-line bg-panel p-5 md:p-6">
        <div>
          <h2 id="headline-heading" className="text-sm text-muted">
            Picks that were right
          </h2>
          <p className="font-display text-7xl leading-none font-extrabold tracking-tight text-pick">{pct(accuracy)}</p>
          <p className="mt-2 text-[15px]">
            {summary.correct} of {summary.games} games
            <span className="text-muted">
              {" "}
              · {shortDate(summary.first_date)} – {shortDate(summary.last_date)}
            </span>
          </p>
        </div>
        {/* role="img" with a label: one sentence for screen readers instead of three loose
            bars. The same numbers are also written out in the paragraph below.
            basis-72: the bars want at least 18rem; when there isn't that much room beside
            the big number (phones), flex-wrap moves them onto their own line below it. */}
        <div
          role="img"
          aria-label={`The model ${pct(accuracy)}, the team with the better record ${pct(baselines.better_record)}, always the home team ${pct(baselines.always_home)}`}
          className="max-w-lg min-w-0 flex-1 basis-72 space-y-2.5"
        >
          <HitRateBar label="The model's pick" value={accuracy} emphasis />
          <HitRateBar label="Better record" value={baselines.better_record} emphasis={false} />
          <HitRateBar label="Always home team" value={baselines.always_home} emphasis={false} />
        </div>
      </div>

      <p className="max-w-prose text-[15px]">
        That&apos;s {comparedWith(accuracy, baselines.always_home)} always picking the home team, and{" "}
        {comparedWith(accuracy, baselines.better_record)} picking the team with the better record before each game.
        Those two guesses need no model at all, so they&apos;re the bar to clear.{" "}
        <span className="text-muted">
          {summary.model_since
            ? `Picks came from plain Elo ratings through ${shortDate(dayBefore(summary.model_since))}, and from the trained model since ${shortDate(summary.model_since)}, once ${summary.min_training_games} games had finished.`
            : `So far every pick came from plain Elo ratings: the trained model takes over once ${summary.min_training_games} games have finished.`}
        </span>
      </p>
    </section>
  );
}

// ---------- 2. When it's sure, is it right? ----------

/** "50–60%", and "80%+" for the last group (which runs to 100%). */
function bandLabel(band: ConfidenceBand): string {
  return band.high >= 1 ? `${Math.round(band.low * 100)}%+` : `${Math.round(band.low * 100)}–${pct(band.high)}`;
}

/**
 * One confidence group. The periwinkle bar is how often those picks were right; the thin
 * light tick is how often the model expected them to be (the average chance it gave).
 * Bar reaching the tick = the model's numbers can be taken at face value. Bar short of the
 * tick = it was too sure of itself; past the tick = too modest.
 */
function BandRow({ band }: { band: ConfidenceBand }) {
  const label = bandLabel(band);
  return (
    <li className="grid grid-cols-[4.5rem_minmax(0,1fr)] items-center gap-x-4 gap-y-1 py-2.5 sm:grid-cols-[4.5rem_minmax(0,22rem)_minmax(0,1fr)]">
      <span className="text-[15px] font-semibold tabular-nums">{label}</span>
      {band.actual !== null && band.expected !== null ? (
        <>
          <span aria-hidden className="relative h-3 rounded-r bg-track/50">
            <span className="absolute inset-y-0 left-0 rounded-r bg-metric" style={{ width: `${band.actual * 100}%` }} />
            {/* The expected tick: a little taller than the bar, so it shows on top of it. */}
            <span
              className="absolute -inset-y-1 w-0.5 -translate-x-1/2 rounded-full bg-fg"
              style={{ left: `${band.expected * 100}%` }}
            />
          </span>
          {/* Spelled out, so the chart is never the only way to read the numbers. On
              phones it drops under the bar (col-start-2). */}
          <span className="col-start-2 text-sm text-muted tabular-nums sm:col-start-auto">
            <span className="font-semibold text-fg">Right {pct(band.actual)}</span> · expected {pct(band.expected)} ·{" "}
            {band.games} {band.games === 1 ? "game" : "games"}
          </span>
        </>
      ) : (
        <span className="text-sm text-muted sm:col-span-2">No picks this sure yet.</span>
      )}
    </li>
  );
}

function CalibrationSection({ bands }: { bands: ConfidenceBand[] }) {
  return (
    <section aria-labelledby="sure-heading">
      <Heading id="sure-heading" className="mb-2">
        When it&apos;s sure, is it right?
      </Heading>
      <Caption>
        Picks grouped by the chance the model gave them. A model you can trust is right about as often as it says:
        its 60–70% picks should win about 65% of the time. A bar that stops short of its tick means the model was too
        sure of itself.
      </Caption>
      {/* The key for the two marks, so the colors and shapes are never the only clue. */}
      <ul className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
        <li className="flex items-center gap-2">
          <span aria-hidden className="inline-block h-2.5 w-5 rounded-sm bg-metric" />
          How often those picks were right
        </li>
        <li className="flex items-center gap-2">
          <span aria-hidden className="inline-block h-4 w-0.5 rounded-full bg-fg" />
          How often the model expected them to be
        </li>
      </ul>
      <ol aria-label="Accuracy by how sure the model was" className="max-w-3xl divide-y divide-line">
        {bands.map((band) => (
          <BandRow key={band.low} band={band} />
        ))}
      </ol>
    </section>
  );
}

// ---------- 3. Week by week ----------

/**
 * One week: the share of picks that were right, on a 0–100% scale, with a tick at 50%
 * (a coin flip) so a bad week stands out. The week the trained model took over gets a
 * small badge, because that's where you'd expect a change.
 */
function WeekRow({ week, modelStarted }: { week: AccuracyWeek; modelStarted: boolean }) {
  return (
    <li className="grid grid-cols-[minmax(0,7.5rem)_minmax(0,1fr)_2.75rem] items-center gap-x-3 py-2 sm:grid-cols-[9rem_minmax(0,22rem)_2.75rem_minmax(0,1fr)]">
      <span className="text-[15px]">
        <span className="text-muted">Week of </span>
        {shortDate(week.week_start)}
      </span>
      <span aria-hidden className="relative h-3 rounded-r bg-track/50">
        <span className="absolute inset-y-0 left-0 rounded-r bg-metric" style={{ width: `${week.accuracy * 100}%` }} />
        {/* The coin-flip line at 50%. */}
        <span className="absolute -inset-y-1 left-1/2 w-px bg-fg/60" />
      </span>
      <span className="text-right text-[15px] font-semibold tabular-nums">{pct(week.accuracy)}</span>
      <span className="col-start-2 text-sm text-muted tabular-nums sm:col-start-auto">
        {week.correct} of {week.games}
        {modelStarted && (
          <span className="ml-2 rounded-full border border-line-strong px-2 py-0.5 text-[12px] text-fg/90">
            Trained model starts
          </span>
        )}
      </span>
    </li>
  );
}

function WeeksSection({ summary }: { summary: AccuracySummary }) {
  // The week the trained model took over: the last week starting on or before that day.
  // ("YYYY-MM-DD" text sorts like the dates themselves, so <= compares dates.)
  const since = summary.model_since;
  const modelWeek = since ? summary.by_week.filter((w) => w.week_start <= since).at(-1)?.week_start : undefined;
  return (
    <section aria-labelledby="weeks-heading">
      <Heading id="weeks-heading" className="mb-2">
        Week by week
      </Heading>
      <Caption>
        Weeks start on Monday. The first weeks are the hardest: until teams have played a few games, the model has
        only last season&apos;s ratings to go on, and rosters change over the summer. The line marks 50%, a coin flip.
      </Caption>
      <ol aria-label="Accuracy week by week" className="max-w-3xl">
        {summary.by_week.map((week) => (
          <WeekRow key={week.week_start} week={week} modelStarted={week.week_start === modelWeek} />
        ))}
      </ol>
    </section>
  );
}

// ---------- One judged game (used by 4 and 6) ----------

/** The verdict badge: a check and "Right" in gold, or a cross and "Wrong" in red. The word
 *  is always there, so the color is never the only signal. */
function Verdict({ correct }: { correct: boolean }) {
  return (
    <span
      className={`inline-flex h-6 items-center gap-1 rounded-full px-2.5 text-[13px] font-semibold ${
        correct ? "bg-pick/12 text-pick" : "bg-live/12 text-live"
      }`}
    >
      {correct ? <CheckIcon size={14} /> : <CrossIcon size={14} />}
      {correct ? "Right" : "Wrong"}
    </span>
  );
}

/**
 * One finished game: the final score (winner in bold, like Results), then the pick the
 * model made that morning and whether it was right. Layout: .pickline in globals.css.
 */
function PickLine({ game }: { game: JudgedGame }) {
  // Bold for the winner, muted for the loser (every judged game has a winner).
  const side = (code: string) => (game.winner === code ? "font-semibold text-fg" : "text-muted");
  return (
    <div className="pickline">
      <span style={{ gridArea: "away" }} className={`flex justify-end text-right ${side(game.away)}`}>
        <Team code={game.away} name={game.away_name} compact logoAfter />
      </span>
      <span style={{ gridArea: "as" }} className={`text-right text-lg tabular-nums ${side(game.away)}`}>
        {game.away_score}
      </span>
      <span style={{ gridArea: "dash" }} aria-hidden className="text-center text-muted/60">
        –
      </span>
      <span style={{ gridArea: "hs" }} className={`text-lg tabular-nums ${side(game.home)}`}>
        {game.home_score}
      </span>
      <span style={{ gridArea: "home" }} className={`flex ${side(game.home)}`}>
        <Team code={game.home} name={game.home_name} compact />
      </span>
      {/* The pick: centered under the score on phones, its own column on wider screens. */}
      <span style={{ gridArea: "pick" }} className="flex items-center justify-center gap-3 text-sm md:justify-end">
        <span className="inline-flex items-center gap-1.5">
          <span className="text-muted">Picked</span>
          <TeamLogo code={game.pick} size={16} />
          <span className="font-medium">{game.pick}</span>
          <span className="text-muted tabular-nums">{pct(game.confidence)}</span>
        </span>
        <Verdict correct={game.correct} />
      </span>
    </div>
  );
}

// ---------- 6. Biggest misses (shown last) ----------

function MissesSection({ predictions }: { predictions: JudgedGame[] }) {
  // The wrong picks, surest first. filter() makes a new list, so sorting it leaves the
  // API's list (newest first, used by "Every pick") as it is.
  const misses = predictions
    .filter((g) => !g.correct)
    .sort((a, b) => b.confidence - a.confidence)
    .slice(0, MISSES_SHOWN);
  if (misses.length === 0) return null;

  return (
    <section aria-labelledby="misses-heading">
      <Heading id="misses-heading" className="mb-2">
        Biggest misses
      </Heading>
      <Caption>The wrong picks the model was surest about: this season&apos;s biggest upsets, by its numbers.</Caption>
      <ul>
        {misses.map((game) => (
          <li
            key={game.game_id}
            // The same row style as the game lists (GameDays): a divider drawn by ::after,
            // a hover band reaching a little past the column edges.
            className="relative -mx-3 rounded-lg px-3 py-3 transition-colors after:absolute after:inset-x-3 after:bottom-0 after:h-px after:bg-line last:after:hidden hover:bg-panel"
          >
            <p className="mb-1.5 text-sm text-muted">{shortDate(game.date)}</p>
            <PickLine game={game} />
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---------- 4. Every pick ----------

function LogSection({ predictions }: { predictions: JudgedGame[] }) {
  const [verdict, setVerdict] = useState<Verdict>("All");
  const [team, setTeam] = useState<string | null>(null); // a team code, or null = all teams

  // Every team that has a judged game, A to Z by name, for the picker. useMemo: only
  // rebuilt when the games change, not on every keystroke in the picker's search box.
  const teams = useMemo<TeamOption[]>(() => {
    const byCode = new Map<string, string>();
    for (const g of predictions) {
      byCode.set(g.home, g.home_name);
      byCode.set(g.away, g.away_name);
    }
    return [...byCode].map(([code, name]) => ({ code, name })).sort((a, b) => a.name.localeCompare(b.name));
  }, [predictions]);

  // The team filter first, so the count can say how that team's games went overall.
  const forTeam = team === null ? predictions : predictions.filter((g) => g.home === team || g.away === team);
  const right = forTeam.filter((g) => g.correct).length;
  const shown = verdict === "All" ? forTeam : forTeam.filter((g) => g.correct === (verdict === "Right"));
  const teamName = teams.find((t) => t.code === team)?.name;

  return (
    <section aria-labelledby="log-heading">
      <Heading id="log-heading" className="mb-2">
        Every pick
      </Heading>
      <Caption>
        Each finished game with the pick from that morning and the chance the model gave it. Pick a team to see how
        the model did on its games, whichever side it picked.
      </Caption>
      <Toolbar count={`${right} of ${forTeam.length} right (${forTeam.length ? pct(right / forTeam.length) : "–"})`}>
        <Segmented label="Show" value={verdict} options={VERDICTS} onChange={setVerdict} />
        <TeamPicker label="Team" teams={teams} value={team} onChange={setTeam} />
      </Toolbar>
      {/* key: changing a filter starts the list over from the newest days. */}
      <GameDays
        key={`${verdict}-${team ?? "all"}`}
        games={shown}
        gameKey={(g) => g.game_id}
        renderGame={(g) => <PickLine game={g} />}
        empty={<Info>No {verdict === "All" ? "" : `${verdict.toLowerCase()} `}picks to show{teamName ? ` for the ${teamName}` : ""}.</Info>}
      />
    </section>
  );
}

// ---------- 5. How it's checked ----------

function HowSection() {
  return (
    <section aria-labelledby="how-heading" className="max-w-prose space-y-3 text-[15px]">
      <Heading id="how-heading" className="mb-2">
        How it&apos;s checked
      </Heading>
      <p>
        <strong className="font-semibold">Which prediction counts.</strong> The predictions change every day. Each
        result moves the teams&apos; ratings and recent form, and the model learns from it, so a game in March gets a
        slightly different prediction nearly every day from October on. Each game is judged by the last one: the pick
        on Upcoming &amp; picks the morning of game day, made with everything known before tip-off.
      </p>
      <p>
        <strong className="font-semibold">Nothing had to be written down.</strong> A morning&apos;s predictions depend
        only on the games finished before that day, and the model always gives the same answer for the same games. So
        for every finished game, the app replays the season up to that morning, trains the model the way it was that
        day, and gets back exactly the prediction it showed.
      </p>
      <p className="text-muted">
        The replay uses the current version of the model. If the model is ever changed, this page shows how the new
        version would have done all season, not a frozen record of what an older version once said. Preseason games
        aren&apos;t judged (teams rest their stars). A 51% pick that loses counts as a full miss.
      </p>
    </section>
  );
}

// ---------- The tab ----------

export default function AccuracyTab() {
  const { data: report, error } = useApi<AccuracyReport>("/api/accuracy");

  if (!report) return <LoadingOrError error={error} what="the track record" />;
  const { summary, predictions } = report;
  if (!summary) {
    return <Info>No games have finished yet. The track record starts after the first night of the season.</Info>;
  }

  return (
    <div className="space-y-14">
      <Headline summary={summary} />
      <CalibrationSection bands={summary.by_confidence} />
      <WeeksSection summary={summary} />
      <LogSection predictions={predictions} />
      <HowSection />
      {/* Last on the page: the upsets are a fun extra, not part of the main answer. */}
      <MissesSection predictions={predictions} />
    </div>
  );
}
