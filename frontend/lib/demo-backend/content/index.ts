// Every written analysis, by application id. Each file is one candidate.
// Together they cover the five job levels and the four overall phrases.
import type { VHintNarrative } from "./types";
import { ANAYA_TRAINEE } from "./anaya-trainee";
import { FARHAN_HEAD_ENGINEERING } from "./farhan-head-engineering";
import { JANE_BACKEND } from "./jane-backend";
import { JOHN_PLATFORM } from "./john-platform";
import { KIRAN_BACKEND } from "./kiran-backend";
import { MEENA_DATA } from "./meena-data";
import { OMAR_FRONTEND } from "./omar-frontend";
import { RADHIKA_CFO } from "./radhika-cfo";

export const NARRATIVES: Record<string, VHintNarrative> = Object.fromEntries(
  [ANAYA_TRAINEE, MEENA_DATA, OMAR_FRONTEND, JANE_BACKEND, JOHN_PLATFORM, KIRAN_BACKEND, FARHAN_HEAD_ENGINEERING, RADHIKA_CFO].map((item) => [
    item.applicationId,
    item,
  ]),
);
