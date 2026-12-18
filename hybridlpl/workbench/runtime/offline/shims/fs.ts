// Browser stand-in for node:fs over the files embedded in the offline page (read-only, keyed by the part of
// the path after the repository root: hybridlpl/... and datasets/...)
const MARKERS = ["hybridlpl/", "datasets/"];

function vfs(): Record<string, string> {
  return ((globalThis as Record<string, unknown>).__HLPL_VFS ?? {}) as Record<string, string>;
}

function key(p: string): string | null {
  // every position where a marker directory starts; the first that names an embedded file or directory
  const norm = "/" + String(p).replace(/\\/g, "/").replace(/\/+/g, "/").replace(/^\/|\/$/g, "") + "/";
  const files = Object.keys(vfs());
  const candidates: string[] = [];
  for (let i = 0; i < norm.length; i++) {
    if (norm[i] !== "/") continue;
    if (MARKERS.some((m) => norm.startsWith(m, i + 1))) candidates.push(norm.slice(i + 1, -1));
  }
  return candidates.find((k) => files.some((f) => f === k || f.startsWith(k + "/"))) ?? candidates[0] ?? null;
}

function existsSync(p: string): boolean {
  const k = key(p);
  if (k === null) return false;
  const files = vfs();
  return k in files || Object.keys(files).some((f) => f.startsWith(k + "/"));
}

function readFileSync(p: string): string {
  const k = key(p);
  const files = vfs();
  if (k === null || !(k in files)) {
    const err = new Error(`ENOENT: no such file in the offline bundle, open '${p}'`) as Error & { code: string };
    err.code = "ENOENT";
    throw err;
  }
  return files[k];
}

function readdirSync(p: string): string[] {
  const k = key(p);
  if (k === null) return [];
  const names = new Set<string>();
  for (const f of Object.keys(vfs())) if (f.startsWith(k + "/")) names.add(f.slice(k.length + 1).split("/")[0]);
  return [...names].sort();
}

function statSync(p: string) {
  const k = key(p);
  const isFile = k !== null && k in vfs();
  return { isFile: () => isFile, isDirectory: () => !isFile && existsSync(p) };
}

const noop = () => undefined;
const fs = { existsSync, readFileSync, readdirSync, statSync, symlinkSync: noop, mkdirSync: noop, writeFileSync: noop };
export default fs;
export { existsSync, readFileSync, readdirSync, statSync };
export const symlinkSync = noop;
export const mkdirSync = noop;
export const writeFileSync = noop;
