# Vehicle Complaint Intelligence System

Paste a customer complaint, press submit, and a LangChain pipeline classifies it, logs it and escalates it if it's dangerous.

**Stack:** Streamlit · LangChain · Groq (Llama 3.3) · Google Sheets · SMTP

<!-- Add a screenshot: save it as docs/screenshot.png and uncomment -->
<!-- ![UI](docs/screenshot.png) -->

## How it works

```mermaid
flowchart LR
    UI[Streamlit UI<br/>submit] --> C[LangChain pipeline]
    C --> L[1. Classify<br/>Groq LLM + parser]
    L --> G[2. Safety guardrails]
    G --> S[3. Log to Google Sheets]
    S --> B{4. Severity High?}
    B -->|yes| E[Email escalation]
    B -->|no| R[Result]
    E --> R
    R --> UI
```

The pipeline lives in `app/pipeline.py` as one LangChain chain: `classify | log | branch(High -> email)`.

Each complaint becomes validated structured data:

| Field | Values |
|---|---|
| Issue type | Mechanical, Electrical, Service |
| Severity | Low, Medium, High |
| Also returned | affected component, summary, safety flag, recommended action |

Safety wording (brake failure, airbag, smoke, fire, near misses...) always forces severity to High. If the model is unreachable or rate-limited (the free tier has limits), a rules-based classifier answers and the result is marked `rules-fallback`.

## Run it

```bash
git clone https://github.com/<your-username>/vehicle-complaint-intelligence.git
cd vehicle-complaint-intelligence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # add your free Groq key: console.groq.com/keys
streamlit run streamlit_app.py
```

It works with only the Groq key. Test the key first with `python check_groq.py`. Google Sheets and email are optional extras.

## Optional: Google Sheets logging

1. In Google Cloud create a service account, enable the Google Sheets API, download its key as `service_account.json`.
2. Create a Google Sheet and share it (Editor) with the service account's email.
3. Set `GOOGLE_SERVICE_ACCOUNT_JSON` and `GOOGLE_SHEET_ID` in `.env`. The `Complaints` tab and header row are created for you.

## Optional: escalation email

1. For Gmail, turn on 2-step verification and create an App Password.
2. Set `SMTP_USER`, `SMTP_PASSWORD` and `ESCALATION_EMAIL` in `.env`.

## Configuration

| Variable | Purpose |
|---|---|
| `GROQ_API_KEY` | Free key from console.groq.com/keys |
| `GROQ_MODEL` | Default `llama-3.3-70b-versatile`; see console.groq.com/docs/models |
| `LLM_PROVIDER` | Optional: `huggingface` to use Hugging Face Inference instead (also needs `pip install langchain-huggingface`, `HUGGINGFACEHUB_API_TOKEN`, `HF_MODEL_ID`) |
| `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEET_ID`, `GOOGLE_SHEET_TAB` | Sheets logging |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `ESCALATION_EMAIL` | Escalation email |

## Deploy on Streamlit Community Cloud

Push to GitHub, create an app pointing at `streamlit_app.py`, and paste the same variables into the app's **Secrets** as `KEY = "value"` lines. For `GOOGLE_SERVICE_ACCOUNT_JSON` paste the whole JSON as a single-quoted string.

## Project structure

```
streamlit_app.py     UI
check_groq.py        Run first: tests your Groq key, model and the chain
app/
  pipeline.py        LangChain orchestrator: classify -> log -> escalate
  analyzer.py        Prompt -> Groq chat model -> Pydantic parser
  rules.py           Safety guardrails and fallback classifier
  integrations.py    Google Sheets and SMTP email
  schemas.py         Data models
tests/               pytest suite (run: pytest)
```
