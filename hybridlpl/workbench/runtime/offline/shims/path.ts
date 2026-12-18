// Minimal POSIX node:path for the offline page
function normalize(p: string): string {
  const abs = p.startsWith("/");
  const out: string[] = [];
  for (const seg of p.replace(/\\/g, "/").split("/")) {
    if (!seg || seg === ".") continue;
    if (seg === "..") {
      if (out.length && out[out.length - 1] !== "..") out.pop();
      else if (!abs) out.push("..");
    } else out.push(seg);
  }
  return (abs ? "/" : "") + out.join("/") || (abs ? "/" : ".");
}
const join = (...parts: string[]) => normalize(parts.filter(Boolean).join("/"));
function resolve(...parts: string[]): string {
  let acc = "";
  for (const p of parts) {
    const q = String(p).replace(/\\/g, "/");
    acc = q.startsWith("/") || /^[A-Za-z]:\//.test(q) ? q : acc ? acc + "/" + q : q;
  }
  const drive = acc.match(/^[A-Za-z]:/)?.[0] ?? "";
  return drive + normalize("/" + acc.slice(drive.length));
}
function dirname(p: string): string {
  const n = String(p).replace(/\\/g, "/").replace(/\/+$/, "");
  const i = n.lastIndexOf("/");
  return i < 0 ? "." : i === 0 ? "/" : n.slice(0, i);
}
function basename(p: string, ext?: string): string {
  const b = String(p).replace(/\\/g, "/").replace(/\/+$/, "").split("/").pop() ?? "";
  return ext && b.endsWith(ext) ? b.slice(0, -ext.length) : b;
}
function extname(p: string): string {
  const b = basename(p);
  const i = b.lastIndexOf(".");
  return i <= 0 ? "" : b.slice(i);
}
function relative(from: string, to: string): string {
  const a = resolve(from).split("/").filter(Boolean);
  const b = resolve(to).split("/").filter(Boolean);
  let i = 0;
  while (i < a.length && i < b.length && a[i] === b[i]) i++;
  return [...a.slice(i).map(() => ".."), ...b.slice(i)].join("/");
}
const path = { sep: "/", delimiter: ":", normalize, join, resolve, dirname, basename, extname, relative, isAbsolute: (p: string) => p.startsWith("/") };
(path as Record<string, unknown>).posix = path;
export default path;
export { normalize, join, resolve, dirname, basename, extname, relative };
export const sep = "/";
