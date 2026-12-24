/**
 * Indian public holidays on which no demo is offered (owner brief
 * 2026-12-24: "Block public holidays"). These are the 17 gazetted holidays of
 * Central Government offices, from the DoPT orders F.No. 12/2/2023-JCA of
 * 3 July 2025 (for 2026) and 16 July 2026 (for 2027). Add the next year when
 * DoPT publishes it: the test fails once the booking window passes the last
 * listed year.
 */
export const INDIAN_PUBLIC_HOLIDAYS: Readonly<Record<string, string>> = {
  // 2026
  "2026-01-26": "Republic Day",
  "2026-03-04": "Holi",
  "2026-03-21": "Id-ul-Fitr",
  "2026-03-26": "Ram Navami",
  "2026-03-31": "Mahavir Jayanti",
  "2026-04-03": "Good Friday",
  "2026-05-01": "Buddha Purnima",
  "2026-05-27": "Id-ul-Zuha (Bakrid)",
  "2026-06-26": "Muharram",
  "2026-08-15": "Independence Day",
  "2026-08-26": "Milad-un-Nabi",
  "2026-09-04": "Janmashtami",
  "2026-10-02": "Mahatma Gandhi's Birthday",
  "2026-10-20": "Dussehra",
  "2026-11-08": "Diwali",
  "2026-11-24": "Guru Nanak's Birthday",
  "2026-12-25": "Christmas Day",
  // 2027 (Independence Day and Milad-un-Nabi fall on the same day)
  "2027-01-26": "Republic Day",
  "2027-03-10": "Id-ul-Fitr",
  "2027-03-23": "Holi",
  "2027-03-26": "Good Friday",
  "2027-04-15": "Ram Navami",
  "2027-04-19": "Mahavir Jayanti",
  "2027-05-17": "Id-ul-Zuha (Bakrid)",
  "2027-05-20": "Buddha Purnima",
  "2027-06-16": "Muharram",
  "2027-08-15": "Independence Day and Milad-un-Nabi",
  "2027-08-25": "Janmashtami",
  "2027-10-02": "Mahatma Gandhi's Birthday",
  "2027-10-09": "Dussehra",
  "2027-10-29": "Diwali",
  "2027-11-14": "Guru Nanak's Birthday",
  "2027-12-25": "Christmas Day",
};

/** The last day the list covers. */
export const HOLIDAYS_LISTED_UNTIL = "2027-12-31";

/** Whether an IST day (YYYY-MM-DD) is a public holiday. */
export const isPublicHoliday = (day: string) => Object.hasOwn(INDIAN_PUBLIC_HOLIDAYS, day);
