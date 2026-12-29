/** India has no daylight saving, so the zone is a fixed offset. */
const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;

/** The date (YYYY-MM-DD) in Asia/Kolkata when it is Monday there, else null. */
export function mondayInIndia(now: Date): string | null {
  const india = new Date(now.getTime() + IST_OFFSET_MS);
  return india.getUTCDay() === 1 ? india.toISOString().slice(0, 10) : null;
}
