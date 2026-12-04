"""Backend API (standard library only, no installs). Run: python3 server.py   (PORT env, default 8000)
The agent code (recon/draft) can only create drafts. approve/send are separate routes a person reaches by clicking in the UI."""
import json, os
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from agent.recon import reconcile
from agent.draft import make_draft_meta
from agent.gate import Gate, Blocked, digest

SRC = {}   # draft id -> how it was written (template / ai / fallback)
GATE = Gate(os.path.join(os.path.dirname(__file__), "out", "send_log.jsonl"))
ORIGIN = os.getenv("ALLOWED_ORIGIN", "*")          # set to your Netlify URL in production
TOKEN = os.getenv("ACCESS_TOKEN", "")               # optional shared password
class WebHuman:                                      # a browser click is the human channel
    _human_channel = True

def _j(o):
    return json.loads(json.dumps(o, default=lambda x: str(x) if isinstance(x, Decimal) else x))

class H(BaseHTTPRequestHandler):
    def _out(self, code, obj):
        b = json.dumps(_j(obj)).encode()
        self.send_response(code)
        for k, v in {"Content-Type": "application/json", "Access-Control-Allow-Origin": ORIGIN,
                     "Access-Control-Allow-Headers": "Content-Type, X-Access-Token", "Access-Control-Allow-Methods": "GET, POST, OPTIONS"}.items():
            self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def do_OPTIONS(self): self._out(204, {})
    def log_message(self, *a): pass
    def _auth(self):
        if TOKEN and self.headers.get("X-Access-Token") != TOKEN:
            self._out(401, {"error": "access token required"}); return False
        return True
    def do_GET(self):
        try: self._get()
        except FileNotFoundError as e: self._out(500, {"error": str(e) if str(e).startswith("Missing data") else f"Missing data file: {os.path.basename(str(e.filename))}. Put the three CSVs in the data folder."})
        except Exception as e: self._out(500, {"error": f"{type(e).__name__}: {e}"})
    def _get(self):
        if self.path == "/health": return self._out(200, {"ok": True})
        if not self._auth(): return
        if self.path == "/api/analysis":
            r = reconcile(); r["lines"] = [dict(ref=i["raw_ref"], job=i["job"], total=i["total"]) for i in r.pop("items")]
            return self._out(200, r)
        if self.path == "/api/export.csv":
            return self._csv()
        if self.path == "/api/drafts":
            return self._out(200, [dict(x, source=SRC.get(x["draft_id"])) for x in GATE.list()])
        if self.path == "/api/log":
            p = GATE.log
            return self._out(200, [json.loads(l) for l in open(p)][-20:] if p.exists() else [])
        self._out(404, {"error": "not found"})
    def _csv(self):
        import csv, io
        r = reconcile(); tot = {l["job"]: l["total"] for l in r["items"]}
        kinds = {"not_complete": ("1 Hold", "Not done in Sitetracker", "Corrected invoice, or proof the work was finished"),
                 "verify_status": ("2 Hold", "Status and dates conflict", "Completion evidence (ask the field team first)"),
                 "qty_over_po": ("3 Hold", "Quantity above the PO", "Change order or support for the extra quantity"),
                 "verify_suffix": ("4 Confirm first", "-R2 suffix, possible re-bill", "Confirm this is not a re-bill of an earlier invoice")}
        rows = sorted((f for f in r["findings"] if f["category"] in kinds), key=lambda f: (kinds[f["category"]][0], -f["amount"]))
        buf = io.StringIO(); w = csv.writer(buf)
        w.writerow(["Ref", "Site", "Action", "Issue", "Amount at issue", "Line total billed", "What to ask for", "Our record"])
        for f in rows:
            a, issue, ask = kinds[f["category"]]
            w.writerow([f["ref"], f["location"], a.split(" ", 1)[1], issue, f"{f['amount']:.2f}" if f["amount"] else "", f"{tot[f['job']]:.2f}", ask, f["why"]])
        b = buf.getvalue().encode("utf-8-sig")   # BOM so Excel opens it cleanly
        self.send_response(200)
        for k, v in {"Content-Type": "text/csv; charset=utf-8", "Content-Disposition": 'attachment; filename="dispute_list_CLC-26-0342.csv"',
                     "Access-Control-Allow-Origin": ORIGIN}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        if not self._auth(): return
        n = int(self.headers.get("Content-Length") or 0)
        b = json.loads(self.rfile.read(n) or b"{}")
        try:
            if self.path == "/api/draft":
                d, meta = make_draft_meta(reconcile()); s = GATE.submit(**d); SRC[s["draft_id"]] = meta
                return self._out(200, dict(draft=d, source=meta, **s))
            did = b.get("draft_id", "")
            if self.path == "/api/edit":
                GATE.edit(did, subject=b["subject"], body=b["body"]); d = GATE.get(did)
                return self._out(200, dict(draft=d, draft_id=did, hash=digest(**d)[:12], status="pending_human_approval"))
            if self.path == "/api/approve":   # client sends the hash of the text the person saw
                GATE.approve(did, approver=b.get("approver", "human"), typed=f"APPROVE {b['hash']}", stdin=WebHuman())
                return self._out(200, {"status": "approved"})
            if self.path == "/api/reject":
                GATE.reject(did, "human"); return self._out(200, {"status": "rejected"})
            if self.path == "/api/send":
                return self._out(200, GATE.send(did))
        except Blocked as e:
            return self._out(403, {"error": "blocked", "reason": str(e)})
        except KeyError:
            return self._out(400, {"error": "bad request"})
        self._out(404, {"error": "not found"})

class Server(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"   # on Windows this flag lets a second server share the port, so an old copy keeps answering

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    try: srv = Server(("0.0.0.0", port), H)
    except OSError:
        raise SystemExit(f"Port {port} is already in use, probably an old copy of this server. Stop it first (Windows: netstat -ano | findstr :{port}, then taskkill /PID <pid> /F).")
    print(f"API on http://localhost:{port}"); srv.serve_forever()
