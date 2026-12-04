# User guide

How to set up the invoice check agent, use every feature, and fix common problems.

Contents
1. What you need
2. Set up
3. Turn on AI drafting (optional)
4. Start and stop
5. The Analysis page
6. The Approval page
7. Check a different invoice
8. Other ways to run it
9. Settings
10. Troubleshooting

---

## 1. What you need

| | Version | Why |
|---|---|---|
| Python | 3.10 or newer | Runs the checks and the local API. Standard library only. |
| Node | 18 or newer | Only for `npm run dev`, which starts everything with one command. |
| A browser | any recent one | The two pages. |
| The three CSV files | from the exercise zip | The data. Not in the repo because it is confidential. |
| pytest | optional | Only to run the tests: `pip install pytest`. |

No database, no cloud account, no API key needed.

## 2. Set up

1. Clone the repo and go into it:

       git clone https://github.com/adithyaraghavv/SITETRACKER_AGENT.git
       cd SITETRACKER_AGENT

2. Copy the three CSVs into the `data/` folder. The names must match exactly:

       data/CorridorLine_Invoice_MAR2026.csv
       data/sitetracker_jobs_export.csv
       data/sitetracker_po_lines_export.csv

   If one is missing, the page and the terminal tell you which one.

3. Optional, check everything works:

       npm test

   You should see `31 passed`.

## 3. Turn on AI drafting (optional)

Without this, the email comes from a template. The template is accurate and always the same. With AI on, a model writes the wording; code still supplies and checks every number.

1. Copy `.env.example` to `.env` in the project folder. `.env` is never committed.
2. Fill it in. For Groq (free tier works):

       AI_PROVIDER=groq
       GROQ_API_KEY=your key
       GROQ_MODEL=openai/gpt-oss-120b

   For Anthropic:

       AI_PROVIDER=anthropic
       ANTHROPIC_API_KEY=your key
       CLAUDE_MODEL=a Claude model name

3. Restart with `npm run dev`.
4. Not sure which Groq models your key can use? Run `python -m agent.models`.

Under the email, the page says how it was written:
- **Template draft. No AI was used.**
- **Written by AI (groq). Every dollar figure was checked against the code's numbers.**
- **The AI draft was rejected, so this is the template draft. Reason: ...** (a check failed, the key is missing, or the provider failed)
- **The AI is rate limited right now, so this is the template draft.**

A fallback is never hidden.

## 4. Start and stop

Start:

    npm run dev

This starts the API on port 8000 and the pages on port 5173. Open:
- http://127.0.0.1:5173/index.html (Analysis)
- http://127.0.0.1:5173/approve.html (Approval)

Stop: press **Ctrl+C** in that terminal. Both stop.

Drafts are kept in memory, so stopping clears them. The log in `out/send_log.jsonl` stays.

## 5. The Analysis page

For the person checking the invoice. It can write and edit the email. **It cannot approve or send.**

From top to bottom:

| Part | What it shows |
|---|---|
| Top bar | The invoice, four progress steps (Analysed, Draft written, Approved, Sent) and the two pages. The Approval tab shows how many drafts are waiting. |
| Headline | How much of the invoice should not be paid as billed, and why, in one sentence. |
| Source line | Whether the lines add up to the stated total, which files are being checked, **Check a different invoice** (section 7) and **Download dispute list (CSV)** (one row per problem line, opens in Excel). |
| Agent run | The five steps the agent ran, with real counts: files read, refs matched, checks run (320 on this invoice), issues found, and the tie to the invoice total. **Run again** re-runs the analysis. |
| Plan | Pay now, confirm first, hold. These three add up to the invoice total. |
| The strip | Every invoice line as a block. Wider means more money. Orange: not done. Yellow: records conflict. Blue: over the PO. Grey: no issue. Hover to read the line. |
| Evidence | Click any block or any table row. A panel opens with the invoice line, the Sitetracker job and the PO line side by side, the field that disagrees highlighted, and what the email asks for. Esc closes it. |
| Tables | Problem lines grouped by reason, biggest first, with what to ask for. |
| Email panel | **Write draft**. The draft appears section by section, then the checks it passed (every dollar figure from code, every flagged ref included, no accusing words, no internal labels, a clear request). Edit the subject and body and click **Save changes**. The status updates every 2 seconds. |
| Activity | The last few events from the log, with time and fingerprint. |

Editing a draft after it was approved clears the approval. Both pages then show an orange **Approval void** box, and the approver must approve the new text.

## 6. The Approval page

For the person who decides (the VP). Use a separate tab, ideally a separate person.

