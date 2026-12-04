# Invoice reconciliation agent (Corridor Line CLC-26-0342)

Run (Python 3.10+, no installs needed):

    python3 -m agent.cli          # reconcile, show findings, show draft, ask a human to approve
    python3 -m pytest -q tests    # 30 tests

Output goes to `out/`: `findings.md`, `draft_email.txt`, `send_log.jsonl`.
Default is mock mode (no keys, offline). For a real LLM draft: copy `.env.example` to `.env` (git-ignored, read automatically), set `AI_PROVIDER` (groq or anthropic) and the key and model, then restart the server.

## What happens
1. Code reads the 3 exports, cleans job refs ("04401", "4432-R2"), joins invoice, jobs and PO lines.
2. Code finds the problems and adds up the dollars. The AI never does maths.
3. A draft email to ap@corridorline.example is written (template, or LLM in real mode; LLM figures are checked against code's figures).
4. **A human must type `APPROVE <code>`**. The code is a hash of the exact To/Subject/Body. Change one character and the approval is void.
5. Only then does the stub `send_email` run. Everything is logged.

## For the Sales Engineer
- Say: "It found $56,178 (32.5%) of a $172,929.50 invoice that should not be paid as billed."
- Piped or non-interactive runs never send. That is on purpose.
- Edit the draft: open `agent/gate.py`, use `Gate.edit()`; approval clears and must be given again.
- Check another invoice from the page: **Check a different invoice**, drop the three CSVs (any order, the page sorts them), **Analyse these files**. Same column names as the sample files. Files are not saved. **Back to the sample files** returns to `data/`.
- The email is locked to ap@corridorline.example. An invoice from another vendor is analysed, but drafting is switched off for it until a vendor list exists.

## Extras
- Page headline gives a plan: pay now $113,006.00, confirm first $3,745.50, hold $56,178.00. **Download dispute list (CSV)** gives the VP the 17 lines to action.
- `python -m agent.models` lists the chat models your Groq key can use.
- `python -m agent.eval_drafts 10` runs the AI drafter 10 times, 22 seconds apart (free tiers allow about 3 drafts a minute), and reports how many passed every check, how many a check rejected and why, and how many were just rate limited. Needs `AI_PROVIDER=groq`. Writes `out/eval_drafts.md`. Takes about 4 minutes.

## Web app: two pages (the main flow)
Run `npm run dev`, then open two tabs:
- http://127.0.0.1:5173/index.html is the **analyst** page: findings, Write draft, edit. It cannot approve or send.
- http://127.0.0.1:5173/approve.html is the **approver** page (the VP): reads the exact email, ticks "I have read this", Approve, then Send. Approval covers that exact text; an edit on the analyst page sends the draft back to "waiting".
The terminal flow above is optional.

## Web app (backend + frontend)
Backend (Python standard library only, nothing to install): `python3 server.py` (port 8000, or `PORT`).
Frontend: static files in `web/`. Open with `cd web && python3 -m http.server 5173`, then http://127.0.0.1:5173.
Deploy: backend on Railway/Render (start command `python3 server.py`, set `ALLOWED_ORIGIN` to your Netlify URL and optionally `ACCESS_TOKEN`);
frontend on Netlify (publish dir `web`), edit `web/config.js` with the backend URL (and the same token).
Note: the backend keeps drafts in memory. Run a single instance.

## Data
The three exercise CSVs are marked Confidential by Sitetracker, so they are not in this repo. Before running, copy them from the exercise zip (`AI Demo Engineer Exercise.zip`) into `data/` with these exact names:

    data/CorridorLine_Invoice_MAR2026.csv
    data/sitetracker_jobs_export.csv
    data/sitetracker_po_lines_export.csv

Without them the tests and the app fail with `FileNotFoundError`.

## One command (needs Node and Python)
    npm run dev      # starts the API on 8000 and the web page on 5173, then open http://127.0.0.1:5173
    npm test         # runs the Python tests
