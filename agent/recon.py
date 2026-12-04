"""Deterministic reconciliation. All dollar figures come from here, never from the LLM."""
import csv, re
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

def reconcile(invoice=None, jobs=None, pols=None):
    invoice = invoice or DATA / "CorridorLine_Invoice_MAR2026.csv"
    jobs = jobs or DATA / "sitetracker_jobs_export.csv"
    pols = pols or DATA / "sitetracker_po_lines_export.csv"
    missing = [Path(x).name for x in (invoice, jobs, pols) if not Path(x).exists()]
    if missing:
        raise FileNotFoundError("Missing data file(s): " + ", ".join(missing) + f". Copy them from the exercise zip into {DATA} with exactly these names.")
    meta, items, stated = load_invoice(invoice)
    J = _by(jobs, "sitetracker__Job_Number__c")
    P = _by(pols, "sitetracker__st_Job__r.sitetracker__Job_Number__c")
    F = []  # findings
    def add(cat, line, amount, why, **kw):
        F.append(dict(category=cat, job=line["job"], ref=line["raw_ref"], item=line["item"],
                      location=line["location"], amount=amount, why=why, **kw))
    sum_lines = sum((l["total"] for l in items), D(0))
    checks = {"stated_total": stated, "sum_of_lines": sum_lines, "total_matches": stated == sum_lines, "line_count": len(items)}
    for l in items:
        if l["qty"] * l["rate"] != l["total"]:
            add("arithmetic", l, l["total"] - l["qty"] * l["rate"], f"qty x rate = {l['qty']*l['rate']} but line says {l['total']}")
        j, p = J.get(l["job"]), P.get(l["job"])
        if not j:
            add("unknown_job", l, l["total"], "Job not found in Sitetracker export"); continue
        st = j["sitetracker__Job_Status__c"]
        done = j["sitetracker__Actual_End__c"] or j["sitetracker__st_Job_Completion_Date__c"]
        if st != "Completed":
            if st == "In Progress" and done:
                add("verify_status", l, l["total"], f"Sitetracker says In Progress but has a completion date ({done}). Status and dates contradict each other.", status=st)
            else:
                add("not_complete", l, l["total"], f"Billed in full but Sitetracker status is {st}.", status=st)
        if not p:
            add("no_po_line", l, l["total"], "No PO line for this job"); continue
        pq, pp = C(p["sitetracker__Quantity__c"]), C(p["sitetracker__Unit_Price__c"])
        if l["qty"] > pq:
            add("qty_over_po", l, (l["qty"] - pq) * l["rate"], f"Billed {l['qty']} {l['uom']} vs PO {pq}. Over by {l['qty']-pq}.", po_qty=pq, billed_qty=l["qty"])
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
    return dict(meta=meta, checks=checks, findings=F, summary=summary, jobs_not_invoiced=not_billed, items=items)

def money(x): return f"${D(x):,.2f}"