1. The page shows the latest draft: recipient, subject, invoice, how it was written, its fingerprint, and the full email. Next to it: the amount held, the checks the draft passed, and the activity log.
2. Read it. Tick **I have read this email**. **Approve** only works after that.
3. Click **Approve**. A green stamp shows the time and the fingerprint it covers. The approval covers this exact text.
4. Click **Send email**. A receipt shows the message id, the time sent and the time approved (`msg_8841`: it is the exercise's stub, no real email leaves).
5. Or click **Reject**. Nothing is sent and the draft is removed.

The top bar shows how many drafts are waiting.

## 7. Check a different invoice

On the Analysis page:

1. Click **Check a different invoice**.
2. Drop the three CSV files on the box, or click **choose files**. Any order: the page works out which is the invoice, the jobs export and the PO export, and ticks each one.
3. Click **Analyse these files**. The whole page updates: headline, agent run, plan, strip, tables, CSV and invoice number.
4. **Back to the sample files** returns to the files in `data/`.

What happens to your files: they are read for this analysis and not saved. The files in `data/` are not changed.

What happens to drafts: any unsent draft about the previous invoice is withdrawn, so nobody approves an email about the wrong invoice.

The files must have these columns (names exactly as below):

| File | Columns used |
|---|---|
| Invoice | A header row starting `Job Ref`, with `Job Ref, Location, Work Item, Description, UOM, Qty, Rate, Line Total`, and an `INVOICE TOTAL` row at the bottom. The vendor name on the first line. |
| Jobs export | `sitetracker__Job_Number__c`, `sitetracker__Job_Status__c`, `sitetracker__Actual_End__c`, `sitetracker__st_Job_Completion_Date__c` |
| PO lines export | `sitetracker__st_Job__r.sitetracker__Job_Number__c`, `sitetracker__Quantity__c`, `sitetracker__Unit_Price__c`, `Work_Item_Code__c` |

Job refs can be written `04401`, `JOB-04401` or `4432-R2`. Anything else is reported as unreadable rather than guessed.

If a file is in the wrong slot, a column is missing, or a number cannot be read, the page says so in plain words.

**Other vendors.** The email can only go to `ap@corridorline.example`. An invoice from another vendor is analysed in full, but **Write draft** is switched off, with the reason shown. Sending to other vendors needs a vendor list (planned, see [NOTE.md](../NOTE.md)).

## 8. Other ways to run it

**Terminal only (no browser):**

    python -m agent.cli

Prints the findings and the draft, then asks you to type `APPROVE <code>` to send. Press Enter to skip. Writes `out/findings.md` and `out/draft_email.txt`. If no person is at the keyboard (piped input), it never sends.

**Measure the AI drafter:**

    python -m agent.eval_drafts 10

Writes 10 drafts, 22 seconds apart (to stay inside free-tier limits), and reports how many passed every check, how many were rejected and why, and how many were rate limited. Takes about 4 minutes. Writes `out/eval_drafts.md`. Needs AI turned on.

**Run the two parts separately:**

    python server.py                                  # API on port 8000
    cd web && python -m http.server 5173              # pages on port 5173

## 9. Settings

In `.env` (or as environment variables):

| Name | Default | What it does |
|---|---|---|
| `AI_PROVIDER` | `mock` | `mock` (template), `groq` or `anthropic` |
| `GROQ_API_KEY`, `GROQ_MODEL` | | Groq key and model |
| `ANTHROPIC_API_KEY`, `CLAUDE_MODEL` | | Anthropic key and model |
| `PORT` | `8000` | API port |
| `ALLOWED_ORIGIN` | `*` | Which web address may call the API (set it if you host the pages elsewhere) |
| `ACCESS_TOKEN` | empty | Optional shared password for the API. Put the same value in `web/config.js`. |

In `web/config.js`: `API_BASE` (where the API runs) and `ACCESS_TOKEN`.

Outputs in `out/`: `send_log.jsonl` (every event, including blocked attempts), and from the terminal flow `findings.md` and `draft_email.txt`.

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| "Missing data file(s): ..." | Copy the named files into `data/` with the exact names. |
| "Cannot reach the API at http://127.0.0.1:8000" | Start it with `npm run dev`, then reload the page. |
| "Port 8000 (or 5173) already in use" | An old copy is still running. Windows: `netstat -ano \| findstr LISTENING \| findstr :8000`, then `taskkill /PID <number> /F`. Mac/Linux: `lsof -i :8000`, then kill it. Run `npm run dev` again. |
| "The server does not know this request" | An old version of the server is running. Stop it as above and start again. |
| Page looks old after `git pull` | Restart `npm run dev` and hard-refresh the browser (Ctrl+F5). |
| "... is not set. Add it to .env and restart." | AI is on but the key or model is missing in `.env`. |
| "HTTP 404 ... model not found" | Wrong model name. Run `python -m agent.models` and use one from the list. |
| "AI is rate limited" | The provider's free limit. Wait a minute, or use the template. |
| "does not look like a Jobs export ... wrong slot?" | That file is not the one the slot needs. Choose the right file. |
| "Write draft" is greyed out | The invoice is from a vendor other than Corridor Line (see section 7). |
| `python` not found | Try `py` or `python3`. Install Python 3.10+ if none works. |
