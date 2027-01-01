"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Building2,
  ChevronLeft,
  LogOut,
  Menu,
  type LucideIcon,
} from "lucide-react";

import { cn } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import { signInPath, withNext } from "@/lib/next-destination";
import { BrandLoader, Logo } from "@/components/brand";
import { MAIN_CONTENT_ID, SkipToContent } from "@/components/page-primitives";
import { WorkspaceContentBoundary } from "@/components/workspace-boundary";
import { WorkspaceSwitcher } from "@/components/workspace-switcher";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { WorkspaceSearch } from "@/components/workspace-search";
import { CreditChip } from "@/components/billing/credit-chip";

export interface NavItem {
  href: string;
  label: string;
  icon?: LucideIcon;
  exact?: boolean;
  /**
   * A count rendered beside the label, e.g. unread Updates. Omit or pass 0 to
   * render nothing: a badge showing zero is furniture, and the whole value of
   * a badge is that its presence means something.
   */
  badge?: number;
  /** The sidebar heading this item sits under. Consecutive items share one. */
  group?: string;
}

function isActive(pathname: string, item: NavItem) {
  return item.exact
    ? pathname === item.href
    : pathname === item.href || pathname.startsWith(item.href + "/");
}

/** The rail's tooltip, shown only while it is icons alone. */
function RailTip({
  label,
  show,
  children,
}: {
  label: string;
  show: boolean;
  children: React.ReactElement;
}) {
  if (!show) return children;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{children}</TooltipTrigger>
      <TooltipContent side="right" sideOffset={12}>
        {label}
      </TooltipContent>
    </Tooltip>
  );
}

/**
 * The active link's brand pill. It slides in from the link that was active
 * before it (`.vk-nav-pill` in globals.css); `lastTop` carries that link's
 * place from one pill to the next, and is null for the first.
 */
function ActivePill({ lastTop }: { lastTop: React.MutableRefObject<number | null> }) {
  const pill = React.useRef<HTMLSpanElement>(null);
  const arrived = React.useRef(false);
  // On every render, because collapsing the rail moves the links too.
  React.useLayoutEffect(() => {
    const top = pill.current?.parentElement?.offsetTop ?? 0;
    if (!arrived.current) {
      pill.current?.style.setProperty("--pill-from", `${(lastTop.current ?? top) - top}px`);
      arrived.current = true;
    }
    lastTop.current = top;
  });
  return (
    <span
      ref={pill}
      aria-hidden="true"
      className="vk-nav-pill absolute inset-0 rounded-lg bg-brand-600 shadow-brand"
    />
  );
}

/**
 * One navigation link, shared by the desktop rail and the mobile sheet.
 *
 * The active item sits on a solid brand pill that glides to it; every other
 * item is plain ink with a quiet hover. Nothing here is grey: an inactive item
 * differs from an active one by background and weight, never by a dimmed text
 * colour.
 */
function NavLink({
  item,
  active,
  lastTop,
  onNavigate,
  collapsed = false,
}: {
  item: NavItem;
  active: boolean;
  /** Where the sliding pill was; the rail and the sheet each have their own. */
  lastTop: React.MutableRefObject<number | null>;
  onNavigate?: () => void;
  /** Icon-only rendering for the collapsed rail (directive Part 1 section 9).
   * The label survives for assistive tech and as the hover tooltip. */
  collapsed?: boolean;
}) {
  const Icon = item.icon;
  return (
    <RailTip label={item.label} show={collapsed}>
      <Link
        href={item.href}
        onClick={onNavigate}
        aria-current={active ? "page" : undefined}
        className={cn(
          "group relative flex h-10 items-center gap-3 rounded-lg text-sm transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
          collapsed ? "justify-center px-0" : "px-3",
          active ? "font-semibold text-white" : "font-medium hover:bg-secondary"
        )}
      >
        {active ? <ActivePill lastTop={lastTop} /> : null}
        {Icon ? (
          <Icon
            className="relative h-[1.05rem] w-[1.05rem] shrink-0 transition-transform duration-150 group-hover:scale-110"
            aria-hidden="true"
          />
        ) : null}
        <span className={cn("relative truncate", collapsed && "sr-only")}>{item.label}</span>
        {item.badge ? (
          <span
            className={cn(
              "relative ml-auto shrink-0 rounded-full px-1.5 py-0.5 text-chip font-semibold leading-none",
              active ? "bg-white text-violet-900" : "bg-brand-600 text-white",
              // In the collapsed rail there is no label to sit beside, so the
              // count rides the icon rather than disappearing with the text.
              collapsed && "absolute right-1 top-1 ml-0",
            )}
          >
            {item.badge > 9 ? "9+" : item.badge}
            <span className="sr-only"> unread</span>
          </span>
        ) : null}
      </Link>
    </RailTip>
  );
}

