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

/** What each image was last given, so a slow older answer never replaces a newer one. */
const wanted = new WeakMap<HTMLImageElement, string>();

async function fill(image: HTMLImageElement, url: string): Promise<void> {
  wanted.set(image, url);
  const response = await fetch(url, { credentials: "include" });
  if (wanted.get(image) !== url) return;
  if (!response.ok) {
    image.dispatchEvent(new Event("error"));
    return;
  }
  const href = URL.createObjectURL(await response.blob());
  // The picture stays; the copy of its file does not outlive it.
  image.addEventListener("load", () => URL.revokeObjectURL(href), { once: true });
  image.src = href;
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
  // An image starts loading the moment it has its address, so the address is
  // caught as it is set: an API address is never given to the image at all.
  const set = Element.prototype.setAttribute;
  HTMLImageElement.prototype.setAttribute = function (this: HTMLImageElement, name: string, value: string) {
    const url = name.toLowerCase() === "src" ? apiUrl(value) : null;
    if (url) void fill(this, url);
    else set.call(this, name, value);
  };
  const src = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, "src")!;
  Object.defineProperty(HTMLImageElement.prototype, "src", {
    ...src,
    set(this: HTMLImageElement, value: string) {
      const url = apiUrl(value);
      if (url) void fill(this, url);
      else src.set!.call(this, value);
    },
  });
}
