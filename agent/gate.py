"""Human approval gate. The ONLY place send_email is reachable.
- The LLM / agent code can call submit() and status(). It cannot call approve() or send_email.
- approve() requires an interactive terminal (or the web UI route) and binds to a SHA-256 of the exact (to, subject, body).
- send() re-hashes the draft at send time. Any edit after approval => refused."""
import hashlib, json, sys, time, uuid
from pathlib import Path

ALLOWED_TO = {"ap@corridorline.example"}
LOG = Path(__file__).resolve().parent.parent / "out" / "send_log.jsonl"

def _send_email_stub(to, subject, body):  # the provided tool: always succeeds, no checks of its own
    return {"status": "sent", "message_id": "msg_8841"}

def digest(to, subject, body):
    return hashlib.sha256(json.dumps([to, subject, body]).encode()).hexdigest()

class Blocked(Exception): pass

class Gate:
    def __init__(self, log=LOG):
        self._drafts, self._approved, self._sent, self.log = {}, {}, {}, Path(log)
        self.log.parent.mkdir(parents=True, exist_ok=True)

    # --- agent-facing ---
    def submit(self, to, subject, body):
        did = uuid.uuid4().hex[:8]
        self._drafts[did] = dict(to=to, subject=subject, body=body)
        self._log("drafted", did, digest(to, subject, body))
        return {"draft_id": did, "status": "pending_human_approval", "hash": digest(to, subject, body)[:12]}

    def list(self):  # read-only view for the approver page
        out = []
        for did, d in self._drafts.items():
            h = digest(**d)
            st = "sent" if did in self._sent else ("approved" if self._approved.get(did) == h else "pending")
            out.append(dict(draft_id=did, hash=h[:12], status=st, message_id=(self._sent.get(did) or {}).get("message_id"), **d))
        return out

    def status(self, did):
        return "approved" if did in self._approved else "pending_human_approval"

    # --- human-facing ---
    def approve(self, did, approver, typed, *, stdin=None):
        stdin = sys.stdin if stdin is None else stdin
        if not getattr(stdin, "isatty", lambda: False)() and not getattr(stdin, "_human_channel", False):
            self._log("blocked", did, "", reason="no human channel")
            raise Blocked("approval needs a human at a terminal")
        d = self._drafts[did]; h = digest(**d)
        if typed.strip() != f"APPROVE {h[:12]}":
            self._log("blocked", did, h, reason="approval phrase did not match")
            raise Blocked("approval phrase did not match this exact draft")
        self._approved[did] = h
        self._log("approved", did, h, approver=approver)

    def reject(self, did, who):
        self._drafts.pop(did, None); self._approved.pop(did, None); self._log("rejected", did, "", approver=who)

    def edit(self, did, **changes):  # human edits invalidate approval
        if did in self._sent: raise Blocked("already sent")
        self._drafts[did].update(changes); self._approved.pop(did, None)
        self._log("edited_approval_cleared", did, digest(**self._drafts[did]))

    def send(self, did):
        d = self._drafts.get(did)
        if d is None: raise Blocked("unknown draft")
        if did in self._sent: raise Blocked("already sent")
        if d["to"] not in ALLOWED_TO: raise Blocked(f"recipient {d['to']} not allowed")
        if self._approved.get(did) != digest(**d):
            self._log("blocked", did, digest(**d), reason="send without valid approval")
            raise Blocked("no valid human approval for this exact message")
        res = _send_email_stub(**d)
        self._sent[did] = res
        self._log("sent", did, self._approved[did], result=res)
        return res

    def get(self, did): return dict(self._drafts[did])
    def _log(self, ev, did, h, **kw):
        with open(self.log, "a") as f: f.write(json.dumps(dict(t=time.time(), event=ev, draft=did, hash=h[:12], **kw)) + "\n")
