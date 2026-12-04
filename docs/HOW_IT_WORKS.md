# How it works

What the agent does at each step, the rules it applies, and why it was built this way.

## The flow

    3 CSV files
       │
       ▼
    1. Read and match        agent/recon.py     plain code
       │
       ▼
    2. Check every line      agent/recon.py     plain code, exact decimals
       │
       ▼
    3. Add up the money      agent/recon.py     plain code
       │
       ├──► Analysis page, CSV export, terminal report
       │
       ▼
    4. Write the email       agent/draft.py     template, or AI wording checked by code
       │
       ▼
    5. Person approves       agent/gate.py      Approval page, tied to the exact text
       │
       ▼
    6. Send                  agent/gate.py      the stub send_email, logged

The AI appears in one place only: the wording in step 4. Everything that decides money is plain code.

## Step 1: Read and match

| File | From | What we use it for |
|---|---|---|
| Invoice | Corridor Line | What they are billing: ref, quantity, rate, line total, stated total |
| Jobs export | Sitetracker | Whether the work happened: status, actual end date, completion date |
| PO lines export | Sitetracker | What was agreed: quantity and unit price per job |

The invoice is the claim being tested. The two Sitetracker files are the record it is tested against.

The refs do not match as written. The invoice says `04401` or `4432-R2`; Sitetracker says `JOB-04401`. One function (`norm_ref`) turns all of them into `JOB-04401` and keeps the suffix (`R2`) separately. After that all 40 lines join to both Sitetracker files.

## Step 2: The checks

For every invoice line:

| Check | Rule | Category | Counted as |
|---|---|---|---|
| Is the work done? | Sitetracker status is not Completed | `not_complete` | Hold, full line amount |
| Does Sitetracker agree with itself? | Status is In Progress but there is an end or completion date | `verify_status` | Hold, full line amount, but worded as "please confirm" |
| Within the PO quantity? | Billed quantity above PO quantity | `qty_over_po` | Hold, only the extra quantity × rate |
| Agreed price? | Billed rate differs from PO price | `rate_mismatch` | Hold, the difference × quantity |
| Possible re-bill? | Ref has a suffix like `-R2` | `verify_suffix` | Confirm first. Not disputed. |
| Does the line add up? | Quantity × rate differs from the line total | `arithmetic` | Shown, not counted |
| Known job? | No Sitetracker job or no PO line for the ref | `unknown_job`, `no_po_line` | Shown, not counted |
| Same work item? | Work item code differs from the PO | `item_mismatch` | Shown, not counted |

The invoice also has to add up: the sum of the 40 lines is compared with the stated total ($172,929.50; they match).

**These rules are our assumptions.** The brief gave no billing rules. "Only Completed work is payable" is the simplest fair rule; a contract that allows progress billing would change it. The rules are short and live in one function, `reconcile()`, so they are easy to change.

## Step 3: The money

| Figure | How it is worked out | This invoice |
|---|---|---|
| Not done | Sum of `not_complete` lines | $40,052.00 |
| Needs a check | Sum of `verify_status` lines | $10,472.50 |
| Over the PO | Sum of the extra quantity on `qty_over_po` lines | $5,653.50 |
| **Hold** (total at risk) | The three above, plus any rate differences | **$56,178.00 (32.5%)** |
| **Confirm first** | The part of `-R2` lines not already held | **$3,745.50** |
| **Pay now** | Invoice total − hold − confirm first | **$113,006.00** |

Hold + confirm first + pay now = the invoice total. A test checks that.

All arithmetic uses Python `Decimal`, so there is no floating-point rounding. The figures were also recomputed by a separate script that used none of this code, and they matched.

The payment plan (pay now, confirm first, percentage) is for Riverton only. It is never given to the AI and never appears in the vendor email.

## Step 4: The email

**Template mode** (default, `AI_PROVIDER=mock`): code builds the email from the findings.

**AI mode** (`groq` or `anthropic`): the model gets the instructions in [PROMPT.txt](../PROMPT.txt) and a short list of findings (ref, site, reason, status, dates, quantities, amount). It does not get the CSV files and does not get the payment plan. It returns a subject and body.