/** Who is signed in, where, and the two ways out: another workspace, or sign out. */
function AccountBlock() {
  const { user, logout } = useAuth();
  return (
    <div className="space-y-2 p-3">
      {user ? (
        <div className="flex items-center gap-3 px-2 py-1.5">
          <span
            aria-hidden="true"
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-600 text-sm font-semibold text-white"
          >
            {(user.full_name || user.email || "?").slice(0, 1).toUpperCase()}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-body-sm font-semibold">
              {user.full_name || user.email}
            </p>
            <p className="truncate text-meta">{user.email}</p>
          </div>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Sign out"
            title="Sign out"
            onClick={() => void logout()}
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      ) : (
        <Button
          variant="outline"
          size="sm"
          className="w-full justify-start gap-2"
          onClick={() => void logout()}
        >
          <LogOut className="h-4 w-4" aria-hidden="true" /> Sign out
        </Button>
      )}
      {user ? <WorkspaceSwitcher /> : null}
    </div>
  );
}

/** The rail's links in their groups. A group heading is a plain label; in the
 * icon-only rail it becomes a rule, so the grouping still reads. */
function GroupedNav({
  nav,
  pathname,
  label,
  onNavigate,
  collapsed = false,
}: {
  nav: NavItem[];
  pathname: string;
  label: string;
  onNavigate?: () => void;
  collapsed?: boolean;
}) {
  const lastTop = React.useRef<number | null>(null);
  const groups: { name?: string; items: NavItem[] }[] = [];
  for (const item of nav) {
    const last = groups.at(-1);
    if (last && last.name === item.group) last.items.push(item);
    else groups.push({ name: item.group, items: [item] });
  }
  return (
    <nav
      className={cn("flex-1 overflow-y-auto overflow-x-hidden", collapsed ? "px-2 py-3" : "px-3 py-3")}
      aria-label={label}
    >
      {groups.map((group, index) => (
        <div key={`${group.name ?? "items"}-${index}`} className={cn(index > 0 && "mt-4")}>
          {group.name ? (
            collapsed ? (
              index > 0 ? <Separator className="mb-3" /> : null
            ) : (
              <p className="mb-1 px-3 text-meta font-semibold">{group.name}</p>
            )
          ) : null}
          <ul className="space-y-0.5">
            {group.items.map((item) => (
              <li key={item.href}>
                <NavLink
                  lastTop={lastTop}
                  item={item}
                  active={isActive(pathname, item)}
                  onNavigate={onNavigate}
                  collapsed={collapsed}
                />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/**
 * The signed-in application shell: Company Workspace, Candidate Portal and the
 * Provider Portal all render inside this.
 *
 * Layout is a fixed 264px rail on `md` and up, and a slide-over sheet below it,
 * so the shell is usable from 360px without the content ever scrolling
 * sideways. The rail holds the brand, the workspace, the grouped navigation
 * and the person; the header above the content holds the search (W-71).
 */
export function AppShell({
  title,
  nav,
  searchRecords = false,
  children,
}: {
  title: string;
  nav: NavItem[];
  /** Search jobs and candidates as well as pages (the company workspace). */
  searchRecords?: boolean;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();
  const [open, setOpen] = React.useState(false);

  // Expandable / collapsible desktop rail (directive Part 1 sections 9-10).
  // The choice persists per browser; it is a personal convenience, not a
  // customization system. Read inside an effect so server render and first
  // client paint agree (expanded), then the stored preference applies.
  const [collapsed, setCollapsed] = React.useState(false);
  React.useEffect(() => {
    try {
      setCollapsed(
        window.localStorage.getItem("pickready-sidebar-collapsed") === "1"
      );
    } catch {
      // Storage unavailable (private mode): stay expanded.
    }
  }, []);
  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem(
          "pickready-sidebar-collapsed",
          next ? "1" : "0"
        );
      } catch {
        // Non-persistent is fine; the toggle still works for the session.
      }
      return next;
    });
  };

  const toggleRef = React.useRef(toggleCollapsed);
  toggleRef.current = toggleCollapsed;
  React.useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "b") return;
      const target = event.target as HTMLElement | null;
      if (target?.closest?.("input, textarea, select, [contenteditable=true]")) return;
      event.preventDefault();
      toggleRef.current();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  React.useEffect(() => {
    if (!loading && !user) {
      // Remember where they were, so an emailed assessment link still opens the
      // assessment after signing in. `finish()` in the login flow only honours a
      // same-origin path, so this cannot be turned into an open redirect.
      const here =
        typeof window === "undefined"
          ? pathname
          : window.location.pathname + window.location.search;
      // A full load: sign-in is on the other host, which a client-side
      // navigation is refused (lib/cross-host-links.test.ts).
      window.location.replace(withNext(signInPath(pathname), here));
    }
  }, [loading, user, pathname]);

  // Close the mobile sheet whenever the route changes, otherwise it stays open
  // over the page the user just navigated to.
  React.useEffect(() => {
    setOpen(false);
  }, [pathname]);

  return (
    <div className="flex min-h-screen bg-canvas text-foreground">
      <SkipToContent />
      <TooltipProvider delayDuration={100}>
      <aside
        className={cn(
          "fixed bottom-[var(--demo-bar,0px)] left-0 top-0 z-[35] hidden shrink-0 flex-col border-r border-border bg-surface transition-[width] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none md:flex",
          collapsed ? "w-[72px]" : "w-[264px]"
        )}
      >
        {/* The fold control rides the rail's edge, level with the brand. */}
        <button
          type="button"
          aria-pressed={collapsed}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar (Ctrl+B)" : "Collapse sidebar (Ctrl+B)"}
          onClick={toggleCollapsed}
          className="absolute -right-3.5 top-7 z-10 grid h-7 w-7 place-items-center rounded-full border border-border bg-surface shadow-card transition-[background-color,color,transform] hover:scale-110 hover:bg-brand-600 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ChevronLeft
            className={cn("h-4 w-4 transition-transform duration-300", collapsed && "rotate-180")}
            aria-hidden="true"
          />
        </button>
        <div className={cn("overflow-hidden", collapsed ? "px-3 py-6" : "px-5 py-6")}>
          {collapsed ? (
            <div className="flex justify-center">
              <Logo variant="mark" height={30} href="/" />
            </div>
          ) : (
            <>
              <Logo variant="full" height={34} href="/" />
              <div
                className="mt-4 flex items-center gap-2.5"
                data-active-workspace={user?.workspace_name}
              >
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-secondary text-violet-700">
                  <Building2 className="h-4 w-4" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold leading-5">
                    {user?.workspace_name ?? title}
                  </p>
                  <p className="truncate text-meta">{title}</p>
                </div>
              </div>
            </>
          )}
        </div>
        <Separator />
        <GroupedNav
          nav={nav}
          pathname={pathname}
          label={title}
          collapsed={collapsed}
        />
        <Separator />
        {collapsed ? (
          <div className="flex justify-center p-2 pb-4">
            <RailTip label="Sign out" show>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Sign out"
                onClick={() => void logout()}
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </Button>
            </RailTip>
          </div>
        ) : (
          <AccountBlock />
        )}
      </aside>
      </TooltipProvider>

      <div
        className={cn(
          "flex min-w-0 flex-1 flex-col transition-[padding] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
          collapsed ? "md:pl-[72px]" : "md:pl-[264px]"
        )}
      >
        <header className="glass sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-border px-4 md:hidden">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="outline" size="icon" aria-label="Open menu">
                <Menu className="h-5 w-5" aria-hidden="true" />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="flex w-[280px] flex-col p-0">
              <SheetTitle className="sr-only">{title}</SheetTitle>
              <div className="px-5 py-6">
                <Logo variant="full" height={32} />
                <p className="mt-3 truncate text-sm font-semibold">
                  {user?.workspace_name ?? title}
                </p>
              </div>
              <Separator />
              <GroupedNav
                nav={nav}
                pathname={pathname}
                label={title}
                onNavigate={() => setOpen(false)}
              />
              <Separator />
              <AccountBlock />
            </SheetContent>
          </Sheet>
          <Logo variant="mark" height={32} href="/" />
          <span className="min-w-0 truncate text-sm font-semibold">
            {user?.workspace_name ?? title}
          </span>
          <Button
            variant="ghost"
            size="icon"
            className="ml-auto"
            aria-label="Sign out"
            onClick={() => void logout()}
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
          </Button>
        </header>
        {/* No search during an assessment: its own clock takes this place. */}
        {pathname.startsWith("/portal/assessments/") ? null : (
          <div className="sticky top-16 z-30 border-b border-border bg-canvas px-4 py-2.5 md:top-0 md:px-10 md:py-3">
            <div className="flex items-center gap-3">
              <div className="min-w-0 flex-1">
                <WorkspaceSearch nav={nav} searchRecords={searchRecords} />
              </div>
              {/* The company workspace's credit corner (final build document, section 11). */}
              {searchRecords ? <CreditChip /> : null}
            </div>
          </div>
        )}

        <main
          id={MAIN_CONTENT_ID}
          tabIndex={-1}
          className="mx-auto w-full max-w-[1400px] flex-1 px-6 py-6 outline-none md:px-10 md:py-8"
        >
          <WorkspaceContentBoundary user={user}>
            {loading && !user ? <BrandLoader /> : children}
          </WorkspaceContentBoundary>
        </main>
      </div>
    </div>
  );
}

/**
 * The one page title block. Every screen in every portal opens with this, so
 * the eye lands in the same place on every route. No label above the title
 * (owner 2026-12-21): the sidebar already says where you are. `description`
 * is a short line about the task, never how the feature is implemented.
 */
export function PageHeader({
  title,
  description,
  actions,
  className,
}: {
  title: string;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "mb-8 flex flex-wrap items-start justify-between gap-4 border-b border-border pb-6",
        className
      )}
    >
      <div className="min-w-0 flex-1">
        <h1 className="type-page-title text-balance">{title}</h1>
        {description ? (
          <p className="mt-2.5 text-pretty text-body">{description}</p>
        ) : null}
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  );
}
