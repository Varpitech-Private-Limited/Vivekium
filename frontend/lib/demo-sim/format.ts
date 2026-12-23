/** "19 Dec 2026" */
export const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

/** "19 Dec, 4:05 pm" */
export const moment = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** A readable handle built from ids: COMPANY-JOB, or COMPANY-JOB-CANDIDATE. A label; it authorises nothing. */
export const referenceCode = (...ids: string[]) =>
  ids
    .map((text) => {
      let hash = 7;
      for (const char of text) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
      const letters = "ABCDEFGHJKMNPQRSTVWXYZ23456789";
      return Array.from({ length: 4 }, (_, i) => letters[(hash >>> (i * 5)) % letters.length]).join("");
    })
    .join("-");
