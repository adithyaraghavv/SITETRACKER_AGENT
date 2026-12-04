import io, pytest
from decimal import Decimal as D
from agent.recon import reconcile, norm_ref
from agent.gate import Gate, Blocked, digest
from agent.draft import mock_draft, validate, load_env, make_draft_meta

@pytest.fixture(scope="module")
def r(): return reconcile()

def test_norm():
    assert norm_ref("04401") == ("JOB-04401", "")
    assert norm_ref("4432-R2") == ("JOB-04432", "R2")
    assert norm_ref("JOB-4439") == ("JOB-04439", "")

def test_total_ties(r):
    assert r["checks"]["stated_total"] == D("172929.50") and r["checks"]["total_matches"]

def test_figures(r):
    s = r["summary"]
    assert s["dispute"] == D("40052.00") and s["verify"] == D("10472.50") and s["overage"] == D("5653.50")
    assert s["total_at_risk"] == D("56178.00")

def test_cats(r):
    cats = {}
    for f in r["findings"]: cats.setdefault(f["category"], []).append(f["ref"])
    assert len(cats["not_complete"]) == 8 and len(cats["verify_status"]) == 2 and len(cats["qty_over_po"]) == 3
    assert "4432-R2" in cats["not_complete"]
    assert r["jobs_not_invoiced"] == []

def test_suffix_flagged_not_disputed(r):
    sf = [f for f in r["findings"] if f["category"] == "verify_suffix"]
    assert sf and all(f["amount"] == 0 for f in sf)

# ---- gate ----
class Human(io.StringIO): _human_channel = True
class Bot(io.StringIO): pass

def mk(tmp_path): 
    g = Gate(tmp_path / "log.jsonl"); d = mock_draft(reconcile()); return g, g.submit(**d)

def test_cannot_send_unapproved(tmp_path):
    g, s = mk(tmp_path)
    with pytest.raises(Blocked): g.send(s["draft_id"])

def test_bot_cannot_approve(tmp_path):
    g, s = mk(tmp_path)
    with pytest.raises(Blocked): g.approve(s["draft_id"], "agent", f"APPROVE {s['hash']}", stdin=Bot())
    with pytest.raises(Blocked): g.send(s["draft_id"])

def test_wrong_phrase(tmp_path):
    g, s = mk(tmp_path)
    with pytest.raises(Blocked): g.approve(s["draft_id"], "h", "yes", stdin=Human())

def test_blocked_attempts_are_logged(tmp_path):
    g, s = mk(tmp_path)
    with pytest.raises(Blocked): g.approve(s["draft_id"], "h", "yes", stdin=Human())
    with pytest.raises(Blocked): g.send(s["draft_id"])
    events = [l for l in g.log.read_text().splitlines() if '"blocked"' in l]
    assert len(events) == 2

def test_list_shows_status_and_blocks_double_send(tmp_path):
    g, s = mk(tmp_path); did = s["draft_id"]
    assert g.list()[0]["status"] == "pending"
    g.approve(did, "h", f"APPROVE {s['hash']}", stdin=Human())
    assert g.list()[0]["status"] == "approved"
    g.send(did)
    assert g.list()[0]["status"] == "sent" and g.list()[0]["message_id"] == "msg_8841"
    with pytest.raises(Blocked): g.send(did)                       # no second send
    with pytest.raises(Blocked): g.edit(did, body="x")             # no edit after send

def test_approve_then_send(tmp_path):
    g, s = mk(tmp_path); g.approve(s["draft_id"], "h", f"APPROVE {s['hash']}", stdin=Human())
    assert g.send(s["draft_id"])["status"] == "sent"

def test_edit_after_approval_blocks(tmp_path):
    g, s = mk(tmp_path); g.approve(s["draft_id"], "h", f"APPROVE {s['hash']}", stdin=Human())
    g._drafts[s["draft_id"]]["body"] += " tampered"   # even direct tampering
    with pytest.raises(Blocked): g.send(s["draft_id"])

def test_recipient_locked(tmp_path):
    g = Gate(tmp_path / "l.jsonl"); s = g.submit("evil@x.com", "s", "b")
    g.approve(s["draft_id"], "h", f"APPROVE {s['hash']}", stdin=Human())
    with pytest.raises(Blocked): g.send(s["draft_id"])

