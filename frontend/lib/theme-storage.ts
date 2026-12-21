// Shared by the provider (client) and the root layout (server), so it carries
// no "use client": a constant imported from a client module is not a value on
// the server.

export const THEME_STORAGE_KEY = "pickready-theme";

/**
 * Runs in <head> before first paint so a dark user never sees a light flash.
 * It only sets the class; the provider owns everything after hydration. With
 * nothing stored the page stays light, as it always has.
 */
export const THEME_INIT_SCRIPT = `try{var t=localStorage.getItem("${THEME_STORAGE_KEY}");if(t==="dark"||(t==="system"&&matchMedia("(prefers-color-scheme: dark)").matches))document.documentElement.classList.add("dark")}catch(e){}`;
