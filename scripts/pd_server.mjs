// The server of premium-discount on this machine: its own worker "www", its own job "cron", one database, a store of
// vectors that compares them, and nobody else. Both workers are the project's build; only what Cloudflare or somebody
// else runs for it is replaced here: the vector store, the rate limits, and the service that calls a text rude.
//
//   node scripts/pd_server.mjs CHECKOUT BUILD_ROOT NODE_MODULES WORK_FOLDER
//
// CHECKOUT has workers/migrations, BUILD_ROOT has workers/www/build and workers/cron/build, NODE_MODULES has miniflare.
// Commands are lines of JSON on stdin, each gets one line on stdout:
//   {"do":"open"} -> {"port":P}      people reach it at http://127.0.0.1:P/pN, person N with an address of their own
//   {"do":"close"}                   nobody reaches it any more; it comes back at the same port
//   {"do":"now","at":MS}             sets the clock of the server, which goes on by itself from there
//   {"do":"cron"} -> {"outcome":…}   the job of one minute
//   {"do":"rude","texts":[…]}        what the decision service would call rude
//   {"do":"session","hash":H,"address":A}   a person who has signed in
//   {"do":"sent"} -> {"sent":[{"request","text","times","person"}]}   the evaluations people sent, whatever became of them
//   {"do":"sql","sql":"SELECT …","args":[…]} -> {"rows":[…]}
//   {"do":"end"}
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import readline from "node:readline";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const [CHECKOUT, BUILD, MODULES, WORK] = process.argv.slice(2).map((p) => path.resolve(p));
const { Miniflare } = await import(pathToFileURL(createRequire(path.join(MODULES, "x.js")).resolve("miniflare")).href);

// inside a worker: the store of vectors and the limits are asked of this program, everything else is the real thing
const WORLD = `
async function ask(kind, body) {
  const said = await (await fetch("http://harness/" + kind, { method: "POST", body: JSON.stringify(body) })).json();
  if (said.fail) throw new Error(said.fail);
  return said.result;
}
function pack(values) {
  const bytes = new Uint8Array(Float32Array.from(values).buffer);
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}
function unpack(text) {
  return Array.from(new Float32Array(Uint8Array.from(atob(text), (c) => c.charCodeAt(0)).buffer));
}
const vectors = {
  upsert: (rows) => ask("upsert", rows.map((row) => ({ id: row.id, values: pack(row.values), metadata: row.metadata }))),
  query: (values, options) => ask("query", { values: pack(values), options }),
  getByIds: async (ids) => (await ask("getByIds", ids)).map((row) => ({ ...row, values: unpack(row.values) })),
  deleteByIds: (ids) => ask("deleteByIds", ids),
};
export function wrap(env) {
  const limited = new Set(String(Reflect.get(env, "__LIMITERS") || "").split(","));
  return new Proxy(env, { get(target, name) {
    if (name === "EVAL_VECTORIZE") return vectors;
    if (limited.has(name)) return { limit: (options) => ask("limit", { name, key: options.key }) };
    return Reflect.get(target, name);
  } });
}
`;
const ENTRY = {
  www: `import "./prelude.mjs"; import W from "./index.js"; import { wrap } from "./world.mjs";
export default { fetch(req, env, ctx) {
  const headers = new Headers(req.headers);
  globalThis.__harness_set_clock(Number(headers.get("x-harness-clock")));
  headers.delete("x-harness-clock");
  return new W(ctx, wrap(env)).fetch(new Request(req, { headers, cf: req.cf }));
} };`,
  cron: `import "./prelude.mjs"; import W from "./index.js"; import { wrap } from "./world.mjs";
export default { scheduled(ctrl, env, ctx) {
  globalThis.__harness_set_clock(Number(ctrl.scheduledTime));
  return new W(ctx, wrap(env)).scheduled(ctrl);
} };`,
};
for (const [name, entry] of Object.entries(ENTRY)) {
  const from = path.join(BUILD, "workers", name, "build"), to = path.join(WORK, name);
  fs.mkdirSync(to, { recursive: true });
  fs.copyFileSync(path.join(from, "index_bg.wasm"), path.join(to, "index_bg.wasm"));
  // Miniflare cannot read "import source X from '*.wasm'"; the project's own bench changes it in its copy too
  fs.writeFileSync(path.join(to, "index.js"), fs.readFileSync(path.join(from, "index.js"), "utf8").replace(/import source (\w+) from"\.\/index_bg\.wasm"/, 'import $1 from"./index_bg.wasm"'));
  fs.copyFileSync(path.join(CHECKOUT, "scripts/workers-diff/prelude.mjs"), path.join(to, "prelude.mjs"));
  fs.writeFileSync(path.join(to, "world.mjs"), WORLD);
  fs.writeFileSync(path.join(to, "entry.mjs"), entry);
}

