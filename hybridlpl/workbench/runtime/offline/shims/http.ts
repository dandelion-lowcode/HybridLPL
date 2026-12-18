// node:http stand-in: createServer records the request and upgrade handlers for the in-page bridge
type Handler = (req: unknown, res: unknown) => unknown;
export const offlineServer: { handler?: Handler; upgrade?: (req: unknown, socket: unknown, head: unknown) => unknown } = {};
export function createServer(handler: Handler) {
  offlineServer.handler = handler;
  return {
    on(event: string, fn: (req: unknown, socket: unknown, head: unknown) => unknown) {
      if (event === "upgrade") offlineServer.upgrade = fn;
    },
    listen(_port: number, _host: string, cb?: () => void) {
      cb?.();
    },
    address: () => ({ port: 0 }),
    close: () => undefined,
  };
}
export type IncomingMessage = unknown;
export type ServerResponse = unknown;
export default { createServer };
