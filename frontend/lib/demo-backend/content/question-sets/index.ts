// The paper each job's candidates sat, by job.
import type { Paper } from "../types";
import { ACCOUNTS } from "./accounts";
import { BACKEND } from "./backend";
import { CFO } from "./cfo";
import { DATA } from "./data";
import { DEVOPS } from "./devops";
import { FRONTEND } from "./frontend";
import { HEAD_ENGINEERING } from "./head-engineering";
import { OPS } from "./ops";
import { PLATFORM } from "./platform";
import { QA } from "./qa";
import { TALENT } from "./talent";
import { TRAINEE } from "./trainee";

export const PAPERS: Record<string, Paper> = {
  "job-accounts": ACCOUNTS,
  "job-backend": BACKEND,
  "job-cfo": CFO,
  "job-data": DATA,
  "job-devops": DEVOPS,
  "job-frontend": FRONTEND,
  "job-head-eng": HEAD_ENGINEERING,
  "job-ops": OPS,
  "job-platform": PLATFORM,
  "job-qa": QA,
  "job-talent": TALENT,
  "job-trainee": TRAINEE,
};
