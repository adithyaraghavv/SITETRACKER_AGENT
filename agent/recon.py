"""Deterministic reconciliation. All dollar figures come from here, never from the LLM."""
import csv, re, tempfile, time
from decimal import Decimal as D
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
C = lambda x: D(str(x).replace(",", "").replace("$", "").strip())

def norm_ref(ref):
    """'04401', 'JOB-04401', '4432-R2' -> ('JOB-04432', 'R2' or '')"""
    m = re.match(r"\s*(?:JOB-)?0*(\d+)(?:-?(R\d+))?\s*$", ref, re.I)
    if not m: raise ValueError(f"unparseable job ref {ref!r}")
    return f"JOB-{int(m.group(1)):05d}", (m.group(2) or "").upper()

def load_invoice(path):
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    hdr = next(i for i, l in enumerate(lines) if l.startswith("Job Ref"))
    meta = {}
    for l in lines[:hdr]:
        p = next(csv.reader([l]), [])
        if len(p) >= 2 and p[0].strip(): meta[p[0].strip()] = p[1].strip()
    items, stated = [], None
    for r in csv.DictReader(lines[hdr:]):
        if r["Rate"].strip().upper() == "INVOICE TOTAL" or "TOTAL" in r["Rate"].upper() and not r["Job Ref"].strip():
            stated = C(r["Line Total"]); continue
        if not r["Job Ref"].strip(): continue
        jr, suffix = norm_ref(r["Job Ref"])
        items.append(dict(raw_ref=r["Job Ref"].strip(), job=jr, suffix=suffix, location=r["Location"],
                          item=r["Work Item"], desc=r["Description"], uom=r["UOM"],
                          qty=C(r["Qty"]), rate=C(r["Rate"]), total=C(r["Line Total"])))
    return meta, items, stated

def _by(path, key):
    return {r[key].strip(): r for r in csv.DictReader(open(path, encoding="utf-8-sig"))}

class InputError(ValueError):
    """The files the person chose cannot be read as an invoice / jobs export / PO lines export. The message is for the person."""

NEED = {"invoice": ["Job Ref", "Location", "Work Item", "Description", "UOM", "Qty", "Rate", "Line Total"],
        "jobs": ["sitetracker__Job_Number__c", "sitetracker__Job_Status__c", "sitetracker__Actual_End__c", "sitetracker__st_Job_Completion_Date__c"],
        "pols": ["sitetracker__st_Job__r.sitetracker__Job_Number__c", "sitetracker__Quantity__c", "sitetracker__Unit_Price__c", "Work_Item_Code__c"]}
LABEL = {"invoice": "Invoice", "jobs": "Jobs export", "pols": "PO lines export"}

def first_line(path):   # the vendor's name sits on the first line of its invoice
    return next((l.split(",")[0].strip() for l in Path(path).read_text(encoding="utf-8-sig").splitlines() if l.strip()), "")

def check_text(kind, text):
    if not text or not text.strip(): raise InputError(f"The {LABEL[kind]} file is empty.")
    lines = text.lstrip("\ufeff").splitlines()
    if kind == "invoice":
        i = next((i for i, l in enumerate(lines) if l.startswith("Job Ref")), None)
        head = next(csv.reader([lines[i]])) if i is not None else []
    else:
        head = next(csv.reader(lines[:1]), [])
    have = {h.strip() for h in head}
    miss = [c for c in NEED[kind] if c not in have]
    if miss: raise InputError(f"The file in the {LABEL[kind]} slot does not look like a {LABEL[kind]}: column '{miss[0]}' is missing. Is it in the wrong slot?")

def reconcile_text(invoice, jobs, pols):
    """Same analysis as reconcile(), from file text (what the browser uploads). Nothing is kept: the temp copies are deleted at once."""
    texts = {"invoice": invoice, "jobs": jobs, "pols": pols}
    for k, t in texts.items(): check_text(k, t)
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for name, t in zip(("invoice.csv", "jobs.csv", "pols.csv"), texts.values()):
            p = Path(d) / name; p.write_bytes(t.encode("utf-8")); paths.append(p)
        try: r = reconcile(*paths)
        except InputError: raise
        except ArithmeticError: raise InputError("A number could not be read. Check the Qty, Rate and Line Total columns of the invoice and the quantity and price columns of the PO file.")
        except (ValueError, KeyError, StopIteration) as e: raise InputError(f"These files could not be read: {e}")
    if r["checks"]["stated_total"] is None: raise InputError("The invoice has no INVOICE TOTAL row at the bottom, so there is nothing to tie the lines to.")
    if not r["items"]: raise InputError("The invoice has no lines under its Job Ref header.")
    return r

