// The home page ("/") is "Upcoming & picks": the app is about predicting the games still
// to come, so that's what opens first. (Results, the first tab of the Streamlit app, now
// lives at /results. The old /upcoming address sends you here: see next.config.ts.)
// The title and one-line description (PageIntro) are drawn here, outside the tab, so they
// show up instantly while the tab is still loading its data.
import { PageIntro } from "@/components/Table";
import UpcomingTab from "@/components/UpcomingTab";

export default function UpcomingPage() {
  return (
    <>
      <PageIntro title="Upcoming & picks">
        Every game left on the schedule, with each team&apos;s chance to win. The gold side of each bar is the
        model&apos;s pick.
      </PageIntro>
      <UpcomingTab />
    </>
  );
}
