"use client";

// The candidate's photo on My Profile (owner 2026-12-21). JPEG, PNG or WebP
// up to 2 MB, uploaded straight to private storage and checked by its bytes on
// arrival. The image is read back through the API, never from a public URL;
// the hiring team sees it on the candidate's details.

import * as React from "react";
import { ImageUp, Trash2, UserRound } from "lucide-react";

import { api, apiBaseFor, apiDelete } from "@/lib/api";
import { uploadDirect } from "@/lib/direct-upload";
import { apiErrorMessage } from "@/lib/validation-errors";
import { InlineError, Section } from "@/components/page-primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export const PHOTO_TYPES = ["image/jpeg", "image/png", "image/webp"];
export const PHOTO_MAX_BYTES = 2 * 1024 * 1024;

export function validatePhoto(file: File): string | null {
  if (!PHOTO_TYPES.includes(file.type)) return "Choose a JPEG, PNG or WebP image.";
  if (file.size === 0) return "The selected image is empty.";
  if (file.size > PHOTO_MAX_BYTES) return "Photos must be 2 MB or smaller.";
  return null;
}

export function CandidatePhotoCard() {
  // A version in the address makes the browser fetch the new image after a
  // change; the response itself is never cached.
  const [version, setVersion] = React.useState(() => Date.now());
  const [hasPhoto, setHasPhoto] = React.useState(true);
  const [busy, setBusy] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const upload = async (file: File) => {
    const invalid = validatePhoto(file);
    if (invalid) {
      setError(invalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      form.append("photo_upload_id", await uploadDirect("candidate-photo", file));
      await api("/portal/me/photo", { method: "PUT", formData: form });
      setHasPhoto(true);
      setVersion(Date.now());
    } catch (failure) {
      setError(apiErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiDelete("/portal/me/photo");
      setHasPhoto(false);
    } catch (failure) {
      setError(apiErrorMessage(failure));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Section
      title="Photo"
      description="Shown on your profile and to the hiring teams you apply to."
    >
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
        <div className="grid h-24 w-24 shrink-0 place-items-center overflow-hidden rounded-full border border-border bg-secondary">
          {hasPhoto ? (
            // eslint-disable-next-line @next/next/no-img-element -- an authenticated API response, not a static asset
            <img
              src={`${apiBaseFor("/portal/me/photo")}/portal/me/photo?v=${version}`}
              alt="Your photo"
              className="h-full w-full object-cover"
              onError={() => setHasPhoto(false)}
            />
          ) : (
            <UserRound className="h-10 w-10" aria-hidden="true" />
          )}
        </div>
        <div className="flex-1 space-y-2">
          <Label htmlFor="candidate-photo">
            {hasPhoto ? "Replace photo" : "Upload a photo"} (JPEG, PNG or WebP, up to 2 MB)
          </Label>
          <Input
            id="candidate-photo"
            type="file"
            accept={PHOTO_TYPES.join(",")}
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void upload(file);
              event.target.value = "";
            }}
          />
          {hasPhoto ? (
            <Button type="button" variant="outline" size="sm" disabled={busy} onClick={() => void remove()}>
              <Trash2 className="mr-2 h-4 w-4" aria-hidden="true" />
              Remove photo
            </Button>
          ) : (
            <p className="flex items-center gap-2 text-sm">
              <ImageUp className="h-4 w-4" aria-hidden="true" />
              No photo yet
            </p>
          )}
        </div>
      </div>
      {error ? <InlineError className="mt-4">{error}</InlineError> : null}
    </Section>
  );
}

/** The candidate's photo for the hiring team, or nothing when there is none.
 *  `GET /candidates/{id}/photo` answers 404 for no photo and for a candidate
 *  outside the caller's scope alike, and either way nothing is shown. */
export function CandidatePhoto({ candidateId, name }: { candidateId: string; name?: string | null }) {
  const [shown, setShown] = React.useState(true);
  if (!shown) return null;
  const path = `/candidates/${encodeURIComponent(candidateId)}/photo`;
  return (
    // eslint-disable-next-line @next/next/no-img-element -- an authenticated API response, not a static asset
    <img
      src={`${apiBaseFor(path)}${path}`}
      alt={name ? `Photo of ${name}` : "Candidate photo"}
      className="h-14 w-14 shrink-0 rounded-full border border-border object-cover"
      onError={() => setShown(false)}
    />
  );
}
