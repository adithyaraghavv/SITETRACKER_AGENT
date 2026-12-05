# Written note

## What I found
$56,178.00 (32.5%) of the $172,929.50 invoice should not be paid as billed.
- $40,052.00 on 8 lines Sitetracker does not show as done (biggest: 04429 $15,000 still In Progress, 04427 $8,410 Scheduled, 04438 $1,830 Cancelled, 04430 $4,450 Unassigned).
- $10,472.50 on 04433 and 04434: In Progress but with completion dates. I ask for evidence. I do not accuse.
- $5,653.50 of quantity above the PO on 04435, 04436, 04437.
- Six "-R2" refs to confirm are not re-bills.
- What to do with the money: pay now $113,006.00 (no issue), confirm first $3,745.50 (the -R2 lines not already held), hold $56,178.00. I did not say "pay everything else", because paying the -R2 lines before checking for re-bills would defeat the check.

## What broke and what changed
- First pass trusted the invoice refs. "4432-R2" and "04401" did not match "JOB-04432". I added one normaliser; all 40 lines now join.
- I first treated "In Progress with a completion date" (04433, 04434) as not done. The data contradicts itself, so I split it out as VERIFY instead of telling the vendor the work wasn't done.
- First gate idea was "agent asks, human clicks". Too weak: the agent could still call send. Now the agent code has no path to send_email at all, and approval is tied to a hash of the exact message. Wrong or blocked attempts are logged too.
- I put approval on a separate page from the analysis page, so the person who writes the draft is not the one who approves it.
- Swapping invoices meant copying files into a folder. Now the analyst drops the three CSVs on the page; it works out which file is which and says plainly if one is in the wrong slot or a column is missing. A new analysis withdraws any unsent draft about the old one. An invoice from another vendor is analysed, but no email is drafted, because the recipient is locked to Corridor Line.
- The first real LLM run (Groq) failed in useful ways, and each is now handled:
  - Groq blocked the default Python user agent (HTTP 403). I send a proper User-Agent.
  - My model name no longer existed (HTTP 404). I listed the models my key can use and switched to `openai/gpt-oss-120b`.
  - The model wrote markdown (`**bold**`) in a plain-text email. The prompt now forbids it, and code strips it.
  - The model wrote "($0)" for the -R2 lines, because the code had passed it a zero. Zero is no longer an allowed figure, and -R2 lines carry no amount.
  - My first eval run hit Groq's free-tier limit (HTTP 429, 8,000 tokens a minute): 7 of 10 drafts failed for that reason, not quality. The drafter now waits as the provider says and retries once, and the eval paces itself and counts rate-limited runs separately.
  - The model left "[Your Name]" in the sign-off. A draft with a placeholder is now rejected and falls back to the template.
  - Drafts had the right numbers but read like an internal report: our category names ("Verify suffix"), no opening context, and no closing request. The prompt now fixes the layout (four plain headings, one ask per section, "the other lines are not held up", a closing request), the template uses the same layout, and code rejects AI drafts that use internal labels or leave out the closing request.
- The page always shows how a draft was written (template, AI with figures checked, or fell back and why). A fallback is never silent.
- The first pages showed the result but not the reasoning, so a person had to trust the headline. I rebuilt them to show the work: a run log with the real counts (40 of 40 lines matched, 320 checks, 19 issues, total tied), an evidence panel per line (the invoice line, the Sitetracker job and the PO line side by side, with the field that disagrees highlighted), and the checks each draft passed. The approval page now shows what the approval covers (a stamp with the fingerprint), says "approval void" on both pages when the text changes after approval, and gives a receipt when it is sent. The gate itself did not change: these screens only read from it.

## What I stubbed and why
- send_email: the provided stub, always "sent" (msg_8841).
- Approval UI: two local web pages (analyst and approver). There is no login between them, so anyone who can open the approver page can approve; the approver is only labelled "human". Real product = an approve button inside Sitetracker or Slack, with a real identity. The hash logic stays the same.
- Data: three CSV files, no live Sitetracker API. They are Sitetracker's files, so they are not in the repo: copy them into `data/`.
- Drafts are kept in memory in one server process. Restart loses them.
- Not deployed. It runs locally with `npm run dev`. I did not put confidential data on a server.
- Not an open-ended tool-calling agent: the steps are fixed and only the wording uses the LLM. I chose that so the money is always right.

## Next, with another day
- Live Sitetracker API pull; check -R2 jobs against past invoices (needs invoice history); photo/closeout evidence check.
- Approval inside Slack/Teams with real identity and a persistent audit trail; edit-in-place draft.
- Multi-invoice batch and a one-page VP summary.
- A vendor list (vendor to billing address) so the recipient lock works for more than one vendor. The analyst would pick a vendor, never type an address.

## Never build
- Auto-send, an LLM that does the dollar maths, or "auto-approve under $X". The value is that a person stays accountable.
- Accusing the vendor of fraud in text. We ask for evidence.

## Where AI was used and how I checked it
- Claude (Claude Code) helped plan and write the code, tests and docs. I ran and read it on my own machine.
- The email wording can come from a Groq model (`openai/gpt-oss-120b`). It only writes wording. Every dollar figure comes from the code.
- How I checked it:
  - I recomputed the totals in a separate script that uses only the csv module and none of the agent's code. Line sum = $172,929.50 = stated total; not complete $40,052.00 (8 lines); conflict $10,472.50; over PO $5,653.50; at risk $56,178.00.
  - 31 pytest tests, including approval bypass attempts (bot input, wrong phrase, edit after approval, tampering, wrong recipient, second send), blocked attempts being logged, and a check that agent code has no send path.
  - A check that an AI draft may only contain dollar figures the code computed (zero is not one), has no placeholder, no markdown, no accusing words, and does not drop any flagged line. Our payment plan is never given to the model.
  - `python -m agent.eval_drafts` runs the drafter many times and reports the pass rate and why the rest fell back. I ran it twice with `openai/gpt-oss-120b`, 10 drafts each, 22 seconds apart. With the first prompt: 10 of 10 passed (one draft took 71 seconds, cause not known). After I rewrote the prompt for a clearer vendor email and added the stricter checks (no internal labels, a closing request required): 10 of 10 passed again, 3.2 to 4.4 seconds each, average 3.7. That is a small sample on one invoice, so it is evidence the checks work, not proof the model is always right.
  - I ran the real Groq model end to end and read the draft against the page: amounts, status wording, and no fraud language.
- The AI draft is still only a draft. A person reads it and approves it before anything is sent.
