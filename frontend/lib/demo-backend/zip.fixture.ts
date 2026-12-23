// For tests only: a ZIP made by Node's own deflate, entry by entry.
import { deflateRawSync } from "node:zlib";

interface Given { name: string; text: string; method?: number; flags?: number; mode?: number }

export function zipOf(files: Given[]): ArrayBuffer {
  const local: Buffer[] = [];
  const central: Buffer[] = [];
  let at = 0;
  for (const { name, text, method = 8, flags = 0, mode = 0o100644 } of files) {
    const plain = Buffer.from(text);
    const packed = method === 8 ? deflateRawSync(plain) : plain;
    const head = Buffer.alloc(30);
    head.writeUInt32LE(0x04034b50, 0);
    head.writeUInt16LE(name.length, 26);
    local.push(head, Buffer.from(name), packed);
    const row = Buffer.alloc(46);
    row.writeUInt32LE(0x02014b50, 0);
    row.writeUInt16LE(flags, 8);
    row.writeUInt16LE(method, 10);
    row.writeUInt32LE(packed.length, 20);
    row.writeUInt32LE(plain.length, 24);
    row.writeUInt16LE(name.length, 28);
    row.writeUInt32LE(mode * 0x10000, 38);
    row.writeUInt32LE(at, 42);
    central.push(row, Buffer.from(name));
    at += 30 + name.length + packed.length;
  }
  const list = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0);
  end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(list.length, 12);
  end.writeUInt32LE(at, 16);
  const all = Buffer.concat([...local, list, end]);
  return all.buffer.slice(all.byteOffset, all.byteOffset + all.byteLength) as ArrayBuffer;
}