let ahead = 0; // the server's clock minus the real one
const now = () => Date.now() + ahead;
const store = new Map(), rude = new Set(), sessions = new Map(), windows = new Map(), sent = new Map();
const settings = Object.fromEntries(["www", "cron"].map((name) => [name, JSON.parse(fs.readFileSync(path.join(CHECKOUT, "workers", name, "wrangler.json"), "utf8"))]));
const limits = Object.fromEntries((settings.www.ratelimits || []).map((limit) => [limit.name, limit.simple]));
const unpack = (text) => { const bytes = Buffer.from(text, "base64"); return new Float32Array(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length)); };
const pack = (values) => Buffer.from(values.buffer, values.byteOffset, values.byteLength).toString("base64");
const fits = (metadata, filter) => Object.entries(filter || {}).every(([key, want]) => (want && typeof want === "object" ? Object.entries(want).every(([op, value]) => (op === "$in" ? value.includes(metadata?.[key]) : op === "$ne" ? metadata?.[key] !== value : op === "$eq" ? metadata?.[key] === value : false)) : metadata?.[key] === want));

const HARNESS = {
  upsert(rows) { for (const row of rows) store.set(row.id, { values: unpack(row.values), metadata: row.metadata }); return { mutationId: String(store.size) }; },
  getByIds: (ids) => ids.filter((id) => store.has(id)).map((id) => ({ id, metadata: store.get(id).metadata, values: pack(store.get(id).values) })),
  deleteByIds(ids) { ids.forEach((id) => store.delete(id)); return { mutationId: "deleted" }; },
  query({ values, options }) {
    const asked = unpack(values);
    const found = [...store].filter(([, row]) => fits(row.metadata, options?.filter)).map(([id, row]) => ({ id, score: row.values.reduce((sum, value, i) => sum + value * asked[i], 0), metadata: row.metadata }));
    const matches = found.sort((a, b) => b.score - a.score).slice(0, options?.topK ?? 5);
    return { matches, count: matches.length };
  },
  limit({ name, key }) {
    const { limit, period } = limits[name], at = `${name} ${key} ${Math.floor(now() / 1000 / period)}`;
    windows.set(at, (windows.get(at) || 0) + 1);
    return { success: windows.get(at) <= limit };
  },
};

async function outside(req) {
  const url = new URL(req.url), text = await req.text();
  if (url.hostname === "harness") {
    try { return Response.json({ result: HARNESS[url.pathname.slice(1)](JSON.parse(text)) }); } catch (error) { return Response.json({ fail: String(error) }); }
  }
  if (req.url.startsWith(settings.cron.vars.DECISION_ENDPOINT)) {
    const noul = rude.has(String(JSON.parse(text).state).trim()) ? 1 : 0;
    return Response.json({ answers: { profanity: { type: "noul", noul }, nsfw: { type: "noul", noul: 0 }, illegal: { type: "noul", noul: 0 } } });
  }
  const signed = [...sessions].find(([hash]) => url.pathname.includes(hash));
  if (/\.s3\.[^.]+\.amazonaws\.com$/.test(url.hostname) && signed) return Response.json(signed[1]);
  return new Response("", { status: 404 });
}

