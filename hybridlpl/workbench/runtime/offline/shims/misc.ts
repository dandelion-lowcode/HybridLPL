// node:child_process, node:util and node:url stand-ins (no subprocess and no file URLs in the offline page)
export function execFile(_file: string, _args: string[], _opts: unknown, cb?: (err: Error) => void) {
  const err = new Error("Not available in the offline editor");
  if (typeof _opts === "function") (_opts as (e: Error) => void)(err);
  else cb?.(err);
}
export function promisify<T extends (...args: never[]) => unknown>(fn: T) {
  return (...args: unknown[]) =>
    new Promise((resolve, reject) =>
      (fn as unknown as (...a: unknown[]) => void)(...args, (err: unknown, value: unknown) => (err ? reject(err) : resolve(value)))
    );
}
export function pathToFileURL(p: string) {
  return { href: String(p) };
}
export default { execFile, promisify, pathToFileURL };
