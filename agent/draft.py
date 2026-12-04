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
LABELS = ("not_complete", "qty_over_po", "verify_status", "verify_suffix", "verify suffix", "verify status", "status mismatch")
BANNED = ("fraud", "double-bill", "double bill", "overcharg", "dishonest", "false claim", "steal")

def check_draft(d, r):
    """Content rules the model can break. Returns a list of problems (empty = fine)."""
    text = d["body"] + " " + d["subject"]
    refs = [f["ref"] for f in r["findings"] if f["category"] in ("not_complete", "verify_status", "qty_over_po", "verify_suffix")]
    bad = []
    if (missing := sorted({x for x in refs if x not in text})): bad.append(f"left out lines {missing}")
    if (words := [w for w in BANNED if w in text.lower()]): bad.append(f"accusing wording {words}")
    if (labels := [w for w in LABELS if w in text.lower()]): bad.append(f"internal labels the vendor would not understand {labels}")
    if "corrected invoice" not in d["body"].lower(): bad.append("no closing request telling the vendor what to send")
    return bad

def checklist(d, r):
    """The checks shown next to a draft on both pages, as (label, passed). Same rules check_draft and validate apply to an AI draft."""
    text = d["body"] + " " + d["subject"]
    refs = sorted({f["ref"] for f in r["findings"] if f["category"] in ("not_complete", "verify_status", "qty_over_po", "verify_suffix")})
    return [dict(label="Every dollar figure computed by code", ok=not validate(d["body"], r)),
            dict(label=f"All {len(refs)} flagged refs included", ok=all(x in text for x in refs)),
            dict(label="No accusing language", ok=not any(w in text.lower() for w in BANNED)),
            dict(label="Plain words, no internal labels", ok=not any(w in text.lower() for w in LABELS)),
            dict(label="Ends with a clear request", ok="corrected invoice" in d["body"].lower())]

def facts(r):
    out = []
    for f in r["findings"]:
        if f["category"] not in ("not_complete", "verify_status", "qty_over_po", "verify_suffix"): continue
        d = dict(ref=f["ref"], site=f["location"], category=f["category"], why=f["why"])
        for k in ("status", "done", "billed_qty", "po_qty", "uom"):
            if f.get(k) not in (None, ""): d[k] = str(f[k])
        if f["category"] != "verify_suffix": d["amount"] = str(f["amount"])   # -R2 lines carry no counted amount, so the model must not quote one
        out.append(d)
    return out

def mock_draft(r):
    """The no-AI draft. Same layout the prompt asks the model for, so both read the same to the vendor."""
    m = r["meta"]; F = lambda c: [f for f in r["findings"] if f["category"] == c]
    nc, q, vs, sf = F("not_complete"), F("qty_over_po"), F("verify_status"), F("verify_suffix")
    L = ["Hello Corridor Line Accounts Payable team,", "",
         f"We checked invoice {m.get('Invoice No')} (purchase order {m.get('PO Reference')}) against our job records. The lines below need a correction or supporting documents before we can pay them. The other lines on the invoice are not held up by this note.", ""]
    n = 0
    def sec(title, rows, ask):
        nonlocal n; n += 1
        L.extend([f"{n}. {title}"] + [f"   {x}" for x in rows] + [f"   {ask}", ""])
    if nc: sec("Billed in full, but our records do not show the work as complete",
               [f"{f['ref']}  {f['status']}, {money(f['amount'])}" for f in nc], "Please send a corrected invoice, or proof the work was finished.")
    if q: sec("Quantity above the purchase order",
              [f"{f['ref']}  billed {f['billed_qty']:,} {f.get('uom', '')} vs PO {f['po_qty']:,} {f.get('uom', '')}, {money(f['amount'])} over".replace("  vs", " vs").replace(" ,", ",") for f in q],
              "Please send the approved change order, or bill the PO quantity.")
    if vs: sec("Our records conflict, so please help us confirm",
               [f"{f['ref']}  marked {f['status']} but dated complete {f.get('done', '')}, {money(f['amount'])}" for f in vs],
               "Please send completion evidence, for example closeout photos or a sign-off.")
    if sf: sec("Please confirm these are not repeat billing", [", ".join(f["ref"] for f in sf)],
               "These carry an -R2 suffix. Please confirm they were not billed on an earlier invoice.")
    L += ["Please reply with a corrected invoice or the documents above.", "", "Thank you,", "Accounts Payable, Riverton Broadband Partners"]
    return dict(to=TO, subject=f"Invoice {m.get('Invoice No')}: lines that need your input before payment", body="\n".join(L))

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
        j["body"], j["subject"] = (re.sub(r"\*\*|__|^#+\s*", "", j[k], flags=re.M).replace("\u2011", "-").replace("\u2010", "-").strip() for k in ("body", "subject"))   # no markdown in an email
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