const shared = { modules: true, modulesRules: [{ type: "CompiledWasm", include: ["**/*.wasm"], fallthrough: true }, { type: "ESModule", include: ["**/*.js", "**/*.mjs"] }], compatibilityDate: settings.www.compatibility_date, outboundService: outside };
const S3 = { SESSION_S3_BUCKET: "sessions", SESSION_S3_REGION: "ap-northeast-2", SESSION_S3_ACCESS_KEY_ID: "none", SESSION_S3_SECRET_ACCESS_KEY: "none" };
// cf: false, or Miniflare would ask Cloudflare where this machine stands and keep the answer in a file
const mf = new Miniflare({ cf: false, d1Persist: false, workers: [
  { ...shared, name: "www", modulesRoot: path.join(WORK, "www"), scriptPath: path.join(WORK, "www/entry.mjs"), d1Databases: { DB: "pd", apac1_premium_discount: "pd-old" }, bindings: { ...settings.www.vars, SESSION_SECRET: "on this machine", GUEST_SALT: "salt", AUTHOR_KEY_SECRET: "key", ...S3, __LIMITERS: Object.keys(limits).join(",") } },
  { ...shared, name: "cron", modulesRoot: path.join(WORK, "cron"), scriptPath: path.join(WORK, "cron/entry.mjs"), d1Databases: { DB: "pd" }, bindings: { ...settings.cron.vars, DASHSCOPE_API_KEY: "none" } },
] });
const db = await mf.getD1Database("DB", "www");
const migrations = path.join(CHECKOUT, "workers/migrations");
for (const file of fs.readdirSync(migrations).filter((f) => f.endsWith(".sql")).sort())
  for (const statement of fs.readFileSync(path.join(migrations, file), "utf8").split(/\r?\n/).map((line) => line.replace(/--.*$/, "")).join("\n").split(";").map((s) => s.trim()).filter(Boolean)) await db.prepare(statement).run();
const cron = await mf.getWorker("cron");

async function pass(req, res) {
  const [, person, rest] = req.url.match(/^\/p(\d+)(\/.*)$/) || [];
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  if (req.method === "POST" && rest === "/evaluations") {
    const { request_id: request, text } = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    const known = sent.get(request) || { request, text, person: Number(person), times: 0 };
    known.times++;
    sent.set(request, known);
  }
  const headers = Object.fromEntries(Object.entries(req.headers).filter(([name]) => !["host", "connection", "content-length", "transfer-encoding"].includes(name)));
  const reply = person && await mf.dispatchFetch("https://premium.discount" + rest, { method: req.method, headers: { ...headers, "cf-connecting-ip": `203.0.113.${person}`, "x-harness-clock": String(now()) }, body: chunks.length ? Buffer.concat(chunks) : undefined });
  const body = reply ? Buffer.from(await reply.arrayBuffer()) : Buffer.from("no such person");
  res.writeHead(reply ? reply.status : 404, { ...(reply ? Object.fromEntries([...reply.headers].filter(([name]) => !["content-length", "transfer-encoding", "content-encoding"].includes(name))) : {}), "content-length": body.length, connection: "close" });
  res.end(body);
}

let port = 0, listening = null;
const DO = {
  open: () => new Promise((done, fail) => {
    if (listening) return done({ port });
    listening = http.createServer((req, res) => pass(req, res).catch((error) => { res.writeHead(502); res.end(String(error)); }));
    listening.on("error", fail).listen(port, "127.0.0.1", () => { port = listening.address().port; done({ port }); });
  }),
  close: () => new Promise((done) => { if (!listening) return done({}); listening.closeAllConnections(); listening.close(() => done({})); listening = null; }),
  now({ at }) { ahead = at - Date.now(); return { now: now() }; },
  cron: async () => ({ outcome: (await cron.scheduled({ cron: "* * * * *", scheduledTime: new Date(now()) })).outcome, now: now() }),
  rude({ texts }) { texts.forEach((text) => rude.add(text.trim())); return { rude: rude.size }; },
  session({ hash, ...signed }) { sessions.set(hash, signed); return { sessions: sessions.size }; },
  sent: () => ({ sent: [...sent.values()] }),
  sql: async ({ sql, args }) => ({ rows: (await db.prepare(sql).bind(...(args || [])).all()).results }),
};
const say = (line) => process.stdout.write(JSON.stringify(line) + "\n");
say({ ready: true });
for await (const line of readline.createInterface({ input: process.stdin })) {
  const command = JSON.parse(line);
  if (command.do === "end") break;
  try { say(await DO[command.do](command)); } catch (error) { say({ error: String(error?.stack || error) }); }
}
await DO.close();
await mf.dispose();
process.exit(0);
