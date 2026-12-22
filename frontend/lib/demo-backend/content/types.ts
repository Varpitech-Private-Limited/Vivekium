// The written V-HINT Analysis of one sample candidate, in the structure of the
// V-HINT Analysis Developer Specification (sections 4 to 8 and 19) and written
// as a real analysis would be: detailed, specific to the person, words only.
// No score, percentage or rank anywhere. Paragraphs are separated by a blank
// line ("\n\n").

export type GradeWord = "Very High" | "High" | "Medium" | "Low";
export type JobLevel = "Entry Level" | "Junior" | "Managerial" | "Leadership" | "CXO";
export type Phrase = "Highly Matching" | "Matching" | "Partly Matching" | "Not Matching";
export type Recommendation = "Proceed" | "Proceed with focus areas" | "Hold" | "Do not proceed";

export interface NarrativeQa {
  question: string;
  /** The candidate's full answer, first person. */
  answer: string;
  /** V-HINT's reading of the answer: two to four sentences. */
  v_hint_remark: string;
}

export interface NarrativeSub {
  grade: GradeWord;
  /** At least 200 words, in paragraphs. */
  text: string;
}

export interface NarrativeOutcome {
  /** The outcome the job will be judged on, at most 30 words. */
  text: string;
  status: "Reached" | "Not clear" | "Not reached";
  /** What the candidate showed for it: at least 120 words. */
  description: string;
}

export interface NarrativeParameter {
  grade: GradeWord;
  /** At least 675 words. */
  summary: string;
  /** At least eight questions asked in the assessment, with the candidate's full answers. */
  qa: NarrativeQa[];
  /** Three to five plain questions for the next interview, each under about 20 words. */
  probes: string[];
}

export interface VHintNarrative {
  applicationId: string;
  job_level: JobLevel;
  phrase: Phrase;
  recommendation: Recommendation;
  /** At least 675 words. */
  overall: string;
  /** The sub-parameters to probe in the next round, by label, for every parameter below Very High. */
  focus: string[];
  /** Exactly three. */
  first_questions: string[];
  parameters: {
    /** Job-based requirements. */
    A: NarrativeParameter & {
      subs: {
        qualification: NarrativeSub;
        experience_years: NarrativeSub;
        responsibilities: NarrativeSub;
        must_have_skills: NarrativeSub & { evidence: { name: string; status: "Demonstrated" | "Partly shown" | "Not shown" }[] };
        nice_to_have_skills: NarrativeSub & { evidence: { name: string; status: "Demonstrated" | "Partly shown" | "Not shown" }[] };
        capabilities_at_grade: NarrativeSub;
      };
      /** One line: what this job level is expected to do, at most 30 words. */
      expected_at_grade: string;
    };
    /** Functional alignment. */
    B: NarrativeParameter & {
      subs: { function_knowledge: NarrativeSub; practices_process_fit: NarrativeSub; function_stakeholders: NarrativeSub };
    };
    /** Business match. */
    C: NarrativeParameter & {
      subs: { business_context: NarrativeSub; business_priorities: NarrativeSub; working_environment: NarrativeSub };
    };
    /** Performance outcomes: exactly five, no sub-parameters. */
    D: NarrativeParameter & { outcomes: NarrativeOutcome[] };
  };
  join: { grade: GradeWord; /** At least 675 words. */ paragraph: string };
  stay: { grade: GradeWord; /** At least 675 words. */ paragraph: string };
  /** Four to six questions for the next round about joining and staying. */
  next_round_questions: string[];
}