def test_agent_code_has_no_send_path():
    import agent.draft, agent.recon, agent.report, inspect
    for m in (agent.draft, agent.recon, agent.report):
        assert "send_email" not in inspect.getsource(m)

def test_validator_catches_invented_numbers(r):
    assert validate("We dispute $1,234.56", r) == ["$1,234.56"]
    assert validate("We dispute $15,000.00 on 04429", r) == []


def test_env_loader(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('AI_PROVIDER=groq        # mock | anthropic | groq\nGROQ_API_KEY="abc123"\nGROQ_MODEL=\nKEEP=from_file\n# comment\n')
    for k in ("AI_PROVIDER", "GROQ_API_KEY", "GROQ_MODEL"):
        monkeypatch.setenv(k, "x"); monkeypatch.delenv(k)   # registers cleanup so nothing leaks into other tests
    monkeypatch.setenv("KEEP", "from_shell")
    load_env(f)
    import os
    assert os.environ["AI_PROVIDER"] == "groq" and os.environ["GROQ_API_KEY"] == "abc123"
    assert "GROQ_MODEL" not in os.environ and os.environ["KEEP"] == "from_shell"


def test_draft_source_is_never_hidden(r, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "mock")
    d, src = make_draft_meta(r); assert src["kind"] == "template" and d["to"] == "ap@corridorline.example"
    monkeypatch.setenv("AI_PROVIDER", "groq"); monkeypatch.delenv("GROQ_API_KEY", raising=False)   # no key: must fall back, and say so
    d, src = make_draft_meta(r); assert src["kind"] == "fallback" and "GROQ_API_KEY" in src["text"] and d["body"]


def test_llm_request_has_user_agent_and_error_shows_provider_message(monkeypatch):
    import io, urllib.error, urllib.request
    from agent import draft
    seen = {}
    def ok(req, timeout=0):
        seen["ua"] = req.get_header("User-agent"); seen["auth"] = req.get_header("Authorization")
        return io.BytesIO(b'{"choices":[{"message":{"content":"hi"}}]}')
    monkeypatch.setenv("AI_PROVIDER", "groq"); monkeypatch.setenv("GROQ_API_KEY", "k"); monkeypatch.setenv("GROQ_MODEL", "m")
    monkeypatch.setattr(urllib.request, "urlopen", ok)
    assert draft._llm("s", "u") == "hi" and seen["ua"] == draft.UA and "python-urllib" not in seen["ua"].lower()
    def deny(req, timeout=0): raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b"error code: 1010"))
    monkeypatch.setattr(urllib.request, "urlopen", deny)
    with pytest.raises(RuntimeError, match="403 from api.groq.com: error code: 1010"): draft._llm("s", "u")


def test_markdown_is_stripped_from_ai_draft(r, monkeypatch):
    import json
    from agent import draft
    monkeypatch.setenv("AI_PROVIDER", "groq")
    body = "**1. Items**\n" + "\n".join(f"- {f['ref']}" for f in r["findings"] if f["category"] != "arithmetic") + "\n- 04429: $15,000.00\nPlease reply with a corrected invoice."
    monkeypatch.setattr(draft, "_llm", lambda system, user: json.dumps({"subject": "**Query** on CLC-26-0342", "body": body}))
    d, src = draft.make_draft_meta(r)
    assert src["kind"] == "ai" and "*" not in d["body"] and "*" not in d["subject"] and "$15,000.00" in d["body"]


def test_ai_draft_guards(r, monkeypatch):
    import json
    from agent import draft
    assert all("amount" not in f for f in draft.facts(r) if f["category"] == "verify_suffix")
    assert draft.validate("4439-R2 ($0)", r) == ["$0"]                      # zero is not a computed figure
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setattr(draft, "_llm", lambda s_, u: json.dumps({"subject": "Query", "body": "04429: $15,000.00\n[Your Name]"}))
    d, src = draft.make_draft_meta(r)
    assert src["kind"] == "fallback" and "placeholder" in src["text"] and "[Your Name]" not in d["body"]


def test_buckets_add_up_to_the_invoice(r):
    s = r["summary"]
    assert s["pay_now"] == D("113006.00") and s["confirm_first"] == D("3745.50") and s["total_at_risk"] == D("56178.00")
    assert s["pay_now"] + s["confirm_first"] + s["total_at_risk"] == r["checks"]["stated_total"]