def reconcile(invoice=None, jobs=None, pols=None):
    invoice = invoice or DATA / "CorridorLine_Invoice_MAR2026.csv"
    jobs = jobs or DATA / "sitetracker_jobs_export.csv"
    pols = pols or DATA / "sitetracker_po_lines_export.csv"
    t0 = time.perf_counter()
    missing = [Path(x).name for x in (invoice, jobs, pols) if not Path(x).exists()]
    if missing:
        raise FileNotFoundError("Missing data file(s): " + ", ".join(missing) + f". Copy them from the exercise zip into {DATA} with exactly these names.")
    meta, items, stated = load_invoice(invoice)
    J = _by(jobs, "sitetracker__Job_Number__c")
    P = _by(pols, "sitetracker__st_Job__r.sitetracker__Job_Number__c")
    F = []  # findings
    n = 0   # how many individual checks ran, for the run summary on the page
    def add(cat, line, amount, why, **kw):
        F.append(dict(category=cat, job=line["job"], ref=line["raw_ref"], item=line["item"],
                      location=line["location"], amount=amount, why=why, **kw))
    sum_lines = sum((l["total"] for l in items), D(0))
    checks = {"stated_total": stated, "sum_of_lines": sum_lines, "total_matches": stated == sum_lines, "line_count": len(items)}
    for l in items:
        n += 2   # the line adds up; the job exists in Sitetracker
        if l["qty"] * l["rate"] != l["total"]:
            add("arithmetic", l, l["total"] - l["qty"] * l["rate"], f"qty x rate = {l['qty']*l['rate']} but line says {l['total']}")
        j, p = J.get(l["job"]), P.get(l["job"])
        if not j:
            add("unknown_job", l, l["total"], "Job not found in Sitetracker export"); continue
        n += 2   # status; a PO line exists
        st = j["sitetracker__Job_Status__c"]
        done = j["sitetracker__Actual_End__c"] or j["sitetracker__st_Job_Completion_Date__c"]
        if st != "Completed":
            if st == "In Progress" and done:
                add("verify_status", l, l["total"], f"Sitetracker says In Progress but has a completion date ({done}). Status and dates contradict each other.", status=st, done=done)
            else:
                add("not_complete", l, l["total"], f"Billed in full but Sitetracker status is {st}.", status=st)
        if not p:
            add("no_po_line", l, l["total"], "No PO line for this job"); continue
        n += 4   # quantity, rate, work item, suffix
        pq, pp = C(p["sitetracker__Quantity__c"]), C(p["sitetracker__Unit_Price__c"])
        if l["qty"] > pq:
            add("qty_over_po", l, (l["qty"] - pq) * l["rate"], f"Billed {l['qty']} {l['uom']} vs PO {pq}. Over by {l['qty']-pq}.", po_qty=pq, billed_qty=l["qty"], uom=l["uom"])
        if l["rate"] != pp:
            add("rate_mismatch", l, (l["rate"] - pp) * l["qty"], f"Rate {l['rate']} vs PO {pp}")
        if l["item"] != p["Work_Item_Code__c"]:
            add("item_mismatch", l, D(0), f"Work item {l['item']} vs PO {p['Work_Item_Code__c']}")
        if l["suffix"]:
            add("verify_suffix", l, D(0), f"Ref '{l['raw_ref']}' has a {l['suffix']} suffix: possible re-bill or rework. Check no earlier invoice already billed this job.")
    inv_jobs = {l["job"] for l in items}
    not_billed = sorted(set(J) - inv_jobs)
    by = lambda c: sum((f["amount"] for f in F if f["category"] == c), D(0))
    summary = dict(
        dispute=by("not_complete"), verify=by("verify_status"), overage=by("qty_over_po"),
        rate=by("rate_mismatch"))
    summary["total_at_risk"] = summary["dispute"] + summary["verify"] + summary["overage"] + summary["rate"]
    summary["pct_of_invoice"] = (summary["total_at_risk"] / stated * 100).quantize(D("0.1")) if stated else None
    # What to do with the money. HOLD = disputed above. CONFIRM FIRST = the part of -R2 (possible re-bill) lines not already held.
    held = {}
    for f in F:
        if f["category"] in ("not_complete", "verify_status", "qty_over_po", "rate_mismatch"): held[f["job"]] = held.get(f["job"], D(0)) + f["amount"]
    suffix_jobs = {f["job"] for f in F if f["category"] == "verify_suffix"}
    summary["confirm_first"] = sum((max(l["total"] - held.get(l["job"], D(0)), D(0)) for l in items if l["job"] in suffix_jobs), D(0))
    summary["pay_now"] = sum_lines - summary["total_at_risk"] - summary["confirm_first"]
    # The Sitetracker records behind each line, so a person can see the evidence for every finding.
    ev = {}
    for l in items:
        j, p = J.get(l["job"]), P.get(l["job"])
        ev[l["job"]] = dict(
            job=j and dict(number=j["sitetracker__Job_Number__c"], status=j["sitetracker__Job_Status__c"], start=j.get("sitetracker__Scheduled_Start__c", ""),
                           end=j["sitetracker__Actual_End__c"], done=j["sitetracker__st_Job_Completion_Date__c"]),
            po=p and dict(line=p.get("Name", ""), po=p.get("sitetracker__st_Purchase_Order__r.Name", ""), item=p["Work_Item_Code__c"],
                          qty=C(p["sitetracker__Quantity__c"]), price=C(p["sitetracker__Unit_Price__c"]), amount=C(p["sitetracker__Amount__c"]) if p.get("sitetracker__Amount__c") else None))
    run = dict(lines=len(items), jobs=len(J), pols=len(P), joined=sum(1 for l in items if l["job"] in J and l["job"] in P),
               suffix=sum(1 for l in items if l["suffix"]), checks=n, issues=len(F), ms=round((time.perf_counter() - t0) * 1000, 1))
    return dict(vendor=first_line(invoice), meta=meta, checks=checks, findings=F, summary=summary, jobs_not_invoiced=not_billed, items=items, evidence=ev, run=run)

def money(x): return f"${D(x):,.2f}"
