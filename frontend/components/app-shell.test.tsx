// @vitest-environment jsdom
//
// The signed-in shell (W-71, W-72): grouped navigation, one clear active item,
// a header search, and page headers with no label above the title.
import { cleanup, render, screen, within } from "@testing-library/react";
import { Briefcase, FileText, Users } from "lucide-react";
import { afterEach, describe, expect, it, vi } from "vitest";

const place = vi.hoisted(() => ({ path: "/org/hiring-team", client: vi.fn() }));
vi.mock("next/navigation", () => ({
  usePathname: () => place.path,
  useRouter: () => ({ replace: place.client, push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));
const session = vi.hoisted(() => ({
  user: { full_name: "Asha Rao", email: "asha@acme.example", workspace_name: "Acme" } as object | null,
  loading: false,
}));
vi.mock("@/lib/auth-context", () => ({
  useAuth: () => ({ ...session, logout: vi.fn(), hasCapability: () => false, capabilities: [] }),
}));
vi.mock("@/components/workspace-switcher", () => ({ WorkspaceSwitcher: () => null }));
vi.mock("@/components/workspace-boundary", () => ({
  WorkspaceContentBoundary: ({ children }: { children: React.ReactNode }) => <>{children}</>,
}));
vi.mock("@/lib/api", () => ({ apiGet: vi.fn() }));

import { AppShell, PageHeader } from "./app-shell";

const NAV = [
  { href: "/org/profile", label: "Company Profile", icon: FileText, group: "Company" },
  { href: "/org/hiring-team", label: "Hiring Team", icon: Users, group: "Company" },
  { href: "/org/jobs", label: "Jobs", icon: Briefcase, group: "Hiring" },
];

afterEach(cleanup);

describe("AppShell", () => {
  it("prints each group once, marks one page current, and has a search field and no Ctrl K", () => {
    render(
      <AppShell title="Company Workspace" nav={NAV} searchRecords>
        <p>content</p>
      </AppShell>
    );
    const rail = screen.getAllByRole("navigation", { name: "Company Workspace" })[0];
    expect(within(rail).getAllByText("Company")).toHaveLength(1);
    expect(within(rail).getByText("Hiring")).toBeTruthy();
    const current = within(rail).getAllByRole("link").filter((link) => link.getAttribute("aria-current") === "page");
    expect(current.map((link) => link.textContent)).toEqual(["Hiring Team"]);
    expect(screen.getByRole("combobox", { name: "Search pages, jobs and candidates" })).toBeTruthy();
    expect(screen.queryByText(/Ctrl K|Search pages$/)).toBeNull();
    expect(screen.getByText("asha@acme.example")).toBeTruthy();
  });
});

describe("AppShell on an assessment", () => {
  it("leaves the place of the search to the assessment's own clock", () => {
    place.path = "/portal/assessments/app-1";
    render(<AppShell title="Candidate Portal" nav={NAV}><p>content</p></AppShell>);
    expect(screen.getByText("content")).toBeTruthy();
    expect(screen.queryByRole("combobox")).toBeNull();
    place.path = "/org/hiring-team";
  });
});

describe("AppShell while the session is checked", () => {
  it("shows the brand loader in place of the page", () => {
    const signedIn = { ...session };
    Object.assign(session, { user: null, loading: true });
    render(<AppShell title="Company Workspace" nav={NAV}><p>content</p></AppShell>);
    expect(screen.getByRole("status", { name: "Loading" }).querySelector(".vk-loader-mark")).toBeTruthy();
    expect(screen.queryByText("content")).toBeNull();
    Object.assign(session, signedIn);
  });
});

describe("AppShell without a session", () => {
  it.each([
    ["/org/jobs", "/company/login?next=%2Forg%2Fjobs"],
    ["/portal/updates", "/login?next=%2Fportal%2Fupdates"],
    ["/bd/customers", "/login?next=%2Fbd%2Fcustomers"],
  ])("sends %s to the sign-in page of that account with a full load, and back after it", (path, expected) => {
    const signedIn = { ...session };
    const real = window.location;
    const replace = vi.fn();
    place.path = path;
    Object.defineProperty(window, "location", { configurable: true, value: { pathname: path, search: "", replace } });
    Object.assign(session, { user: null, loading: false });
    render(<AppShell title="Workspace" nav={NAV}><p>content</p></AppShell>);
    expect(replace).toHaveBeenCalledWith(expected);
    expect(place.client).not.toHaveBeenCalled();
    Object.defineProperty(window, "location", { configurable: true, value: real });
    Object.assign(session, signedIn);
    place.path = "/org/hiring-team";
  });
});

describe("PageHeader", () => {
  it("renders the title alone, with nothing above it", () => {
    const { container } = render(<PageHeader title="Company Profile" description="What the company does" />);
    const heading = screen.getByRole("heading", { level: 1, name: "Company Profile" });
    expect(heading.previousElementSibling).toBeNull();
    expect(container.querySelector(".type-eyebrow")).toBeNull();
  });
});
