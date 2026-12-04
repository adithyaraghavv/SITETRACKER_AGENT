import argparse, sys
from pathlib import Path
from .recon import reconcile
from .report import render
from .draft import make_draft
from .gate import Gate, Blocked, digest

def main(argv=None):
    ap = argparse.ArgumentParser(description="Invoice reconciliation agent")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "out"))
    a = ap.parse_args(argv)
    try: r = reconcile()
    except FileNotFoundError as e: raise SystemExit(f"\n{e}\n")
    out = Path(a.out); out.mkdir(exist_ok=True)
    rep = render(r); (out / "findings.md").write_text(rep); print(rep, "\n")
    d = make_draft(r); g = Gate(out / "send_log.jsonl")
    sub = g.submit(**d); did = sub["draft_id"]
    (out / "draft_email.txt").write_text(f"To: {d['to']}\nSubject: {d['subject']}\n\n{d['body']}\n")
    print("=" * 70, f"\nDRAFT (not sent). id={did}\nTo: {d['to']}\nSubject: {d['subject']}\n\n{d['body']}\n", "=" * 70)
    if not sys.stdin.isatty():
        print("No human at the terminal. Draft saved to out/draft_email.txt. Nothing was sent."); return 0
    print(f"To approve exactly this message, type:  APPROVE {sub['hash']}\nTo skip, press Enter.")
    typed = input("> ")
    if not typed.strip(): print("Not approved. Nothing sent."); return 0
    try:
        g.approve(did, approver="human", typed=typed); print("Sent:", g.send(did))
    except Blocked as e:
        print("Blocked:", e)
    return 0

if __name__ == "__main__": sys.exit(main())
