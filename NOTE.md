# Written note

## What broke and what changed
- First pass trusted the invoice refs. "4432-R2" and "04401" did not match "JOB-04432". I added one normaliser; all 40 lines now join.
- I first treated "In Progress with a completion date" (04433, 04434) as not done. The data contradicts itself, so I split it out as VERIFY ($10,472.50) instead of telling the vendor the work wasn't done.
- First gate idea was "agent asks, human clicks". Too weak: the agent could still call send. Now the agent code has no path to send_email at all, and approval is tied to a hash of the exact message.

## What I stubbed and why
- send_email: the provided stub, always "sent".
- Approval UI: a terminal prompt. Real product = approve button in Slack/Sitetracker. Same hash logic.
- Data: three CSV files, no live Sitetracker API.
- Real LLM mode is written but I did not run it (no key in my build environment). Mock mode and all 19 tests ran.
- Not an open-ended tool-calling agent: the steps are fixed, only the drafting uses the LLM. I chose that so the numbers are always right.

## Next, with another day
- Live Sitetracker API pull; check -R2 jobs against past invoices (needs invoice history); photo/closeout evidence check.
- Approval inside Slack/Teams with an audit trail; edit-in-place draft.
- Multi-invoice batch and a one-page VP summary.
## Never build
- Auto-send, or an LLM that does the dollar maths, or "auto-approve under $X". The value is that a person stays accountable.
- Accusing the vendor of fraud in text. We ask for evidence.

## Where AI was used and how I checked it
- Claude helped plan and write the code and docs.
- I checked by: independently recomputing totals in a separate script (line sum = $172,929.50 = stated total; 13 lines not complete = $50,524.50 of which $40,052.00 firm and $10,472.50 conflicting; 3 quantity overages = $5,653.50), 13 pytest tests incl. approval bypass attempts (bot stdin, wrong phrase, edit after approval, tampering, wrong recipient), and a check that LLM drafts may only contain dollar figures the code computed.
