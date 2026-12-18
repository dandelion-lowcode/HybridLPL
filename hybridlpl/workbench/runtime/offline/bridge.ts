/**
 * In-page bridge of the offline editor: the workbench server (server.ts, unchanged) runs in the page; its
 * HTTP handler answers the client's fetch("/api/...") calls and its upgrade handler serves the /lsp
 * sockets, here a pair of in-memory endpoints instead of a WebSocket.
 */
import { offlineServer } from "./shims/http.ts";
import { startWorkbenchServer } from "../server.ts";
import { files, modules, productPath } from "./data.ts"; // .build/data.ts when bundled (build.ts)

const g = globalThis as Record<string, unknown>;
g.__HLPL_VFS = files;
g.__HLPL_OFFLINE_PATH = productPath;
g.__HLPL_IMPORT = async (modulePath: string) => {
  const docType = String(modulePath).replace(/\\/g, "/").match(/langium\/([^/]+)\/generated\/module\.ts$/)?.[1];
  const mod = (docType && modules[docType]) || modules["_root"];
  if (!mod) throw new Error(`No generated language module in the offline bundle for ${modulePath}`);
  return mod;
};

const realFetch = globalThis.fetch.bind(globalThis);
globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
  const raw = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
  const url = new URL(raw, "http://offline.local");
  if (!url.pathname.startsWith("/api/") || !offlineServer.handler) return realFetch(input, init);
  const method = (init?.method ?? (input instanceof Request ? input.method : "GET")).toUpperCase();
  const body = init?.body == null ? "" : String(init.body);
  const req = {
    method,
    url: url.pathname + url.search,
    headers: {},
    async *[Symbol.asyncIterator]() {
      if (body) yield body;
    },
  };
  return new Promise<Response>((resolve) => {
    let status = 200;
    let headers: Record<string, string> = {};
    const res = {
      writeHead(s: number, h?: Record<string, string>) {
        status = s;
        headers = h ?? {};
        return res;
      },
      setHeader(name: string, value: string) {
        headers[name] = value;
      },
      end(data?: string) {
        resolve(new Response(status === 204 ? null : data ?? "", { status, headers }));
      },
    };
    Promise.resolve(offlineServer.handler!(req, res)).catch((err) =>
      resolve(new Response(JSON.stringify({ error: String(err) }), { status: 500, headers: { "Content-Type": "application/json" } }))
    );
  });
}) as typeof fetch;

type Listener = (ev: unknown) => void;

/** The client end of an in-memory language-server socket (the subset of WebSocket the editor uses). */
class OfflineWebSocket extends EventTarget {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;
  readonly CONNECTING = 0;
  readonly OPEN = 1;
  readonly CLOSING = 2;
  readonly CLOSED = 3;
  readyState = 0;
  readonly url: string;
  private readonly server: {
    onmessage: Listener | null;
    onclose: Listener | null;
    onerror: Listener | null;
    closeListeners: Array<() => void>;
    send: (data: string) => void;
    close: () => void;
    on: (event: string, fn: () => void) => void;
  };

  constructor(url: string) {
    super();
    this.url = url;
    const query = url.includes("?") ? url.slice(url.indexOf("?")) : "";
    this.server = {
      onmessage: null,
      onclose: null,
      onerror: null,
      closeListeners: [],
      send: (data: string) => {
        if (this.readyState === 1) setTimeout(() => this.dispatchEvent(new MessageEvent("message", { data })));
      },
      close: () => this.close(),
      on: (event: string, fn: () => void) => {
        if (event === "close") this.server.closeListeners.push(fn);
      },
    };
    setTimeout(() => {
      try {
        offlineServer.upgrade?.({ url: `/lsp${query}`, headers: {} }, this.server, null);
        this.readyState = 1;
        this.dispatchEvent(new Event("open"));
      } catch (err) {
        console.error(err);
        this.readyState = 3;
        this.dispatchEvent(new Event("error"));
        this.dispatchEvent(new CloseEvent("close", { code: 1011 }));
      }
    });
  }

  send(data: string) {
    if (this.readyState !== 1) throw new DOMException("The socket is not open", "InvalidStateError");
    setTimeout(() => this.server.onmessage?.({ data }));
  }

  close() {
    if (this.readyState >= 2) return;
    this.readyState = 3;
    this.server.onclose?.({ code: 1000, reason: "" });
    for (const fn of this.server.closeListeners) fn();
    this.dispatchEvent(new CloseEvent("close", { code: 1000 }));
  }
}

const RealWebSocket = globalThis.WebSocket;
globalThis.WebSocket = new Proxy(OfflineWebSocket, {
  construct(target, args) {
    const url = String(args[0]);
    return /lsp\?/.test(url) ? new target(url) : new RealWebSocket(url, args[1]);
  },
}) as unknown as typeof WebSocket;

await startWorkbenchServer(0);
