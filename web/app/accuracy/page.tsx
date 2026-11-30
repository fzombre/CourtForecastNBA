// The /accuracy page: how often the game picks were right this season.
import AccuracyTab from "@/components/AccuracyTab";
import { PageIntro } from "@/components/Table";

export default function Page() {
  return (
    <>
      <PageIntro title="Accuracy">
        How often the model&apos;s picks were right this season. Every finished game is judged by the pick shown on
        Upcoming &amp; picks the morning of the game.
      </PageIntro>
      <AccuracyTab />
    </>
  );
}
