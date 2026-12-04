"""Drafting. Mock = template. Real LLM (AI_PROVIDER=anthropic|groq) writes the prose, then code checks it."""
import json, os, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from .recon import money

PROMPT = (Path(__file__).resolve().parent.parent / "prompts" / "system_prompt.txt")
TO = "ap@corridorline.example"
def can_draft(r):   # the recipient is locked to Corridor Line, so an invoice from another vendor must not get an email written to them
    return "corridor line" in (r.get("vendor") or "").lower()

def load_env(path):
    """Tiny .env reader (standard library only). Real environment variables win; blank values are ignored."""
    path = Path(path)
    if not path.exists(): return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line: continue
        k, v = line.split("=", 1)
        v = re.split(r"\s+#", v.strip(), maxsplit=1)[0].strip().strip('"').strip("'")
        if k.strip() and v: os.environ.setdefault(k.strip(), v)

load_env(Path(__file__).resolve().parent.parent / ".env")

INTERNAL = ("pct_of_invoice", "pay_now", "confirm_first")   # our own payment plan is never part of a vendor email
BANNED = ("fraud", "double-bill", "double bill", "overcharg", "dishonest", "false claim", "steal")

def check_draft(d, r):
    """Content rules the model can break. Returns a list of problems (empty = fine)."""
    text = d["body"] + " " + d["subject"]
    refs = [f["ref"] for f in r["findings"] if f["category"] in ("not_complete", "verify_status", "qty_over_po", "verify_suffix")]
    bad = []
    if (missing := sorted({x for x in refs if x not in text})): bad.append(f"left out lines {missing}")
    if (words := [w for w in BANNED if w in text.lower()]): bad.append(f"accusing wording {words}")
    return bad

def facts(r):
    out = []
    for f in r["findings"]:
        if f["category"] not in ("not_complete", "verify_status", "qty_over_po", "verify_suffix"): continue
        d = dict(ref=f["ref"], site=f["location"], category=f["category"], why=f["why"])
        if f["category"] != "verify_suffix": d["amount"] = str(f["amount"])   # -R2 lines carry no counted amount, so the model must not quote one
        out.append(d)
    return out

def mock_draft(r):
    m, s = r["meta"], r["summary"]
    L = [f"Hello,", "",
         f"We are reviewing invoice {m.get('Invoice No')} (PO {m.get('PO Reference')}) against our job records and need your help with the lines below before we can release payment.", ""]
    nc = [f for f in r["findings"] if f["category"] == "not_complete"]
    if nc:
        L.append(f"1) Lines billed in full where our records do not show the work completed ({money(s['dispute'])}):")
        L += [f"   - {f['ref']} ({f['location']}): {money(f['amount'])}. Our status: {f['status']}." for f in nc]; L.append("")
    vs = [f for f in r["findings"] if f["category"] == "verify_status"]
    if vs:
        L.append(f"2) Lines where our status and dates disagree; please send completion evidence ({money(s['verify'])}):")
        L += [f"   - {f['ref']} ({f['location']}): {money(f['amount'])}." for f in vs]; L.append("")
    q = [f for f in r["findings"] if f["category"] == "qty_over_po"]
    if q:
        L.append(f"3) Quantities above the PO ({money(s['overage'])} over). Please send the change order or support:")
        L += [f"   - {f['ref']}: billed {f['billed_qty']} vs PO {f['po_qty']}, {money(f['amount'])} over." for f in q]; L.append("")
    sf = [f for f in r["findings"] if f["category"] == "verify_suffix"]
    if sf:
        L.append("4) Please confirm these -R2 refs are not re-bills of work already invoiced: " + ", ".join(f["ref"] for f in sf) + ".")
        L.append("")
    L += ["Please reply with a corrected invoice or supporting documents. Undisputed lines are not affected by this note.", "", "Thank you,", "Accounts Payable, Riverton Broadband Partners"]
    return dict(to=TO, subject=f"Invoice {m.get('Invoice No')}: clarification needed on {len(nc)+len(vs)+len(q)} lines", body="\n".join(L))

UA = "invoice-agent/1.0"   # Groq is behind Cloudflare, which blocks the default Python-urllib user agent with a 403

