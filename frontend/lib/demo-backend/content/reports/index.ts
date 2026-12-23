// One dossier for each application in the demo that has a report.
import { PARAMETERS, type Grade, type Report } from "@/lib/demo-sim/types";
import type { Dossier, EarlierDossier, Letter } from "../types";
import { GRACE, HARSH, KIRAN, MANAV } from "./backend-mixed";
import { ANITA, FARID, JANE } from "./backend-strong";
import { NISHA, REKHA, TANYA_TALENT } from "./business";
import { LATA, MEENA } from "./data";
import { OMAR } from "./frontend";
import { FARHAN, RADHIKA } from "./leadership";
import { ANAYA, SURAJ, TANYA_OPS } from "./operations";
import { JOHN, PRANAV } from "./platform";

export const DOSSIERS: Record<string, Dossier> = {
  "app-anaya-trainee": ANAYA,
  "app-anita-backend": ANITA,
  "app-farhan-head-eng": FARHAN,
  "app-farid-backend": FARID,
  "app-grace-backend": GRACE,
  "app-harsh-backend": HARSH,
  "app-jane-backend": JANE,
  "app-john-platform": JOHN,
  "app-kiran-backend": KIRAN,
  "app-lata-data": LATA,
  "app-manav-backend": MANAV,
  "app-meena-data": MEENA,
  "app-nisha-qa": NISHA,
  "app-omar-frontend": OMAR,
  "app-pranav-devops": PRANAV,
  "app-radhika-cfo": RADHIKA,
  "app-rekha-accounts": REKHA,
  "app-tanya-ops": TANYA_OPS,
  "app-tanya-talent": TANYA_TALENT,
};

/** The applications whose assessment was taken before the paper of today. */
export const EARLIER: Record<string, EarlierDossier> = { "app-suraj-ops": SURAJ };

/** A dossier's letter as the sample data's grade. */
export const gradeOf = (letter: Letter): Grade => (({ H: "Very High", M: "High", P: "Medium", N: "Low", U: "Low" }) as const)[letter];

const firstSentence = (text: string) => text.match(/^.*?[.?!](?=\s|$)/)?.[0] ?? text;

/** The grades and short words the lists show for an application, from its dossier; null when it has none. */
export function reportOf(applicationId: string): Report | null {
  const dossier = DOSSIERS[applicationId] ?? EARLIER[applicationId];
  if (!dossier) return null;
  const { grades, narrative, job, functional, business, outcomes } = dossier;
  const parts = [[grades.job, job], [grades.functional, functional], [grades.business, business], [grades.outcomes, outcomes]] as const;
  return {
    overall: gradeOf(grades.overall),
    summary: narrative.split("\n\n")[0],
    parameters: Object.fromEntries(PARAMETERS.map((name, index) => [name, { grade: gradeOf(parts[index][0]), note: firstSentence(parts[index][1].remarks) }])) as Report["parameters"],
  };
}