Both produce the same layout:
1. Greeting and a short opening: we checked the invoice against our job records; the other lines are not held up.
2. Up to four sections in plain English, each with one clear ask: not complete; above the PO; our records conflict; please confirm these are not repeat billing.
3. A closing request and the sign-off.

**Code checks every AI draft before anyone sees it.** It is rejected, and the template is used instead, if it:
- contains a dollar figure the code did not compute (zero is not allowed either),
- leaves out any flagged job ref,
- uses accusing words (fraud, double-billing, overcharging, ...),
- uses our internal labels (like "verify suffix") the vendor would not understand,
- has no closing request telling the vendor what to send,
- has a placeholder like `[Your Name]`.

Markdown is stripped. The page always says whether the AI or the template wrote the draft, and why a fallback happened.

**Measured:** two runs of 10 drafts each with Groq `openai/gpt-oss-120b`: 10 of 10 passed every check both times (`python -m agent.eval_drafts 10`).

## Step 5 and 6: The approval gate

The brief's one hard rule: nothing is sent without a person approving that specific message, and the agent must not be able to get around it.

How that is enforced, in `agent/gate.py`:

1. **The agent code has no path to send.** `send_email` exists only inside the gate. A test scans the agent code and fails if anything else mentions it.
2. **Approval is tied to the exact message.** The gate takes a SHA-256 fingerprint of recipient + subject + body. Approving means confirming that fingerprint. Change one character and the fingerprint changes, so the old approval no longer matches.
3. **Send checks the fingerprint again** at the moment of sending. No match, no send.
4. **The recipient is locked** to `ap@corridorline.example`. Any other address is refused.
5. **A person must be present.** In the terminal, approval needs a real keyboard; piped input is refused. On the web, only the Approval page's buttons approve.
6. **Writing and approving are on separate pages.** The Analysis page has no approve or send button.
7. **No second send.** A sent draft cannot be edited or sent again.
8. **Everything is logged** to `out/send_log.jsonl`: drafted, edited (approval cleared), approved, rejected, blocked (with the reason), sent.

Tests try each way around it: no person, wrong approval code, edit after approval, tampering, wrong recipient, sending twice.

**Honest gap:** there is no login. Anyone who can open the Approval page can approve. In production the approver would sign in (Sitetracker or Slack identity) and the gate would record who. The fingerprint logic stays the same.

## The local API

`server.py`, Python standard library only. The pages call it.

| Method and path | What it does |
|---|---|
| `GET /health` | Is the server up |
| `GET /api/analysis` | Findings, summary, plan, every line, the Sitetracker job and PO line behind each line, and the run counts |
| `GET /api/export.csv` | The dispute list as CSV |
| `GET /api/drafts` | Drafts with status (pending, approved, sent) and the checks each one passes |
| `GET /api/log` | Last 20 log events |
| `POST /api/analyse` | Analyse three uploaded files (`invoice`, `jobs`, `pols` as text) |
| `POST /api/analyse/reset` | Go back to the sample files in `data/` |
| `POST /api/draft` | Write a draft for the current analysis |
| `POST /api/edit` | Save edits (clears any approval) |
| `POST /api/approve` | Approve a draft by its fingerprint |
| `POST /api/reject` | Reject and remove a draft |
| `POST /api/send` | Send an approved draft through the gate |

Drafts and uploaded analyses are kept in memory, so run one server instance.

## Why it is built this way

- **A fixed pipeline, not a free-roaming agent.** The steps are always the same, so the money is always right. An AI that chooses its own steps adds risk and no value here.
- **The AI writes words, never numbers.** Numbers come from code and are checked again in the AI's output.
- **Verify, never accuse.** Where our own data is unclear (`-R2`, status vs dates), the email asks. It never says fraud.
- **Standard library only.** Nothing to install, nothing to break on a prospect's laptop.
- **Local, not deployed.** The data is marked confidential.

## Limits

- Reads CSV exports, not live Sitetracker.
- One vendor: the recipient lock allows only Corridor Line.
- One invoice layout (the columns in the [user guide](USER_GUIDE.md#7-check-a-different-invoice)).
- The email covers the four sections above. Rate differences and unmatched lines are shown on the page but not written into the email yet; the page says so.
- No login on the Approval page.
- Drafts live in memory; a restart clears them.