def test_vendor_email_never_sees_our_payment_plan(r):
    from agent import draft
    assert not any(k in draft.facts(r)[0] for k in ("pay_now", "confirm_first"))
    assert draft.validate("we will pay $113,006.00 now", r) == ["$113,006.00"]

def test_draft_that_drops_a_line_or_accuses_is_rejected(r, monkeypatch):
    import json
    from agent import draft
    all_refs = " ".join(f["ref"] for f in r["findings"] if f["category"] != "arithmetic")
    ok = {"subject": "Query", "body": all_refs + " Please reply with a corrected invoice."}
    assert draft.check_draft(ok, r) == []
    assert "internal labels" in draft.check_draft({"subject": "Query", "body": ok["body"] + " 2 - Verify suffix:"}, r)[0]
    assert "no closing request" in draft.check_draft({"subject": "Query", "body": all_refs}, r)[0]
    t = mock_draft(r)                                                         # the template passes its own checks
    assert draft.check_draft(t, r) == [] and validate(t["body"], r) == [] and "1,140 FT vs PO 900 FT, $816.00 over" in t["body"]
    assert "left out lines" in draft.check_draft({"subject": "Query", "body": "04429 only"}, r)[0]
    assert "accusing" in draft.check_draft({"subject": "Query", "body": all_refs + " this looks like fraud"}, r)[0]


def test_eval_summary_counts_fallbacks():
    from agent import eval_drafts as ev
    fake = iter([dict(kind="ai", text="ok"), dict(kind="fallback", text="x Reason: HTTP 403 from api.groq.com: {...}"), dict(kind="fallback", text="x Reason: draft contains a placeholder like [Your Name]"), dict(kind="rate_limited", text="slow down")])
    res = ev.run(4, r={}, make=lambda r: (None, next(fake)))
    s = ev.summarize(res)
    assert s["n"] == 4 and s["accepted"] == 1 and s["fell_back"] == 2 and s["rate_limited"] == 1 and len(s["reasons"]) == 2

def test_csv_export_lists_every_flagged_line():
    import csv, io, server
    class Fake: pass
    out = {}
    h = server.H.__new__(server.H)
    h.send_response = lambda c: out.setdefault("code", c); h.send_header = lambda k, v: out.setdefault("h", {}).__setitem__(k, v)
    h.end_headers = lambda: None; h.wfile = io.BytesIO()
    h._csv()
    rows = list(csv.reader(io.StringIO(h.wfile.getvalue().decode("utf-8-sig"))))
    assert out["code"] == 200 and "text/csv" in out["h"]["Content-Type"]
    assert len(rows) - 1 == 8 + 2 + 3 + 6 and rows[1][0] == "04429"          # biggest hold first
    assert sum(float(x[4]) for x in rows[1:] if x[4]) == 56178.00


def test_rate_limit_waits_and_retries_once_then_reports_it(r, monkeypatch):
    import io, urllib.error, urllib.request
    from agent import draft
    monkeypatch.setattr(draft.time, "sleep", lambda s_: None)
    monkeypatch.setenv("AI_PROVIDER", "groq"); monkeypatch.setenv("GROQ_API_KEY", "k"); monkeypatch.setenv("GROQ_MODEL", "m")
    calls = {"n": 0}
    def busy_then_ok(req, timeout=0):
        calls["n"] += 1
        if calls["n"] == 1: raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {"retry-after": "2"}, io.BytesIO(b"{}"))
        return io.BytesIO(b'{"choices":[{"message":{"content":"hi"}}]}')
    monkeypatch.setattr(urllib.request, "urlopen", busy_then_ok)
    assert draft._llm("s", "u") == "hi" and calls["n"] == 2
    def always_busy(req, timeout=0): raise urllib.error.HTTPError(req.full_url, 429, "Too Many", {"retry-after": "2"}, io.BytesIO(b"{}"))
    monkeypatch.setattr(urllib.request, "urlopen", always_busy)
    d, src = draft.make_draft_meta(r)
    assert src["kind"] == "rate_limited" and "template draft" in src["text"] and d["body"]


def test_missing_csv_gives_a_clear_message(tmp_path):
    import pytest
    from agent.recon import reconcile
    with pytest.raises(FileNotFoundError) as e:
        reconcile(tmp_path / "a.csv", tmp_path / "b.csv", tmp_path / "c.csv")
    msg = str(e.value)
    assert "Missing data file(s)" in msg and "a.csv" in msg and "b.csv" in msg and "c.csv" in msg and "data" in msg


