"""Run this first:  python check_groq.py

Checks, in order: key is set -> Groq accepts it -> the model answers -> the full
LangChain chain returns valid structured JSON for a sample complaint.
"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

OK, BAD = "[ok]  ", "[fail]"
model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
key = os.getenv("GROQ_API_KEY", "").strip()

# 1. key present
if not key or key.startswith("gsk_xxx"):
    sys.exit(f"{BAD} GROQ_API_KEY is not set. Copy .env.example to .env and paste your key "
             "(create one at https://console.groq.com/keys).")
if not key.startswith("gsk_"):
    print(f"{BAD} Key does not start with 'gsk_'. Check you copied the whole key.")
print(f"{OK} Key found ({key[:7]}...{key[-4:]}), model: {model}")

# 2. Groq accepts the key and the model replies
try:
    import groq
    from langchain_groq import ChatGroq

    reply = ChatGroq(model=model, temperature=0, max_tokens=10, api_key=key).invoke("Reply with the single word: ready")
    print(f"{OK} Groq replied: {reply.content.strip()!r}")
except groq.AuthenticationError:
    sys.exit(f"{BAD} Groq rejected the key (401). Create a new one at https://console.groq.com/keys")
except groq.NotFoundError:
    sys.exit(f"{BAD} Model '{model}' was not found. Pick a current one from https://console.groq.com/docs/models "
             "and set GROQ_MODEL in .env.")
except groq.RateLimitError:
    sys.exit(f"{BAD} Rate limit hit (429). The key works; wait a minute and retry.")
except groq.APIConnectionError as e:
    sys.exit(f"{BAD} Could not reach api.groq.com: {e.__cause__ or e}. Check your internet, VPN or proxy.")
except Exception as e:
    sys.exit(f"{BAD} Unexpected error: {type(e).__name__}: {e}")

# 3. full chain returns valid structured output (errors are NOT hidden by the rules fallback here)
from app.analyzer import get_chain  # noqa: E402

samples = [
    "The brake pedal went almost to the floor on the highway and I barely avoided a truck.",
    "The infotainment screen freezes for a few seconds when Bluetooth connects.",
]
try:
    chain = get_chain()
    for text in samples:
        r = chain.invoke({"complaint": text, "vehicle": "not provided"})
        print(f"{OK} {r.issue_type.value:<10} {r.severity.value:<6} | {r.affected_component} | {text[:50]}...")
except Exception as e:
    sys.exit(f"{BAD} The model replied but the output could not be parsed: {type(e).__name__}: {e}\n"
             "       Try again, or switch GROQ_MODEL to llama-3.3-70b-versatile.")

print(f"\n{OK} All good. Start the app with: streamlit run streamlit_app.py")
