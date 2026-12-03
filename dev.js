// Starts the Python API (port 8000) and the web page (port 5173) with one command. Node built-ins only.
const { spawn, spawnSync } = require("child_process");
const path = require("path");

const py = ["python", "py", "python3"].find(c => {
  const r = spawnSync(c, ["--version"], { shell: process.platform === "win32" });
  return r.status === 0;
});
if (!py) { console.error("Python not found. Install Python 3.10+ and try again."); process.exit(1); }

if (process.argv[2] === "test") {
  process.exit(spawnSync(py, ["-m", "pytest", "-q", "tests"], { stdio: "inherit", shell: process.platform === "win32" }).status);
}

const run = (name, args, cwd) => {
  const p = spawn(py, args, { cwd, shell: process.platform === "win32", env: { ...process.env, PYTHONUNBUFFERED: "1" } });
  const tag = d => String(d).split(/\r?\n/).filter(Boolean).forEach(l => console.log(`[${name}] ${l}`));
  p.stdout.on("data", tag); p.stderr.on("data", tag);
  p.on("exit", code => { console.log(`[${name}] stopped (${code})`); shutdown(); });
  return p;
};

const kids = [];
let closing = false;
function shutdown() { if (closing) return; closing = true; kids.forEach(k => { try { if (process.platform === "win32") spawnSync("taskkill", ["/pid", String(k.pid), "/T", "/F"]); else k.kill(); } catch (e) {} }); setTimeout(() => process.exit(0), 300); }
process.on("SIGINT", shutdown); process.on("SIGTERM", shutdown);

// Fail fast if an old copy still holds a port (on Windows a stale server can keep answering and the new one starts beside it).
const net = require("net");
const checkPort = port => new Promise(res => { const t = net.createServer(); t.once("error", () => res(false)); t.once("listening", () => t.close(() => res(true))); t.listen(port, "0.0.0.0"); });
const busy = [];
Promise.all([8000, 5173].map(async p => { if (!(await checkPort(p))) busy.push(p); })).then(() => {
if (busy.length) {
  console.error(`Port ${busy.join(" and ")} already in use. An old copy is probably still running.`);
  console.error(process.platform === "win32"
    ? `Find it:  netstat -ano | findstr LISTENING | findstr :${busy[0]}\nStop it:  taskkill /PID <number> /F   (use the number in the last column), then run npm run dev again.`
    : `Find it:  lsof -i :${busy[0]}   then kill that process, then run npm run dev again.`);
  process.exit(1);
}
kids.push(
  run("api", ["server.py"], __dirname),
  run("web", ["-m", "http.server", "5173", "--bind", "127.0.0.1"], path.join(__dirname, "web")),
);
setTimeout(() => console.log("\nOpen http://127.0.0.1:5173  (press Ctrl+C to stop both)\n"), 800);
});
