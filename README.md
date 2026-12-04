<div align="center">

# Invoice Check Agent

**Reconciles a subcontractor invoice against Sitetracker, finds the money that should not be paid,<br>drafts the dispute, and cannot send a word until a person approves that exact email.**

![Python](https://img.shields.io/badge/python-3.10%2B-17212b) ![Dependencies](https://img.shields.io/badge/dependencies-none%20%28stdlib%29-1f6f4a) ![Tests](https://img.shields.io/badge/tests-31%20passing-1f6f4a) ![AI drafts](https://img.shields.io/badge/AI%20drafts-20%2F20%20passed%20checks-2f6db5) ![Human approval](https://img.shields.io/badge/send-human%20approval%20required-f25c05)

[Quick start](#quick-start) · [How it works](#how-it-works) · [The approval gate](#the-approval-gate) · [SE handoff](HANDOFF.md) · [User guide](docs/USER_GUIDE.md) · [Deep dive](docs/HOW_IT_WORKS.md)

</div>

---

## Start here

| You are | Read this | Time |
|---|---|---|
| **A Sales Engineer** running the demo for a prospect | [HANDOFF.md](HANDOFF.md), then [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | 10 min |
| **Reviewing the build** | This page, then [NOTE.md](NOTE.md) and [PROMPT.txt](PROMPT.txt) | 10 min |
| **Setting it up** on a laptop | [Quick start](#quick-start) below, or the full [user guide](docs/USER_GUIDE.md) | 3 min |
| **An engineer** changing the checks, the AI step or the gate | [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | 15 min |

> **Sales Engineers:** you do not need the diagrams further down. `HANDOFF.md` has the story, the 5-minute demo, the questions prospects ask with answers, and what not to promise.

---

## The headline

Riverton Broadband Partners' VP of Construction believes they pay for work that was never done. Invoice **CLC-26-0342** from Corridor Line Construction: 40 lines, **$172,929.50**, against PO-2026-0117.

> ### $56,178.00 of it, 32.5%, should not be paid as billed.
> $15,000.00 of that is a single job, **04429**, that Sitetracker still shows as *In Progress*.

| Finding | Lines | Amount | Action |
|---|:---:|---:|---|
| Billed in full, but Sitetracker does not show the work as done | 8 | **$40,052.00** | Hold. Ask for a corrected invoice or proof. |
| Sitetracker contradicts itself: In Progress, yet has completion dates | 2 | **$10,472.50** | Hold. Ask for evidence. Never accuse. |
| Quantity billed above the purchase order (only the excess counted) | 3 | **$5,653.50** | Hold. Ask for the change order. |
| `-R2` refs that may re-bill earlier work | 6 | | Confirm first. Asked, not disputed. |

**What the VP does with the money**

| Pay now | Confirm first | Hold |
|---:|---:|---:|
| **$113,006.00** | **$3,745.50** | **$56,178.00** |
| no issue found | -R2 lines not already held | not to be paid as billed |

The three add up to the invoice total, to the cent. A test enforces it.

---

## Quick start

> Requires **Python 3.10+** and **Node 18+**. No packages, no database, no API key.

```bash
git clone https://github.com/adithyaraghavv/SITETRACKER_AGENT.git
cd SITETRACKER_AGENT
```

Copy the three exercise CSVs into `data/` with these exact names. They are marked confidential, so they are not in the repo:

```text
data/CorridorLine_Invoice_MAR2026.csv
data/sitetracker_jobs_export.csv
data/sitetracker_po_lines_export.csv
```

```bash
npm run dev
```

| Open | Who uses it | Can do |
|---|---|---|
| http://127.0.0.1:5173/index.html | **Analyst**, checking the invoice | See findings, export CSV, write and edit the draft. **Cannot approve or send.** |
| http://127.0.0.1:5173/approve.html | **Approver**, the VP | Read the exact email, approve, reject, send. |

Click **Write draft** on the first tab, then **Approve** and **Send email** on the second. To have an AI write the wording instead of the template, add a key to `.env` ([guide](docs/USER_GUIDE.md#3-turn-on-ai-drafting-optional)).

---

## How it works

### System overview

```mermaid
flowchart LR
    subgraph IN["Inputs"]
        INV["Invoice CSV<br/>from Corridor Line"]
        JOB["Jobs export<br/>from Sitetracker"]
        POL["PO lines export<br/>from Sitetracker"]
    end

    subgraph ENGINE["Reconciliation engine · recon.py · plain code, exact decimals"]
        NORM["Normalise refs<br/>04401 · 4432-R2 · JOB-04432"]
        JOIN["Join all 40 lines<br/>to job and PO"]
        CHECK["Check every line"]
        MONEY["Add up the money<br/>hold · confirm · pay"]
        NORM --> JOIN --> CHECK --> MONEY
    end

    subgraph OUT["What the analyst sees"]
        PAGE["Analysis page<br/>headline · agent run · strip · evidence"]
        CSV["Dispute list CSV"]
    end

    subgraph DRAFT["Drafting · draft.py"]
        WRITE["Template<br/>or AI wording"]
        GUARD{"Code checks<br/>the draft"}
        WRITE --> GUARD
        GUARD -- "fails a check" --> FALLBACK["Template draft<br/>with the reason shown"]
    end

    subgraph GATE["Approval gate · gate.py"]
        HASH["Fingerprint<br/>SHA-256 of to, subject, body"]
        APPROVE["Person approves<br/>this exact fingerprint"]
        SEND["send_email<br/>the only call site"]
        LOG[("send_log.jsonl<br/>every event")]
        HASH --> APPROVE --> SEND
        SEND --> LOG
    end

    INV --> NORM
    JOB --> JOIN
    POL --> JOIN
    MONEY --> PAGE
    MONEY --> CSV
    MONEY --> WRITE
    GUARD -- "passes" --> HASH
    FALLBACK --> HASH
```

The AI touches exactly one box: the wording inside **Drafting**. Everything that decides money is deterministic code, and the AI's output is checked against it.

### What calls what

```mermaid
flowchart TB
    subgraph BROWSER["Browser"]
        A["index.html<br/>Analysis"]
        B["approve.html<br/>Approval"]
        N["nav.js + style.css<br/>top bar · steps · plain errors"]
    end

    subgraph API["server.py · local API · standard library"]
        G1["GET /api/analysis<br/>GET /api/export.csv"]
        P1["POST /api/analyse<br/>POST /api/analyse/reset"]
        P2["POST /api/draft<br/>POST /api/edit"]
        P3["POST /api/approve<br/>POST /api/reject<br/>POST /api/send"]
        G2["GET /api/drafts<br/>GET /api/log"]
    end

    subgraph AGENT["agent/"]
        R["recon.py<br/>reconcile · reconcile_text"]
        D["draft.py<br/>make_draft_meta · validate · check_draft"]
        GT["gate.py<br/>submit · edit · approve · reject · send"]
        LLM(["Groq or Anthropic<br/>optional"])
    end

    A --> G1 & P1 & P2 & G2
    B --> P3 & G2 & G1
    N --> G2
    G1 --> R
    P1 --> R
    P2 --> R
    P2 --> D
    D -. "wording only" .-> LLM
    P2 --> GT
    P3 --> GT
    G2 --> GT
```

Note what is missing: **nothing on the Analysis page reaches approve or send**, and **nothing in `agent/` outside `gate.py` can reach `send_email`**. A test fails the build if that ever changes.

### How each invoice line is judged

```mermaid
flowchart TD
    L(["Invoice line"]) --> J{"Job in<br/>Sitetracker?"}
    J -- no --> U["Flag: unknown job"]
    J -- yes --> S{"Status is<br/>Completed?"}
    S -- yes --> P
    S -- no --> D{"In Progress but<br/>has a completion date?"}
    D -- yes --> V["VERIFY<br/>records conflict<br/>ask for evidence"]
    D -- no --> NC["HOLD<br/>work not done<br/>full line amount"]
    V --> P
    NC --> P
    P{"Billed quantity<br/>above PO?"} -- yes --> Q["HOLD<br/>excess only"]
    P -- no --> R
    Q --> R{"Rate matches<br/>PO price?"}
    R -- no --> RM["HOLD<br/>price difference"]
    R -- yes --> X
    RM --> X{"Ref has a<br/>suffix like -R2?"}
    X -- yes --> C["CONFIRM FIRST<br/>possible re-bill<br/>never called fraud"]
    X -- no --> OK(["Line done"])
    C --> OK
```

These rules are explicit assumptions, since the brief gave no billing policy. They live in one function, `reconcile()`, and are easy to change. Details: [How it works](docs/HOW_IT_WORKS.md#step-2-the-checks).

---

## The approval gate

The brief's one hard rule: *nothing is sent without a person approving that specific message, and the agent must not be able to route around it.*

```mermaid
sequenceDiagram
    autonumber
    actor Analyst
    participant AP as Analysis page
    participant API as server.py
    participant DR as draft.py
    participant GT as gate.py
    participant VP as Approval page
    actor Approver

    Analyst->>AP: Write draft
    AP->>API: POST /api/draft
    API->>DR: findings from recon.py
    DR-->>API: subject and body, numbers verified
    API->>GT: submit
    GT-->>API: draft id + fingerprint, status pending
    Note over AP: No approve or send button exists here

    Approver->>VP: reads the exact email, ticks I have read this
    VP->>API: POST /api/approve with the fingerprint it displayed
    API->>GT: approve
    GT->>GT: fingerprint matches current text?
    GT-->>VP: approved

    opt Analyst edits one character
        Analyst->>AP: Save changes
        AP->>API: POST /api/edit
        API->>GT: edit
        GT->>GT: new fingerprint, approval cleared
        GT-->>VP: back to waiting
    end

    Approver->>VP: Send email
    VP->>API: POST /api/send
    API->>GT: send
    GT->>GT: recipient allowed? approval matches this exact text? not sent before?
    GT->>GT: send_email stub returns msg_8841
    GT-->>VP: sent, logged
```

### A draft's life

```mermaid
stateDiagram-v2
    [*] --> Pending: Write draft
    Pending --> Approved: Approver confirms this fingerprint
    Approved --> Pending: Any edit, approval cleared
    Pending --> Pending: Edit
    Approved --> Sent: Send, all checks pass
    Pending --> Withdrawn: Reject, or a new invoice is analysed
    Approved --> Withdrawn: Reject, or a new invoice is analysed
    Sent --> [*]
    Withdrawn --> [*]
    note right of Sent
        Cannot be edited
        or sent again
    end note
```

| Defence | How it is enforced | Tested |
|---|---|:---:|
| The agent has no path to send | `send_email` exists only inside `gate.py`; a test scans the agent code for any other reference | ✓ |
| Approval covers the exact message | SHA-256 of recipient + subject + body; approving means confirming that fingerprint | ✓ |
| Any edit voids approval | A new fingerprint no longer matches the stored approval | ✓ |
| Re-checked at the moment of sending | `send()` recomputes the fingerprint and compares | ✓ |
| Recipient locked | Only `ap@corridorline.example` is allowed | ✓ |
| A person must be present | Terminal needs a real keyboard; piped input is refused | ✓ |
| No double send | A sent draft cannot be edited or sent again | ✓ |
| Full audit trail | Drafted, edited, approved, rejected, blocked with reason, sent | ✓ |

---

## Keeping the AI honest

The AI writes the email's wording, never its numbers. It receives a short list of findings, never the raw files and never Riverton's payment plan. Every draft is checked by code before anyone sees it:

| A draft is rejected if it | Why |
|---|---|
| contains a dollar figure the code did not compute | the AI must not invent or round money |
| leaves out any flagged job ref | the vendor must hear about every line |
| uses accusing words: fraud, double-billing, overcharging | we ask for evidence, we do not accuse |
| uses internal labels like "verify suffix" | the vendor's clerk must understand it |
| has no closing request | the vendor must know what to send back |
| has a placeholder like `[Your Name]`, or markdown | it must be ready to send as written |

On rejection the template is used and the page says why. A fallback is never silent.

**Measured:** `python -m agent.eval_drafts 10`, Groq `openai/gpt-oss-120b`, run twice: **10/10 and 10/10** passed every check (3.7 s average). Small sample, one invoice: evidence, not proof, which is why the checks run on every draft.

---

## Features

| | |
|---|---|
| **Reconciliation** | Every line against job status, dates, PO quantity and PO price. Messy refs normalised. Invoice total tied to the cent. |
| **Payment plan** | Pay now / confirm first / hold, adding up to the invoice. |
| **Agent run** | The steps the agent ran, with real counts: 40 lines matched, 320 checks, 19 issues, total tied, time taken. |
| **Visual invoice** | All 40 lines as one strip, width = dollars, colour = issue. Hover for detail. |
| **Evidence panel** | Click any line: the invoice line, the Sitetracker job and the PO line side by side, the field that disagrees highlighted. |
| **Dispute list export** | CSV with action, issue, amount, what to ask for, and our record. Opens in Excel. |
| **Dispute email** | Plain English, one ask per section, never accusing. Template, or AI wording checked by code. |
| **Two-person approval** | Separate analyst and approver pages, fingerprint-bound approval, live status on both. Approval stamp, "approval void" after an edit, sent receipt. |
| **Check another invoice** | Drop three CSVs on the page in any order; it identifies each file and explains mistakes in plain words. Nothing saved. |
| **Audit log** | Every event, including blocked attempts, in `out/send_log.jsonl`. |
| **Terminal mode** | `python -m agent.cli`: the whole flow, approval by typed code. |
| **AI eval** | `python -m agent.eval_drafts 10` measures the drafter's pass rate. |

---

## What is real, what is faked

| Real | Faked for the demo, and why |
|---|---|
| Every check and every figure | `send_email` is the exercise's stub: logs and returns `msg_8841`. |
| The approval gate and all its rules | Data comes from CSV exports, not a live Sitetracker API. Integrations were out of scope. |
| The AI wording and its checks | The approval page has no login. Production would use Sitetracker or Slack identity; the fingerprint logic stays. |
| The audit log | Runs locally, not deployed, because the data is confidential. |

**Next:** live Sitetracker API, approval inside Slack or Sitetracker with real identity, a vendor list so the recipient lock covers every subcontractor, re-bill check against invoice history.
**Never:** auto-send, AI doing the maths, auto-approve under a dollar limit, accusing a vendor in writing.

---

## Repository

```text
agent/
  recon.py         reconcile and compute; the only source of every figure
  draft.py         the email: template, or AI wording plus its guards
  gate.py          approval gate; the only place send_email exists
  cli.py           terminal flow
  report.py        findings as markdown
  models.py        list the Groq models a key can use
  eval_drafts.py   measure the AI drafter
server.py          local API, standard library only
web/               index.html (analysis) · approve.html (approval) · nav.js · style.css · config.js
dev.js             starts API and pages together: npm run dev
tests/             31 tests
PROMPT.txt         the AI instructions, as plain text
```

## Tests

```bash
pip install pytest   # once, only for the tests
npm test             # or: python -m pytest -q tests
```

31 tests. They cover the figures, the joins, the buckets adding up, every route around the approval gate, the AI draft guards, the CSV export, uploads and the vendor lock.

## Documents

| | |
|---|---|
| [HANDOFF.md](HANDOFF.md) | **For the Sales Engineer.** Pre-call checklist, demo talk track, prospect questions and answers, what not to promise. |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | The 5-minute demo, minute by minute. |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Setup, every feature, settings, troubleshooting. |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | The checks, the money, the AI step, the gate, the API. |
| [NOTE.md](NOTE.md) | What broke and changed, what was stubbed, what is next and never, how AI was validated. |
| [PROMPT.txt](PROMPT.txt) | The exact instructions given to the AI. |