class RateLimited(RuntimeError):
    def __init__(self, msg, wait): super().__init__(msg); self.wait = wait

def _post(url, headers, payload, _retry=True):
    req = urllib.request.Request(url, method="POST", data=json.dumps(payload).encode(), headers={**headers, "content-type": "application/json", "user-agent": UA})
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:   # show the provider's own message, never the key
        body = e.read().decode("utf-8", "replace")
        if e.code == 429:                 # free tiers allow only a few thousand tokens a minute: wait as told, retry once
            m = re.search(r"try again in ([\d.]+)(ms|s)", body)
            wait = float(e.headers.get("retry-after") or (float(m.group(1)) / (1000 if m.group(2) == "ms" else 1) if m else 20))
            if _retry and wait <= 30:
                time.sleep(wait + 1); return _post(url, headers, payload, False)
            raise RateLimited(f"The provider's tokens-per-minute limit was hit. Wait about {int(wait) + 1} seconds and try again.", wait) from None
        raise RuntimeError(f"HTTP {e.code} from {urllib.parse.urlparse(url).netloc}: {body[:200]}") from None

def _llm(system, user):
    p = os.getenv("AI_PROVIDER", "mock")
    if p == "anthropic":
        j = _post("https://api.anthropic.com/v1/messages", {"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                  {"model": os.environ["CLAUDE_MODEL"], "max_tokens": 1500, "system": system, "messages": [{"role": "user", "content": user}]})
        return j["content"][0]["text"]
    if p == "groq":
        j = _post("https://api.groq.com/openai/v1/chat/completions", {"authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                  {"model": os.environ["GROQ_MODEL"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        return j["choices"][0]["message"]["content"]
    raise RuntimeError("mock")

def validate(body, r):
    """Every $ amount in an LLM draft must be a figure the code computed. Otherwise reject."""
    allowed = {money(f["amount"]) for f in r["findings"] if f["amount"]} | {money(v) for k, v in r["summary"].items() if k not in INTERNAL and v} | {money(r["checks"]["stated_total"])}   # zero is not an allowed figure
    bad = [a for a in re.findall(r"\$[\d,]+(?:\.\d\d)?", body) if money(a.replace("$", "").replace(",", "")) not in allowed]
    return bad

def make_draft_meta(r):
    """Returns (draft, source). source tells the person how the draft was written, so a silent fallback is never hidden."""
    prov = os.getenv("AI_PROVIDER", "mock")
    if prov == "mock": return mock_draft(r), dict(kind="template", text="Template draft. No AI was used.")
    try:
        system = PROMPT.read_text()
        out = _llm(system, json.dumps(dict(invoice=r["meta"], summary={k: str(v) for k, v in r["summary"].items() if k not in INTERNAL}, findings=facts(r))))
        j = json.loads(re.search(r"\{.*\}", out, re.S).group(0))
        j["body"], j["subject"] = (re.sub(r"\*\*|__|^#+\s*", "", j[k], flags=re.M).strip() for k in ("body", "subject"))   # no markdown in an email
        if re.search(r"\[[^\]]+\]", j["body"] + j["subject"]): raise ValueError("draft contains a placeholder like [Your Name]")
        bad = validate(j["body"], r)
        if bad: raise ValueError(f"LLM used figures the code did not compute: {bad}")
        if (problems := check_draft(j, r)): raise ValueError("; ".join(problems))
        return dict(to=TO, subject=j["subject"], body=j["body"]), dict(kind="ai", text=f"Written by AI ({prov}). Every dollar figure was checked against the code's numbers.")
    except RateLimited as e:
        print(f"[warn] LLM rate limited ({e}); using template draft")
        return mock_draft(r), dict(kind="rate_limited", text=f"The AI is rate limited right now, so this is the template draft. {e}")
    except Exception as e:
        print(f"[warn] LLM draft failed ({e}); using template draft")
        why = f"{e.args[0]} is not set. Add it to .env and restart." if isinstance(e, KeyError) else str(e)[:140]
        return mock_draft(r), dict(kind="fallback", text=f"The AI draft was rejected, so this is the template draft. Reason: {why}")

def make_draft(r): return make_draft_meta(r)[0]
