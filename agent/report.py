from .recon import money
ORDER = [("not_complete", "DISPUTE: billed, but work not complete in Sitetracker"),
         ("verify_status", "VERIFY: status contradicts dates"),
         ("qty_over_po", "DISPUTE: quantity above PO"),
         ("rate_mismatch", "DISPUTE: rate differs from PO"),
         ("verify_suffix", "VERIFY: -R2 style refs (possible re-bill)"),
         ("arithmetic", "Arithmetic errors"), ("unknown_job", "Unknown jobs"), ("no_po_line", "No PO line")]

def render(r):
    s, c, m = r["summary"], r["checks"], r["meta"]
    out = [f"# Reconciliation: {m.get('Invoice No','?')} vs {m.get('PO Reference','?')}", "",
           f"Invoice total {money(c['stated_total'])}. Line sum {money(c['sum_of_lines'])} ({'matches' if c['total_matches'] else 'DOES NOT MATCH'}). {c['line_count']} lines.", "",
           f"**{money(s['total_at_risk'])} ({s['pct_of_invoice']}% of the invoice) should not be paid as billed.**",
           f"- Not complete in Sitetracker: {money(s['dispute'])}",
           f"- Status vs dates contradiction, needs a field check: {money(s['verify'])}",
           f"- Quantity billed above PO: {money(s['overage'])}", ""]
    for cat, title in ORDER:
        fs = [f for f in r["findings"] if f["category"] == cat]
        if not fs: continue
        out += [f"## {title}", "", "| Ref | Site | Amount | Why |", "|---|---|---:|---|"]
        out += [f"| {f['ref']} | {f['location']} | {money(f['amount'])} | {f['why']} |" for f in fs]
        out.append("")
    out.append("_Decision support only. A person decides what to dispute. Figures are computed by code from the three exports, not by the AI._")
    return "\n".join(out)
