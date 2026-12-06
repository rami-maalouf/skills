// Drive a Chrome that exposes a CDP port (default 9222). Run with bun.
//   bun cdp.ts eval <urlSubstring> <script.js>            run JS in the tab whose URL contains urlSubstring
//   bun cdp.ts shot <urlSubstring> <script.js> <out.png>  the script returns { clip: {x,y,width,height} } (page coords)
//   bun cdp.ts open <url> <script.js> [waitMs]            open a new tab, wait, run JS
// The viewport is set to 1280x900 at DPR 2 first, so every surface is measured at one width.
const PORT = process.env.CDP_PORT ?? '9222';
const [mode, target, file, out] = process.argv.slice(2);
if (!mode || !target || !file) {
  console.error('usage: bun cdp.ts eval|shot|open <urlSubstring|url> <script.js> [out.png|waitMs]');
  process.exit(1);
}
let id = 0;
const pending = new Map<number, (v: any) => void>();
function connect(url: string) {
  const ws = new WebSocket(url);
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data as string);
    if (d.id && pending.has(d.id)) { pending.get(d.id)!(d); pending.delete(d.id); }
  };
  return new Promise<WebSocket>((r) => (ws.onopen = () => r(ws)));
}
const call = (ws: WebSocket, method: string, params: any = {}, sessionId?: string) =>
  new Promise<any>((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params, sessionId })); });

let ws: WebSocket;
let sid: string | undefined;
if (mode === 'open') {
  const v = await (await fetch(`http://127.0.0.1:${PORT}/json/version`)).json();
  ws = await connect(v.webSocketDebuggerUrl);
  const t = await call(ws, 'Target.createTarget', { url: target });
  sid = (await call(ws, 'Target.attachToTarget', { targetId: t.result.targetId, flatten: true })).result.sessionId;
} else {
  const list = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
  const page = list.find((t: any) => t.type === 'page' && t.url.includes(target));
  if (!page) { console.error(`no tab whose URL contains "${target}"`); process.exit(1); }
  ws = await connect(page.webSocketDebuggerUrl);
}
await call(ws, 'Emulation.setDeviceMetricsOverride', { width: 1280, height: 900, deviceScaleFactor: 2, mobile: false }, sid);
await new Promise((r) => setTimeout(r, mode === 'open' ? Number(out ?? 9000) : 800));
const r = await call(ws, 'Runtime.evaluate', { expression: await Bun.file(file).text(), returnByValue: true, awaitPromise: true }, sid);
const v = r.result?.exceptionDetails ? { error: r.result.exceptionDetails.exception?.description } : r.result?.result?.value;
console.log(JSON.stringify(v, null, 1));
if (mode === 'shot' && v?.clip && out) {
  const res = await call(ws, 'Page.captureScreenshot', { format: 'png', clip: { ...v.clip, scale: 1 }, captureBeyondViewport: true }, sid);
  await Bun.write(out, Buffer.from(res.result.data, 'base64'));
  console.error('wrote', out);
}
ws.close();
