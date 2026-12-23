// Some product pages offer a file as a plain link to the API (an invoice, a
// compliance document) or show an API image (a company logo). The browser
// fetches those itself, so the fetch wrapper never sees them. On the demo host
// a click on such a link is answered here and saved as a file, and such an
// image is given the demo's answer.
import { apiPath } from "./router";
import { isDemoRuntime } from "./runtime";

let installed = false;

function apiUrl(raw: string | null): string | null {
  if (!raw) return null;
  const url = new URL(raw, window.location.href);
  return url.origin === window.location.origin && apiPath(url.href) ? url.href : null;
}

function filename(response: Response, url: string): string {
  const header = response.headers.get("Content-Disposition") ?? "";
  const named = /filename="?([^";]+)"?/i.exec(header)?.[1];
  return named ?? new URL(url).pathname.split("/").pop() ?? "download";
}

async function save(url: string, newTab: boolean): Promise<void> {
  const response = await fetch(url, { credentials: "include" });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    window.alert(typeof body?.detail === "string" ? body.detail : "This file could not be opened in the demo.");
    return;
  }
  const blob = await response.blob();
  const href = URL.createObjectURL(blob);
  setTimeout(() => URL.revokeObjectURL(href), 60_000);
  // A link that opens the file in a new tab does so here too.
  if (newTab) {
    window.open(href, "_blank", "noopener");
    return;
  }
  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = filename(response, url);
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
}

async function fill(image: HTMLImageElement): Promise<void> {
  const url = apiUrl(image.getAttribute("src"));
  if (!url) return;
  image.removeAttribute("src");
  const response = await fetch(url, { credentials: "include" });
  if (response.ok) {
    const href = URL.createObjectURL(await response.blob());
    // The picture stays; the copy of its file does not outlive it.
    image.addEventListener("load", () => URL.revokeObjectURL(href), { once: true });
    image.src = href;
  }
  else image.dispatchEvent(new Event("error"));
}

export function installDemoLinks(): void {
  if (installed || !isDemoRuntime()) return;
  installed = true;
  document.addEventListener(
    "click",
    (event) => {
      const anchor = (event.target as Element | null)?.closest?.("a");
      const url = apiUrl(anchor?.getAttribute("href") ?? null);
      if (!url) return;
      event.preventDefault();
      void save(url, anchor?.target === "_blank");
    },
    true,
  );
  const scan = (root: ParentNode) => root.querySelectorAll?.("img[src]").forEach((image) => void fill(image as HTMLImageElement));
  scan(document);
  new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.type === "attributes" && change.target instanceof HTMLImageElement) void fill(change.target);
      change.addedNodes.forEach((node) => {
        if (node instanceof HTMLImageElement) void fill(node);
        else if (node instanceof Element) scan(node);
      });
    }
  }).observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ["src"] });
}
