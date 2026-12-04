# Invoice check agent

Checks a subcontractor invoice against Sitetracker, shows how much should not be paid, drafts a dispute email to the subcontractor, and **will not send anything until a person approves that exact email.**

Built for the Sitetracker AI Demo Engineer exercise: Riverton Broadband Partners, invoice **CLC-26-0342** from Corridor Line Construction ($172,929.50, 40 lines, PO-2026-0117).

## The result

> **$56,178.00 (32.5%) of this $172,929.50 invoice should not be paid as billed.**

| What | Amount | Lines |
|---|---|---|
| Billed in full, but Sitetracker does not show the work as done | $40,052.00 | 8 |
| Sitetracker contradicts itself (In Progress, but has completion dates) | $10,472.50 | 2 |
| Quantity billed above the purchase order (only the extra counted) | $5,653.50 | 3 |
| "-R2" refs that may be re-bills (asked to confirm, not disputed) | | 6 |

Payment plan shown on the page: **pay now $113,006.00, confirm first $3,745.50, hold $56,178.00** (adds up to the invoice total).

## Start in 3 minutes

You need **Python 3.10+** and **Node 18+**. Nothing else to install.

1. Get the code:

       git clone https://github.com/adithyaraghavv/SITETRACKER_AGENT.git
       cd SITETRACKER_AGENT

2. Copy the three CSVs from the exercise zip into `data/` with these exact names (they are confidential, so they are not in the repo):

       data/CorridorLine_Invoice_MAR2026.csv
       data/sitetracker_jobs_export.csv
       data/sitetracker_po_lines_export.csv

3. Start it:

       npm run dev

4. Open two browser tabs:
   - **Analysis** (the person checking the invoice): http://127.0.0.1:5173/index.html
   - **Approval** (the VP): http://127.0.0.1:5173/approve.html

5. On Analysis, click **Write draft**. On Approval, read it, tick **I have read this email**, click **Approve**, then **Send email**.

It works with no API key: the email comes from a built-in template. To have an AI write the wording, see [the user guide](docs/USER_GUIDE.md#3-turn-on-ai-drafting-optional).

## What it does

- **Reconciles** every invoice line against Sitetracker job records and PO lines.
- **Shows the money**: headline figure, payment plan, a bar of all 40 lines, and the problem lines grouped by reason.
- **Exports** the dispute list as a CSV for the team to work through.
- **Drafts** a polite, specific email to `ap@corridorline.example`. It never accuses the vendor.
- **Requires a real approval** on a separate page. The approval covers the exact text; one changed character and it must be approved again.
- **Logs** every step, including blocked attempts, to `out/send_log.jsonl`.
- **Checks another invoice**: drop three new CSVs on the page, no restart.

## Documents

| Read this | If you want to |
|---|---|
| [HANDOFF.md](HANDOFF.md) | Run the demo for a prospect (Sales Engineer guide) |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | The 5-minute talk track, minute by minute |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Set it up, use every feature, fix common problems |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | Understand the checks, the AI step and the approval gate |
| [NOTE.md](NOTE.md) | What broke, what was faked, what is next, how AI was checked |
| [PROMPT.txt](PROMPT.txt) | The exact instructions given to the AI |

## Project layout

    agent/recon.py        reads the files, runs the checks, does all the maths (exact decimals)
    agent/draft.py        writes the email: template, or AI wording checked by code
    agent/gate.py         the approval gate; the only place send_email exists
    agent/cli.py          terminal version of the whole flow
    agent/report.py       findings as markdown
    agent/models.py       lists the AI models your Groq key can use
    agent/eval_drafts.py  runs the AI drafter many times and reports the pass rate
    server.py             local web API (Python standard library)
    web/                  the two pages: index.html (analysis), approve.html (approval)
    dev.js                starts the API and the pages with one command
    tests/                30 tests
    PROMPT.txt            the AI instructions (same as prompts/system_prompt.txt)

## Tests

    pip install pytest      # once; the app itself needs no installs
    npm test                # or: python -m pytest -q tests

30 tests, including attempts to get around the approval (no person, wrong code, edit after approval, wrong recipient, sending twice) and a check that the agent code has no way to call `send_email`.
