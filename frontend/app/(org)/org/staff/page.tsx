import { redirect } from "next/navigation";

/** The old address of the Hiring Team page (W-72), kept for bookmarks and emails. */
export default function StaffRedirect() {
  redirect("/org/hiring-team");
}
