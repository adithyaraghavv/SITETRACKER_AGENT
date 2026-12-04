# Project briefing for Claude Code

If `CONTEXT_PRIVATE.md` exists in this folder, read it first (it is git-ignored on purpose; never commit it).

## What this is
A take-home exercise: an agent that reconciles a subcontractor invoice (Corridor Line, CLC-26-0342, stated total $172,929.50)
against Sitetracker job and PO-line exports, drafts a dispute email, and needs a REAL human approval before anything is sent.
Built by Adi (solo, AI engineer). Plain, simple English in explanations. Be direct. He wants the UI to look designed, not template-generated.

## Hard rules (do not break)
1. The agent/LLM code can never send email. `send_email` exists only inside `agent/gate.py` (a stub). `test_agent_code_has_no_send_path` enforces it.
2. Approval is bound to a SHA-256 of the exact (to, subject, body). Any edit voids approval. Recipient is locked to ap@corridorline.example.
3. Every dollar figure comes from `agent/recon.py` (Decimal). The LLM only writes wording; `draft.validate()` rejects numbers the code did not compute.
4. Never accuse the vendor of fraud. Suffix refs (-R2) and status/date conflicts are "verify", not "dispute".
5. The three Sitetracker CSVs are confidential. They stay in `data/` and are git-ignored. The repo is public.
6. No secrets in code. `.env` only. Do not install third-party packages or tools without asking Adi first. Current code is standard library only.
7. Run `python -m pytest -q tests` (31 tests) before saying anything works. Verify by running it, not by reading it.

## Layout
- `agent/recon.py` reconcile and compute; `report.py` markdown; `draft.py` email (mock template or LLM via AI_PROVIDER mock|anthropic|groq; model names from env); `gate.py` approval gate; `cli.py` terminal flow; `models.py` list Groq models; `eval_drafts.py` measures the AI drafter (`python -m agent.eval_drafts 10`).
- `server.py` stdlib HTTP API (port 8000). `web/` static pages (port 5173): `index.html` analyst (draft/edit only), `approve.html` approver (approve/reject/send), `nav.js` shared top bar, progress steps, notices and plain-language errors; `style.css` shared design. `dev.js` starts both: `npm run dev`. Open http://127.0.0.1:5173
- `prompts/system_prompt.txt` (also `PROMPT.txt`), `NOTE.md` (written note), `DEMO_SCRIPT.md`, `README.md` (front door), `HANDOFF.md` (SE guide), `docs/USER_GUIDE.md` (setup and use), `docs/HOW_IT_WORKS.md` (checks, AI step, gate, API).

## Expected numbers (use as a regression check)
Total at risk $56,178.00 (32.5%): not complete $40,052.00 (8 lines), status vs dates conflict $10,472.50 (04433, 04434), over PO $5,653.50 (04435, 04436, 04437). Six -R2 refs to confirm. Line sum equals stated total. Plan: pay now $113,006.00 + confirm first $3,745.50 (-R2 lines not already held) + hold $56,178.00 = $172,929.50. `/api/export.csv` downloads the 19-row dispute list (18 refs; 4432-R2 appears twice).

## Status
Done: recon, gate, tests, API, two-page web UI (analyst + approver; redesigned Dec 4: agent run log, evidence panel per line, draft checks, approval stamp / void / sent receipt), plan strip, CSV export, upload of another invoice from the page (`/api/analyse`, vendor lock keeps drafting to Corridor Line only), npm run dev, repo pushed. Tag `stable-v1` (local) = version before the upload feature. Real-LLM mode verified on Adi's machine with Groq openai/gpt-oss-120b (eval: 10 of 10 drafts passed every check, before and after the vendor-friendly prompt rewrite). Fonts and layout confirmed on his screen.
Not done: nothing deployed (deliberate: confidential data); video not recorded; not yet submitted.

## Next, in order
1. Look at the page, fix any layout issue (the invoice bar must fit the width).
2. (Done) Real-LLM mode run with Groq; validate() and the other draft guards confirmed.
3. Deploy (probably skip: confidential data, brief says local is fine): backend (Python, `python3 server.py`, Procfile present) to Railway or Render with ALLOWED_ORIGIN and ACCESS_TOKEN; frontend `web/` to Netlify (CLI from Adi's laptop); set `web/config.js` to the backend URL. Single backend instance (drafts are in memory).
4. Optional: tool-calling agent loop (LLM picks tools, only `submit_draft` exposed). Only if time allows; the brief allows "a Python script with an LLM call".
5. Adi records a 5-minute video using `DEMO_SCRIPT.md`, then submits.
