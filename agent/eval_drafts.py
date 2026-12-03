"""Measure the AI drafter instead of trusting one good run:   python -m agent.eval_drafts [N]
Runs the drafter N times (default 10, max 30) and reports how many drafts passed every check
(figures, placeholders, markdown, no dropped lines, no accusing words) and why the rest fell back.
Needs AI_PROVIDER=groq (or anthropic) in .env. Writes out/eval_drafts.md."""
import collections, os, re, sys, time
from pathlib import Path
from .recon import reconcile
from . import draft

def run(n, r=None, make=None):
    r = r or reconcile(); make = make or draft.make_draft_meta
    out = []
    for _ in range(n):
        t = time.time(); d, src = make(r)
        out.append(dict(kind=src["kind"], text=src["text"], secs=time.time() - t))
    return out

def summarize(res):
    n = len(res); ok = sum(x["kind"] == "ai" for x in res)
    why = collections.Counter(re.sub(r"[\[\{].*", "", x["text"].split("Reason:")[-1]).strip()[:90] for x in res if x["kind"] != "ai")
    return dict(n=n, accepted=ok, fell_back=n - ok, reasons=dict(why), avg_secs=sum(x["secs"] for x in res) / n if n else 0)

def main():
    if os.getenv("AI_PROVIDER", "mock") == "mock": sys.exit("Set AI_PROVIDER=groq (and the key and model) in .env first. Mock mode has nothing to evaluate.")
    n = min(int(sys.argv[1]) if len(sys.argv) > 1 else 10, 30)
    print(f"Running the {os.getenv('AI_PROVIDER')} drafter {n} times...")
    s = summarize(run(n))
    lines = [f"# Draft eval ({os.getenv('AI_PROVIDER')}, {os.getenv('GROQ_MODEL') or os.getenv('CLAUDE_MODEL') or 'model not set'})", "",
             f"- Passed every check: {s['accepted']} of {s['n']}", f"- Fell back to the template: {s['fell_back']} of {s['n']}",
             f"- Average time per draft: {s['avg_secs']:.1f}s", ""]
    if s["reasons"]: lines += ["Why drafts fell back:"] + [f"- {k or 'unknown'}: {v}" for k, v in s["reasons"].items()]
    text = "\n".join(lines); print(text)
    out = Path(__file__).resolve().parent.parent / "out"; out.mkdir(exist_ok=True); (out / "eval_drafts.md").write_text(text + "\n")

if __name__ == "__main__": main()
