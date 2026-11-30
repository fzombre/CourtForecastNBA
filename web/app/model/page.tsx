// The /model page: the last tab, how the model works. (How often it's right: /accuracy.)
import ModelTab from "@/components/ModelTab";
import { PageIntro } from "@/components/Table";

export default function Page() {
  return (
    <>
      <PageIntro title="Model">How the model picks a winner, what it has learned, and how it rates every team.</PageIntro>
      <ModelTab />
    </>
  );
}
