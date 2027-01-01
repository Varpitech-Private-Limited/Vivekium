import { ReachPage } from "@/components/bd/reach-page";

// `app/layout.tsx` appends "| ReadyPick" through a template, so the title here
// is just the page name.
export const metadata = { title: "BD Reach" };

// BD Reach is the BD Portal index: it is where a rep starts their day.
// Where a lead came from is a column and a filter on this one page.
export default function BDReachPage() {
  return (
    <ReachPage
      title="BD Reach"
      description="Every company the team is working, however it was found, and how far each one has got."
    />
  );
}
