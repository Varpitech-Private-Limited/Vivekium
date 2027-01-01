/**
 * Which cookies count as "this browser still has a session".
 *
 * Both `pr_access` and `pr_session` are browser-session cookies at path "/",
 * named with the `__Host-` prefix over https (V-51).
 * The refresh cookie stays scoped to /api/v1/auth. Presence grants nothing:
 * the page calls /auth/me, which checks the signed JWT and server-side idle
 * deadline. An expired access JWT can refresh while the browser stays open.
 */
export const SESSION_COOKIES = ["__Host-pr_access", "__Host-pr_session", "pr_access", "pr_session"] as const;
