# Written note

## What I found
$56,178.00 (32.5%) of the $172,929.50 invoice should not be paid as billed.
- $40,052.00 on 8 lines Sitetracker does not show as done (biggest: 04429 $15,000 still In Progress, 04427 $8,410 Scheduled, 04430 $4,450 Unassigned, 04438 $1,830 Cancelled).
- $10,472.50 on 04433 and 04434: In Progress but with completion dates. I ask for evidence. I do not accuse.
- $5,653.50 of quantity above the PO on 04435, 04436, 04437.
- Six "-R2" refs to confirm are not re-bills.
- Plan: pay now $113,006.00, confirm first $3,745.50 (the -R2 lines not already held), hold $56,178.00. I did not say "pay everything else": paying the -R2 lines before checking would defeat the check.

## Assumptions (the brief left these open)
- Only Completed work is payable. A contract that allows progress billing would change this rule.
- "In Progress" with a completion date is a data conflict, so we ask for evidence, not dispute.
- A "-R2" ref may be a re-bill or new work. We ask before paying; we do not dispute it.
- The recipient is Corridor Line's AP address only. Approval means one person ticking "I have read this" and clicking Approve.

The rules live in one function, `reconcile()`, so they are easy to change.

## What broke and what changed
- Invoice refs like "4432-R2" and "04401" did not match "JOB-04432". One normaliser fixed it; all 40 lines join.
- I first called 04433/04434 "not done". The data contradicts itself, so they became "verify".
- First gate idea was "agent asks, human clicks". Too weak: the agent could still call send. Now the agent code has no path to `send_email`, and approval is bound to a SHA-256 of the exact recipient, subject and body. Any edit voids it. Blocked attempts are logged.
- Approval moved to a separate page, so the person who writes the draft is not the one who approves it.
- The first real LLM run (Groq) failed in useful ways, each now handled: a blocked user agent (403), a retired model name (404), markdown in a plain-text email, "($0)" for -R2 lines, a "[Your Name]" placeholder, a free-tier rate limit (429), and drafts that read like an internal report. Fixes are in the prompt and in code checks; any failed AI draft falls back to the template, and the page says why.
- The first pages showed the answer but not the reasoning. I added a run log with real counts, an evidence panel per line (invoice, job and PO line side by side), the checks each draft passed, and "approval void" / receipt screens. The gate itself did not change.

## What I stubbed and why
- `send_email`: the provided stub, always "sent". Real sending adds nothing to the demo and risks a real email.
- Data: the three CSVs, no live Sitetracker API. They are confidential, so they are not in the repo.
- Approval UI: two local pages, no login. Real product: an Approve button in Sitetracker or Slack with a real identity. The hash logic stays the same.
- Drafts are held in memory; not deployed, so no confidential data sits on a server.
- Not an open-ended tool-calling agent: the steps are fixed and only the wording uses the LLM, so the money is always right.

## Next, with another day
- Live Sitetracker pull; check -R2 jobs against past invoices; photo/closeout evidence check.
- Approval in Slack/Teams with real identity and a persistent audit trail.
- Batch of invoices and a one-page VP summary; a vendor list so the recipient lock works for more than one vendor.

## Never build
- Auto-send, an LLM that does the dollar maths, or "auto-approve under $X". The value is that a person stays accountable.
- Fraud language toward the vendor. We ask for evidence.

## Where AI was used and how I checked it
- Claude (Claude Code) helped plan and write the code, tests and docs. I ran and read it on my own machine.
- The email wording can come from a Groq model (`openai/gpt-oss-120b`). It only writes wording.
- Checks:
  - I recomputed the totals in a separate script using only the csv module and none of the agent's code. They match.
  - 31 pytest tests, including approval bypass attempts (bot input, wrong phrase, edit after approval, tampering, wrong recipient, second send) and a check that agent code has no send path.
  - Code rejects any AI draft that has a dollar figure the code did not compute, a placeholder, markdown, accusing words, internal labels, a missing flagged line or no closing request. The payment plan is never given to the model.
  - `python -m agent.eval_drafts 10`: 10 of 10 drafts passed every check, before and after the prompt rewrite (3.2 to 4.4 seconds each after it). A small sample on one invoice, so it shows the checks work, not that the model is always right.
- The AI draft is still only a draft. A person approves it before anything is sent.
