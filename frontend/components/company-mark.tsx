/**
 * A company's mark: its uploaded logo, or its initials when it has none.
 *
 * One component for the public job page header and the Company Profile
 * preview, so the two always show the same thing. `logoUrl` is the server's
 * path relative to the API base (`company_logo.public_path`). Rendered with
 * `<img>`, which is also what keeps an SVG logo's scripts from running.
 */
import { API_BASE } from "@/lib/api";
import { cn } from "@/lib/utils";

export function companyInitials(name: string | null | undefined): string {
  return (name || "Vivekium")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

export function CompanyMark({
  name,
  logoUrl,
  className,
}: {
  name: string | null | undefined;
  logoUrl?: string | null;
  className?: string;
}) {
  const box = cn("h-14 w-14 shrink-0 rounded-xl", className);
  if (logoUrl) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- a private API route, not a static asset next/image can optimise
      <img
        src={`${API_BASE}${logoUrl}`}
        alt={name ? `${name} logo` : "Company logo"}
        className={cn(box, "border border-border bg-surface object-contain p-1")}
      />
    );
  }
  return (
    <div
      className={cn(
        box,
        "grid place-items-center bg-brand-600 text-base font-bold text-white shadow-brand"
      )}
      aria-hidden="true"
    >
      {companyInitials(name)}
    </div>
  );
}
