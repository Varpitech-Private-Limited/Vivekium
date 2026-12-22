// Whether this page is the demo: the real product, answered by the demo
// backend in this browser instead of the server (docs/DEMO_COVERAGE.md).

/** The hosts that run the demo. `demo.localhost` is the laptop's. */
export const DEMO_HOSTS = ["demo.vivekium.com", "demo.localhost"];

export function isDemoHost(hostname: string): boolean {
  return DEMO_HOSTS.includes(hostname);
}

export function isDemoRuntime(): boolean {
  return typeof window !== "undefined" && isDemoHost(window.location.hostname);
}
