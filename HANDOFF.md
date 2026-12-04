# Handoff: running this demo for a prospect

For the Sales Engineer. Read this once, run it once on your own, and you can present it without the builder in the room.

## 1. The story in one breath

Riverton's VP of Construction thinks they pay for work that was never done. Today a coordinator checks the big invoice lines and approves the rest. This agent checks **every** line against Sitetracker in seconds and finds **$56,178.00, 32.5% of one invoice**, that should not be paid as billed. It drafts the dispute email for them, but it **cannot send it**: a person approves the exact text first.

The moment that makes the VP sit up: **one third of a single monthly invoice, and $15,000 of it is one job (04429) that Sitetracker still shows as In Progress.**

## 2. Who is who (so you tell it right)

| Name | Role |
|---|---|
| Riverton Broadband Partners | The customer. Building fiber. Runs construction in Sitetracker. Pays the bills. |
| Corridor Line Construction | The subcontractor. Did the work, sent the invoice. Gets the email. |
| Sitetracker | Where Riverton keeps its jobs (status, dates) and purchase orders (agreed quantity and price). |
| The agent | Works for Riverton's accounts payable. Checks the invoice against Sitetracker. |

The invoice is the **claim**. Sitetracker is the **record**. The agent tests the claim against the record.

## 3. Before the call (10 minutes)

1. Follow the 5 steps in the [README](README.md#start-in-3-minutes). Make sure the three CSVs are in `data/`.
2. Run `npm run dev`. Open the two tabs side by side:
   - left: http://127.0.0.1:5173/index.html (Analysis)
   - right: http://127.0.0.1:5173/approve.html (Approval)
3. Do one full dry run: Write draft, approve, send. You should see `msg_8841` on both tabs.
4. **Reset for the real call**: stop with Ctrl+C and run `npm run dev` again. Drafts live in memory, so a restart gives a clean screen. (The log file in `out/` keeps history; that is fine.)
5. Decide: template email (no setup, always the same) or AI wording (needs a key in `.env`, see the [user guide](docs/USER_GUIDE.md#3-turn-on-ai-drafting-optional)). **For a live call the template is the safe choice.** The page always says which one wrote the draft.

## 4. The demo, 5 minutes

The full minute-by-minute script is in [DEMO_SCRIPT.md](DEMO_SCRIPT.md). The short version:

| Time | Do | Say |
|---|---|---|
| 0:00 | Analysis tab, top of page | "One invoice, $172,929.50. The VP thinks they pay for work not done. Let's check every line." |
| 0:30 | Point at the agent run, the headline and the plan | "It read 3 files, matched all 40 lines, ran 320 checks. $56,178, a third of the invoice, should not be paid as billed. Pay $113,006 now, confirm $3,745.50, hold the rest." |
| 1:00 | Click the big orange block (04429), then scroll the first table | "Here is the evidence: their invoice line, our Sitetracker job and the PO line side by side. 04429: $15,000, still In Progress. 04438 was Cancelled and still billed." |
| 2:00 | Yellow group | "These two I did **not** dispute. Sitetracker says In Progress but has completion dates. Our own data disagrees, so we ask for evidence instead of accusing." |
| 2:30 | Click **Download dispute list (CSV)** | "This is what the VP hands her team on Monday." |
| 2:45 | Click **Write draft** | "Watch the checks: every number comes from code, not the AI. Note there is no Send button on this page." |
| 3:15 | Approval tab: read, tick, **Approve**, **Send email** | "Only a person on this page can send, and only this exact text." |
| 3:50 | Write another draft, approve it, then edit one word on Analysis | "Change one character and the approval is void. Both pages say so." |
| 4:30 | Optional: **Check a different invoice**, drop three files | "You can run this on your own export." |
| 4:45 | Close | "What's faked: the email send and the data feed. Next: live Sitetracker and approval in Slack. What we'd never build: auto-send." |

## 5. What is real and what is faked

Say this plainly if asked. It builds trust.

| Real | Faked (and why that is fine for a demo) |
|---|---|
| Every check and every dollar figure | `send_email` is the stub from the exercise: it logs and returns `msg_8841`. No email leaves. |
| The approval gate and its rules | Data comes from CSV exports, not a live Sitetracker connection. |
| The AI wording and its checks (when switched on) | The approval page has no login. Anyone who can open it can approve. |
| The audit log | It runs on one laptop. Nothing is deployed, because the data is confidential. |

## 6. Questions you will get

**"Does the AI decide what to dispute?"**
No. Plain code does the checks and the maths. The AI only writes the wording, and code rejects any draft with a number it did not compute, a missing line, accusing words, or our internal labels.

**"Could the AI send the email by itself?"**
No. The send function only exists inside the approval gate, and a test fails if the agent code ever references it. Sending needs an approval tied to a fingerprint of the exact recipient, subject and body.

**"What if someone edits the email after it was approved?"**
The fingerprint changes, the approval no longer matches, and it goes back to waiting. Try it live.

**"Why didn't it call the -R2 lines fraud?"**
A suffix might be a legitimate rework. We ask the vendor to confirm. We never accuse in writing.

**"What about In Progress jobs that have completion dates?"**
Sitetracker contradicts itself there, so the agent flags them as "verify" and asks for evidence. The field team should look first.

**"Does it work on our invoices?"**
Yes, if the files have the same columns. Click **Check a different invoice** and drop them. The email is locked to Corridor Line today; another vendor's invoice is analysed but no email is drafted until a vendor list is added.

**"How would this work in production?"**
Pull jobs and PO lines from the Sitetracker API, approve inside Sitetracker or Slack with the approver's real identity, keep the audit trail in a database. The approval logic stays the same.

**"Can it auto-approve small amounts?"**
We would not build that. The value is that a person stays accountable for every dispute that goes out.

## 7. Don't promise

- That it is connected to Sitetracker live. It reads exports.
- That it sends real email. It uses the exercise's stub.
- That it handles any invoice format. It handles this layout (columns listed in the [user guide](docs/USER_GUIDE.md#7-check-a-different-invoice)).
- That the AI is always right. 20 of 20 test drafts passed every check; that is evidence, not proof. The code checks every draft anyway.

## 8. If something goes wrong on the call

| You see | Do this |
|---|---|
| "Cannot reach the API" | The server is not running. Run `npm run dev`. |
| "Port 8000 already in use" | An old copy is running. The message prints the exact command to stop it. |
| "Missing data file(s)" | Copy the three CSVs into `data/` with the exact names. |
| Draft says "template draft" with a reason | The AI was unavailable or a check rejected its draft. The template is correct; carry on. Explain that a fallback is never hidden. |
| Approval page shows an old draft | Click **Reject** on it, or restart with `npm run dev`. |

More fixes: [user guide, troubleshooting](docs/USER_GUIDE.md#10-troubleshooting).
