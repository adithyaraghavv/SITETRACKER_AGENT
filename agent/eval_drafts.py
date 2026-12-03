"""Measure the AI drafter instead of trusting one good run:   python -m agent.eval_drafts [N] [seconds apart]
Runs the drafter N times (default 10, max 30) and reports how many drafts passed every check
(figures, placeholders, markdown, no dropped lines, no accusing words) and why the rest fell back.
Needs AI_PROVIDER=groq (or anthropic) in .env. Writes out/eval_drafts.md."""
import collections, os, re, sys, time
from pathlib import Path
from .recon import reconcile
from . import draft

def run(n, r=None, make=None, pace=0, say=lambda *_: None):
    r = r or reconcile(); make = make or draft.make_draft_meta
    out = []
    for i in range(n):
        if i and pace: time.sleep(pace)   # stay under the provider's tokens-per-minute limit
        t = time.time(); d, src = make(r)
        out.append(dict(kind=src["kind"], text=src["text"], secs=time.time() - t)); say(f"  run {i + 1}/{n}: {src['kind']} ({time.time() - t:.1f}s)")
    return out

def summarize(res):
    n = len(res); ok = sum(x["kind"] == "ai" for x in res); rl = sum(x["kind"] == "rate_limited" for x in res)
    why = collections.Counter(re.sub(r"[\[\{].*", "", x["text"].split("Reason:")[-1]).strip()[:90] for x in res if x["kind"] == "fallback")
    return dict(n=n, accepted=ok, rate_limited=rl, fell_back=n - ok - rl, reasons=dict(why), avg_secs=sum(x["secs"] for x in res) / n if n else 0)

def main():
    if os.getenv("AI_PROVIDER", "mock") == "mock": sys.exit("Set AI_PROVIDER=groq (and the key and model) in .env first. Mock mode has nothing to evaluate.")
    n = min(int(sys.argv[1]) if len(sys.argv) > 1 else 10, 30)
    pace = float(sys.argv[2]) if len(sys.argv) > 2 else 22   # seconds between drafts; free tiers allow about 3 a minute
    print(f"Running the {os.getenv('AI_PROVIDER')} drafter {n} times, {pace:.0f}s apart (about {n * pace / 60:.0f} minutes)...")
    s = summarize(run(n, pace=pace, say=print))
    answered = s["accepted"] + s["fell_back"]
    lines = [f"# Draft eval ({os.getenv('AI_PROVIDER')}, {os.getenv('GROQ_MODEL') or os.getenv('CLAUDE_MODEL') or 'model not set'})", "",
             f"- Passed every check: {s['accepted']} of {answered} drafts the model actually wrote", f"- Rejected by a check, template used: {s['fell_back']}",
             f"- Rate limited by the provider (says nothing about quality): {s['rate_limited']}",
             f"- Average time per draft: {s['avg_secs']:.1f}s", ""]
    if s["reasons"]: lines += ["Why drafts fell back:"] + [f"- {k or 'unknown'}: {v}" for k, v in s["reasons"].items()]
    text = "\n".join(lines); print(text)
    out = Path(__file__).resolve().parent.parent / "out"; out.mkdir(exist_ok=True); (out / "eval_drafts.md").write_text(text + "\n")

if __name__ == "__main__": main()