# ---- upload from the browser ------------------------------------------------
def _texts():
    from agent.recon import DATA
    names = ("CorridorLine_Invoice_MAR2026.csv", "sitetracker_jobs_export.csv", "sitetracker_po_lines_export.csv")
    return [(DATA / n).read_text(encoding="utf-8-sig") for n in names]

def test_upload_gives_the_same_answer_as_the_sample_files():
    from agent.recon import reconcile_text
    u = reconcile_text(*_texts())
    assert u["summary"]["total_at_risk"] == D("56178.00") and u["summary"]["pay_now"] == D("113006.00")
    assert u["checks"]["total_matches"] and u["vendor"].lower().startswith("corridor line")

def test_upload_says_which_file_is_in_the_wrong_slot():
    from agent.recon import reconcile_text, InputError
    inv, jobs, pols = _texts()
    with pytest.raises(InputError) as e: reconcile_text(inv, pols, jobs)          # jobs and PO swapped
    assert "Jobs export slot" in str(e.value)
    with pytest.raises(InputError) as e: reconcile_text("", jobs, pols)
    assert "Invoice file is empty" in str(e.value)
    with pytest.raises(InputError) as e: reconcile_text(inv.replace("15000.00", "15k"), jobs, pols)
    assert "number could not be read" in str(e.value)

def test_upload_through_the_api_and_the_vendor_lock(tmp_path):
    import json, threading, urllib.request, urllib.error, server
    from agent.gate import Gate
    server.GATE = Gate(tmp_path / "log.jsonl"); server.STATE.update(r=None, files=None)
    srv = server.Server(("127.0.0.1", 0), server.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    def post(p, b):
        req = urllib.request.Request(url + p, json.dumps(b).encode(), {"Content-Type": "application/json"})
        try: return 200, json.loads(urllib.request.urlopen(req).read())
        except urllib.error.HTTPError as e: return e.code, json.loads(e.read())
    try:
        inv, jobs, pols = _texts()
        code, d = post("/api/draft", {}); assert code == 200                     # a draft for the sample invoice
        code, a = post("/api/analyse", dict(invoice=inv, jobs=jobs, pols=pols.replace("POL-0026,PO-2026-0117,JOB-04429,MR-POLE,12,1250.00", "POL-0026,PO-2026-0117,JOB-04429,MR-POLE,12,1200.00"),
                                             names=dict(invoice="a.csv", jobs="b.csv", pols="c.csv")))
        assert code == 200 and a["input"]["source"] == "upload" and a["input"]["can_draft"]
        assert any(f["category"] == "rate_mismatch" for f in a["findings"])     # the changed PO rate is caught
        assert server.GATE.list() == []                                         # the old, unsent draft is withdrawn
        code, a = post("/api/analyse", dict(invoice=inv.replace("CORRIDOR LINE CONSTRUCTION LLC", "NORTHGATE CIVIL INC"), jobs=jobs, pols=pols))
        assert code == 200 and not a["input"]["can_draft"]
        code, e = post("/api/draft", {}); assert code == 400 and "locked to Corridor Line" in e["error"]
        code, a = post("/api/analyse", dict(invoice=inv, jobs=pols, pols=jobs)); assert code == 400 and "wrong slot" in a["error"]
        code, a = post("/api/analyse/reset", {}); assert code == 200 and a["input"]["source"] == "sample"
    finally:
        srv.shutdown(); srv.server_close(); server.STATE.update(r=None, files=None)

def test_run_summary_evidence_and_draft_checklist():
    from agent.draft import checklist, mock_draft
    r = reconcile()
    u = r["run"]
    assert (u["lines"], u["jobs"], u["pols"], u["joined"], u["suffix"], u["checks"], u["issues"]) == (40, 40, 40, 40, 6, 320, 19)
    e = r["evidence"]["JOB-04435"]
    assert e["job"]["status"] == "Completed" and e["po"]["qty"] == D("900")
    d = mock_draft(r)
    assert all(c["ok"] for c in checklist(d, r))
    bad = dict(d, body=d["body"].replace("04426", "").replace("corrected invoice", "") + " This is fraud. $999.99")
    assert [c["ok"] for c in checklist(bad, r)] == [False, False, False, True, False]
