// The /results page: every finished game. (It used to be the home page; the home page is
// now Upcoming & picks, see app/page.tsx.)
import ResultsTab from "@/components/ResultsTab";
import { PageIntro } from "@/components/Table";

export default function ResultsPage() {
  return (
    <>
      <PageIntro title="Results">Every finished game this season, newest first. The winner is in bold.</PageIntro>
      <ResultsTab />
    </>
  );
}
