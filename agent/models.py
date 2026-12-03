"""List the chat models your Groq key can use:  python -m agent.models
Reads GROQ_API_KEY from .env (or the environment). Never prints the key."""
import json, os, sys, urllib.error, urllib.request
from . import draft   # importing draft loads .env

def main():
    key = os.getenv("GROQ_API_KEY")
    if not key: sys.exit("GROQ_API_KEY is not set. Add it to .env first.")
    req = urllib.request.Request("https://api.groq.com/openai/v1/models", headers={"authorization": "Bearer " + key, "user-agent": draft.UA})
    try: data = json.load(urllib.request.urlopen(req, timeout=30))["data"]
    except urllib.error.HTTPError as e: sys.exit(f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:200]}")
    skip = ("whisper", "guard", "tts", "embed", "playai", "distil-whisper")
    ids = sorted(m["id"] for m in data)
    print("Chat models (try one of these as GROQ_MODEL):")
    for i in ids:
        if not any(s in i.lower() for s in skip): print("  " + i)
    print("\nOther models (not for chat):", ", ".join(i for i in ids if any(s in i.lower() for s in skip)) or "none")

if __name__ == "__main__": main()
