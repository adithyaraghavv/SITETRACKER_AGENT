# 5-minute demo script (talk to a Sales Engineer)
0:00 "Corridor Line sent a $172,929.50 invoice. The VP thinks they bill for work not done. This agent checks it against Sitetracker and drafts the dispute, but cannot send without a person."
0:30 Run `python3 -m agent.cli`. Point at the headline: $56,178 (32.5%) should not be paid as billed.
1:15 Scroll findings: 8 jobs billed but not complete ($40,052): a Cancelled one (04438), an Unassigned one (04430), Scheduled ones, and 04429 for $15,000 still In Progress.
2:00 "Two I did NOT call fraud": 04433 and 04434 are In Progress but have completion dates. Data conflict, so we ask for evidence. Also 3 quantity overages ($5,653.50) and six -R2 refs to confirm.
2:45 Show the draft. "Polite, specific, every number from code, not from the AI."
3:15 Gate: press Enter first (nothing sent). Re-run, type a wrong phrase (Blocked). Type APPROVE <code> (sent, msg_8841).
4:00 Show out/send_log.jsonl and the test for edit-after-approval.
4:30 "Faked: send_email, the CSV data, the approval UI. Next: live Sitetracker, Slack approval. Never: auto-send."
