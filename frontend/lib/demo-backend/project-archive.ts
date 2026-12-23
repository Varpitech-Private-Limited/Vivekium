// The product's rules for a submitted ZIP (services/projects/archive_safety.py)
// in the browser. A refusal says why; a file that is only not read is listed.
import { classify, isIgnored, LIMITS, readingOrder, SAYS } from "./project-files";
import { inflate, zipEntries, type ZipEntry } from "./unzip";

export interface Contents {
  files: { path: string; data: Uint8Array }[];
  skipped: { path: string; reason: string }[];
}

/** The archive failed a security check, in words for the person who sent it. */
export class ArchiveRejected extends Error {}

const refuse = (reason: string): never => {
  throw new ArchiveRejected(reason);
};

const TRAILER = 0x06054b50;
const LOCATOR = 0x07064b50;

/** Refuses an archive that could be read in more than one way, before it is listed. */
function checkDirectory(bytes: ArrayBuffer, most: number): void {
  const view = new DataView(bytes);
  const endings: number[] = [];
  let seen = false;
  for (let at = bytes.byteLength - 22; at >= 0 && at >= bytes.byteLength - 22 - 65_535; at -= 1) {
    if (view.getUint32(at, true) !== TRAILER) continue;
    seen = true;
    if (at + 22 + view.getUint16(at + 20, true) === bytes.byteLength) endings.push(at);
  }
  if (!seen) refuse(SAYS.not_a_zip);
  const [at] = endings;
  if (endings.length === 1) {
    const [count, size, offset] = [view.getUint16(at + 10, true), view.getUint32(at + 12, true), view.getUint32(at + 16, true)];
    if (count === 0xffff || size === 0xffffffff || offset === 0xffffffff || (at >= 20 && view.getUint32(at - 20, true) === LOCATOR)) {
      refuse("The archive is in the ZIP64 form, which is for very large files. Pack it again.");
    }
    if (offset + size === at) {
      if (size > most) refuse("The archive contains more entries than the processing limit.");
      return;
    }
  }
  refuse("The archive is damaged or is two archives in one. Pack the files again.");
}

const escapes = (name: string) => /[\u0000-\u001f]/.test(name) || /^([/~]|.:)/.test(name) || name.split("/").includes("..");

/** Every entry worth reading, most telling first. */
function inspect(entries: ZipEntry[], found: Contents): { path: string; entry: ZipEntry }[] {
  if (entries.some((entry) => entry.method !== 0 && entry.method !== 8)) refuse(SAYS.other_method);
  const named = entries.map((entry) => ({ path: entry.name.replace(/\\/g, "/"), entry }));
  if (new Set(named.map(({ path }) => path)).size !== named.length) refuse("The archive holds two files with the same name. Pack the files again.");
  if (named.some(({ path }) => escapes(path))) refuse("The archive contains an entry whose path escapes the archive.");
  const counted = named.filter(({ path }) => path && !isIgnored(path));
  if (counted.length > LIMITS.max_archive_entries) refuse(`The archive contains more entries than the processing limit (${LIMITS.max_archive_entries}).`);
  const kept = counted.filter(({ path, entry }) => {
    if (entry.link) refuse("The archive contains a symbolic link entry.");
    if (entry.encrypted) refuse("The archive contains an encrypted entry. Remove the password and upload it again.");
    const { reader, reason } = classify(path);
    if (!reader) {
      found.skipped.push({ path, reason: reason! });
      return false;
    }
    if (entry.size > 1024 * 1024 && entry.size > LIMITS.max_compression_ratio * Math.max(entry.packed, 1)) {
      refuse("The archive contains an entry with an implausible compression ratio.");
    }
    if (entry.size <= LIMITS.max_file_bytes) return true;
    found.skipped.push({ path, reason: SAYS.skip_too_large });
    return false;
  });
  if (kept.reduce((sum, { entry }) => sum + entry.size, 0) > LIMITS.max_extracted_bytes) refuse("The archive declares more content than the extraction limit.");
  return kept.sort((a, b) => readingOrder(a.path, b.path));
}

/** Open an archive, and the ZIPs inside it, under one budget for the whole project. */
export async function openArchive(bytes: ArrayBuffer, budget = { bytes: 0, files: 0 }, depth = 0): Promise<Contents> {
  if (depth > LIMITS.max_archive_depth) refuse("The archive nests other archives deeper than the processing limit.");
  checkDirectory(bytes, LIMITS.max_archive_entries * 4096);
  const found: Contents = { files: [], skipped: [] };
  for (const { path, entry } of inspect(zipEntries(bytes) ?? refuse(SAYS.not_a_zip), found)) {
    const data = (await inflate(bytes, entry, LIMITS.max_file_bytes)) ?? refuse("The archive contains an entry that could not be read safely.");
    budget.bytes += data.length;
    if (budget.bytes > LIMITS.max_extracted_bytes) refuse("The archive inflates past the total extraction limit.");
    if (classify(path).family === "archive") {
      const inner = await openArchive(data.slice().buffer as ArrayBuffer, budget, depth + 1);
      found.files.push(...inner.files.map((file) => ({ ...file, path: `${path}/${file.path}` })));
      found.skipped.push(...inner.skipped.map((file) => ({ ...file, path: `${path}/${file.path}` })));
      continue;
    }
    budget.files += 1;
    if (budget.files > LIMITS.max_archive_entries) refuse("The archive expands to more files than the processing limit.");
    found.files.push({ path, data });
  }
  return found;
}
