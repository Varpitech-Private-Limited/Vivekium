// Resume viewing and download (bug fixes 11 and 12, 2026-08-09).
//
// Resumes live in private storage, so the only way to read one is the
// authenticated profile endpoint. A viewer handed no `profileId` cannot ask for
// anything, which is what produced both "resumes cannot be viewed or
// downloaded" and the "profile reference is missing" panel on Word documents.
//
// The second half is the routing decision: a private object name carries no
// extension, so the recorded MIME type has to decide whether a document goes to
// the server-side DOCX renderer or to an iframe. Getting that wrong renders a
// blank frame, which reads to a recruiter as a broken resume.

import { describe, expect, it } from "vitest";

import {
  describeResumeUrl,
  kindFromMimeType,
  resumeTabUrl,
} from "./resume-viewer";

const DOCX =
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
// An `s3://` object reference. A browser cannot fetch one, which is the point:
// every read goes through the authenticated, tenant-scoped download endpoint.
const PRIVATE_OBJECT = "s3://readypick-staging-private/resumes/abc123";
const PROFILE_ID = "9f1c2e40-0000-4000-8000-00000000abcd";

describe("preview routing", () => {
  it("routes a Word MIME type to the server-side renderer", () => {
    expect(kindFromMimeType(DOCX)).toBe("word");
    expect(kindFromMimeType("application/msword")).toBe("word");
  });

  it("routes a PDF to the browser's own viewer", () => {
    expect(kindFromMimeType("application/pdf")).toBe("framable");
    expect(kindFromMimeType("application/pdf; charset=binary")).toBe("framable");
  });

  it("decides nothing when no MIME type was recorded", () => {
    // Null, not a guess: the filename is then the only signal there is.
    expect(kindFromMimeType(null)).toBeNull();
    expect(kindFromMimeType("")).toBeNull();
  });

  it("still trusts a real filename extension over the MIME type", () => {
    expect(describeResumeUrl("asha-rao.docx").kind).toBe("word");
    expect(describeResumeUrl("asha-rao.pdf").kind).toBe("framable");
  });
});

// ── The Resume Link column opens a TAB (vivekium feature 3, column 6) ────────
//
// The brief asks for a direct tap that opens the resume in a new tab, and the
// href has to be something a browser can navigate to on its own. The row no
// longer carries a storage URL at all, so the only inputs are the profile id
// and the two descriptive fields; everything this builds has to be the
// authorized proxy, never an object reference.
describe("resumeTabUrl", () => {
  it("sends a Word document to the server-side renderer", () => {
    // A tab handed raw DOCX bytes silently turns the tap into a download,
    // which is why the endpoint differs by format rather than by preference.
    expect(
      resumeTabUrl({ profileId: PROFILE_ID, resumeMimeType: DOCX })
    ).toContain(`/candidates/profiles/${PROFILE_ID}/resume-preview`);
  });

  it("sends a PDF to the streaming route the browser can render", () => {
    expect(
      resumeTabUrl({ profileId: PROFILE_ID, resumeMimeType: "application/pdf" })
    ).toContain(`/candidates/profiles/${PROFILE_ID}/resume-file`);
  });

  it("trusts a real filename extension over the recorded MIME type", () => {
    expect(
      resumeTabUrl({
        profileId: PROFILE_ID,
        resumeFileName: "asha-rao.docx",
        resumeMimeType: "application/pdf",
      })
    ).toContain("resume-preview");
  });

  it("never emits a storage reference", () => {
    const url = resumeTabUrl({
      profileId: PROFILE_ID,
      resumeFileName: "asha-rao.pdf",
    });
    expect(url).not.toContain("s3://");
    expect(url).not.toContain(PRIVATE_OBJECT);
    expect(url?.startsWith("/api/")).toBe(true);
  });

  it("carries no token in the address", () => {
    // The tab is authenticated by the session cookie through the same-origin
    // proxy; the address names the profile and nothing else.
    for (const resumeMimeType of ["application/pdf", DOCX]) {
      const url = resumeTabUrl({ profileId: PROFILE_ID, resumeMimeType });
      expect(url).not.toContain("?");
      expect(url).not.toMatch(/token/i);
    }
  });

  it("has nothing to open without a profile", () => {
    // The row that has no resume. The caller renders a disabled control
    // rather than an href that 404s.
    expect(resumeTabUrl({ profileId: null })).toBeNull();
    expect(resumeTabUrl({ profileId: undefined })).toBeNull();
  });
});
