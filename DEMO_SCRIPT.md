# 5-minute demo script (talk to a Sales Engineer)
Setup: `npm run dev`. Two browser tabs side by side: analyst http://127.0.0.1:5173/index.html and approver http://127.0.0.1:5173/approve.html

0:00 "Corridor Line sent a $172,929.50 invoice. The VP thinks they bill for work not done. This agent checks it against Sitetracker and drafts the dispute, but cannot send without a person."
0:30 Analyst tab. Point at the agent run: 3 files read, 40 of 40 matched, 320 checks, 19 issues, ties to the total. Read the plan: pay $113,006 now, confirm $3,745.50 (-R2 lines), hold $56,178. Click Download dispute list: this is what the VP hands to her team. Point at the headline: $56,178 (32.5%) should not be paid as billed. Point at the strip: orange is work not done. Click the big orange block (04429): the evidence panel shows the invoice line, the Sitetracker job and the PO line side by side.
1:15 Scroll the list: 8 jobs billed but not complete ($40,052): 04438 Cancelled, 04430 Unassigned, 04427 Scheduled, 04429 $15,000 still In Progress.
2:00 "Two I did NOT call fraud": 04433 and 04434 are In Progress but have completion dates. Data conflict, so we ask for evidence. Also 3 quantity overages ($5,653.50) and six -R2 refs to confirm.
2:45 Click Write draft. It appears section by section, then the checks tick in. "Polite, specific, every number from code, not from the AI." Note the analyst page has no approve or send button.
3:15 Switch to the approver tab (the VP). Read it, tick "I have read this", Approve: the green stamp shows the fingerprint it covers. Send: the receipt shows msg_8841, and the analyst tab updates.
3:50 Prove the gate: write another draft, approve it, then edit one word on the analyst tab. Both tabs show "Approval void"; the old approval no longer works.
4:20 Show `out/send_log.jsonl` (drafted, approved, edited_approval_cleared, blocked, sent, same hash). Optional: terminal `python -m agent.cli`, type a wrong phrase, see Blocked.
4:30 Optional, 10 seconds: click Check a different invoice, drop the three files. "An SE can run this on a prospect's own export."
4:40 "Faked: send_email, the CSV data, the approval UI. Next: live Sitetracker, Slack approval. Never: auto-send."
