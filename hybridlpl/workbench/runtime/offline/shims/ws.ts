// ws stand-in: the in-page bridge passes the server end of a socket pair as the upgrade's "socket"
export class WebSocketServer {
  constructor(_opts?: unknown) {}
  handleUpgrade(_req: unknown, socket: unknown, _head: unknown, cb: (ws: unknown) => void) {
    cb(socket);
  }
}
export default { WebSocketServer };
