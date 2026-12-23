// Opening a ZIP in the browser, for the demo's own reading of a project or a
// Word resume. No package: the browser inflates. Stored and deflated entries
// only, which is also the product's rule. What to say about a file that does
// not open is the caller's.

export interface ZipEntry {
  name: string;
  size: number;
  packed: number;
  method: number;
  encrypted: boolean;
  /** A Unix symbolic link, by the entry's external attributes. */
  link: boolean;
  /** Where the entry's own header begins. */
  at: number;
}

const END = 0x06054b50;
const CENTRAL = 0x02014b50;
const LOCAL = 0x04034b50;
const ZIP64 = 0xffffffff;

/** Every file the archive lists, or null when this is not a ZIP we can open (ZIP64 included). */
export function zipEntries(bytes: ArrayBuffer): ZipEntry[] | null {
  const view = new DataView(bytes);
  let end = bytes.byteLength - 22;
  while (end >= 0 && view.getUint32(end, true) !== END) end -= 1;
  if (end < 0) return null;
  const count = view.getUint16(end + 10, true);
  let at = view.getUint32(end + 16, true);
  if (count === 0xffff || at === ZIP64) return null;
  const entries: ZipEntry[] = [];
  for (let left = count; left > 0; left -= 1) {
    if (at + 46 > bytes.byteLength || view.getUint32(at, true) !== CENTRAL) return null;
    const length = view.getUint16(at + 28, true);
    if (at + 46 + length > bytes.byteLength) return null;
    const entry: ZipEntry = {
      name: new TextDecoder().decode(new Uint8Array(bytes, at + 46, length)),
      size: view.getUint32(at + 24, true),
      packed: view.getUint32(at + 20, true),
      method: view.getUint16(at + 10, true),
      encrypted: (view.getUint16(at + 8, true) & 1) === 1,
      link: ((view.getUint32(at + 38, true) >>> 16) & 0xf000) === 0xa000,
      at: view.getUint32(at + 42, true),
    };
    if ([entry.size, entry.packed, entry.at].includes(ZIP64)) return null;
    if (!entry.name.endsWith("/")) entries.push(entry);
    at += 46 + length + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
  }
  return entries;
}

/**
 * One entry's bytes, or null when it is damaged, encrypted, packed another way
 * or longer than `most`. The length is counted as it is read: the size an
 * archive states about itself is not believed.
 */
export async function inflate(bytes: ArrayBuffer, entry: ZipEntry, most: number): Promise<Uint8Array | null> {
  const view = new DataView(bytes);
  if (entry.encrypted || entry.at + 30 > bytes.byteLength || view.getUint32(entry.at, true) !== LOCAL) return null;
  const start = entry.at + 30 + view.getUint16(entry.at + 26, true) + view.getUint16(entry.at + 28, true);
  if (start + entry.packed > bytes.byteLength) return null;
  const packed = new Uint8Array(bytes, start, entry.packed);
  if (entry.method === 0) return packed.length > most || packed.length !== entry.size ? null : packed.slice();
  if (entry.method !== 8) return null;

  const whole = await expand(packed, "deflate-raw", most);
  return whole?.length === entry.size ? whole : null;
}

/** Inflate up to `most` bytes; null for damaged data and as soon as it is longer. */
export async function expand(packed: Uint8Array, format: "deflate" | "deflate-raw", most: number): Promise<Uint8Array | null> {
  const stream = new DecompressionStream(format);
  const writer = stream.writable.getWriter();
  // Damaged data fails here and in the reader below; the reader answers for both.
  writer.write(packed as Uint8Array<ArrayBuffer>).then(() => writer.close()).catch(() => undefined);
  const reader = stream.readable.getReader();
  const parts: Uint8Array[] = [];
  let length = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      length += value.length;
      if (length > most) {
        await reader.cancel();
        return null;
      }
      parts.push(value);
    }
  } catch {
    return null;
  }
  const whole = new Uint8Array(length);
  let place = 0;
  for (const part of parts) {
    whole.set(part, place);
    place += part.length;
  }
  return whole;
}
