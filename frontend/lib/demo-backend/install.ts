// On the demo host, every request the product makes to its API is answered in
// this browser. Nothing else changes: the pages, the shell and the components
// are the product's own. Other requests (the page's own scripts and images)
// go to this origin as usual, github.ts asks GitHub for a repository a visitor
// names, and the content security policy refuses any other origin.
import { apiPath } from "./router";
import { isDemoRuntime } from "./runtime";

/** Upload and media addresses the demo hands out instead of storage URLs. */
export const DEMO_BLOB_ORIGIN = "https://blob.demo.invalid";

let installed = false;

/** Whether this address is answered in the browser rather than sent. */
function answeredHere(url: URL): boolean {
  return url.origin === DEMO_BLOB_ORIGIN || (url.origin === window.location.origin && apiPath(url.href) !== null);
}

/** What the assessment page calls while an interview runs. */
const EXAM = /\/api\/v2\/(assessments\/|proctoring\/sessions\/)/;

const loadBackend = () => import("./backend");

/**
 * Starts the download of the demo's backend, the largest file a demo page
 * waits for, without waiting for the first request to ask for it. A failure
 * here is left to that request, which loads it again and reports it.
 */
export function preloadDemoBackend(): void {
  if (isDemoRuntime()) void loadBackend().catch(() => undefined);
}

async function answer(request: Request): Promise<Response> {
  // An assessment without a connection fails as it does in the product, so what
  // the page says and what the report records can be seen here too.
  if (navigator.onLine === false && EXAM.test(request.url)) throw new TypeError("Failed to fetch");
  if (new URL(request.url).origin === DEMO_BLOB_ORIGIN) {
    const { handleBlob } = await import("./blobs");
    return handleBlob(request);
  }
  const { handle } = await loadBackend();
  return handle(request);
}

export function installDemoFetch(): void {
  if (installed || !isDemoRuntime()) return;
  installed = true;
  // An earlier version kept uploads here. They live in memory only (blobs.ts).
  if (typeof caches !== "undefined") void caches.delete("vivekium-demo-files");
  const original = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = new Request(input, init);
    return answeredHere(new URL(request.url)) ? answer(request) : original(input, init);
  };
  installDemoXhr();
}

/**
 * The same for XMLHttpRequest, which `lib/direct-upload.ts` uses for upload
 * progress. A request to a demo address is answered here, with the progress,
 * load and loadend events a real one fires; any other request is untouched.
 */
function installDemoXhr(): void {
  const Original = window.XMLHttpRequest;
  class DemoXhr extends Original {
    private demo: { method: string; url: string; headers: Headers } | null = null;
    private answered: Response | null = null;

    open(method: string, url: string | URL, async = true, username?: string | null, password?: string | null): void {
      const absolute = new URL(String(url), window.location.href);
      if (answeredHere(absolute)) {
        this.demo = { method: method.toUpperCase(), url: absolute.href, headers: new Headers() };
        return;
      }
      this.demo = null;
      super.open(method, url, async, username, password);
    }

    setRequestHeader(name: string, value: string): void {
      if (this.demo) this.demo.headers.set(name, value);
      else super.setRequestHeader(name, value);
    }

    getResponseHeader(name: string): string | null {
      return this.demo ? (this.answered?.headers.get(name) ?? null) : super.getResponseHeader(name);
    }

    getAllResponseHeaders(): string {
      if (!this.demo) return super.getAllResponseHeaders();
      return [...(this.answered?.headers.entries() ?? [])].map(([key, value]) => `${key}: ${value}\r\n`).join("");
    }

    send(body?: Document | XMLHttpRequestBodyInit | null): void {
      if (!this.demo) {
        super.send(body);
        return;
      }
      void this.respond(this.demo, body ?? null);
    }

    private async respond(demo: { method: string; url: string; headers: Headers }, body: unknown): Promise<void> {
      const set = (values: Record<string, unknown>) =>
        Object.entries(values).forEach(([key, value]) => Object.defineProperty(this, key, { value, configurable: true }));
      try {
        const sendsBody = demo.method !== "GET" && demo.method !== "HEAD";
        const response = await answer(
          new Request(demo.url, { method: demo.method, headers: demo.headers, body: sendsBody ? (body as BodyInit | null) : null }),
        );
        this.answered = response;
        const text = await response.text();
        const size = body instanceof Blob ? body.size : typeof body === "string" ? body.length : 0;
        this.upload.dispatchEvent(new ProgressEvent("progress", { lengthComputable: true, loaded: size, total: size }));
        let parsed: unknown = text;
        if (this.responseType === "json") {
          try {
            parsed = text ? JSON.parse(text) : null;
          } catch {
            parsed = null;
          }
        }
        set({ readyState: 4, status: response.status, statusText: response.statusText, responseText: text, response: parsed, responseURL: demo.url });
        this.dispatchEvent(new Event("readystatechange"));
        this.dispatchEvent(new ProgressEvent("load", { lengthComputable: true, loaded: text.length, total: text.length }));
      } catch (error) {
        console.error("[demo] upload failed", error);
        set({ readyState: 4, status: 0 });
        this.dispatchEvent(new Event("readystatechange"));
        this.dispatchEvent(new ProgressEvent("error"));
      }
      this.dispatchEvent(new ProgressEvent("loadend"));
    }
  }
  window.XMLHttpRequest = DemoXhr;
}
