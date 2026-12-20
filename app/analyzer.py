"""LangChain chain: prompt -> chat model (Groq by default) -> Pydantic parser."""
import logging
import os
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache

from .rules import apply_guardrails, rule_based_analysis
from .schemas import ComplaintIn, ComplaintOut, LLMAnalysis, Severity

log = logging.getLogger("analyzer")

SYSTEM_PROMPT = """You are a triage assistant for a vehicle service company.
Read the customer complaint and return a structured analysis.

Rules:
- issue_type: "Mechanical" (engine, brakes, gearbox, suspension, body), "Electrical" (battery, wiring, sensors, infotainment, lights, AC) or "Service" (dealer behaviour, delays, billing, warranty, communication).
- severity: "High" if there is any risk to safety or the vehicle cannot be driven, "Medium" if it affects use but is not dangerous, "Low" for minor or cosmetic problems.
- safety_critical is true only when occupants or others could be hurt.
- Base your answer only on the complaint text. Do not invent details.

{format_instructions}"""


def llm_status() -> tuple[str, str, bool]:
    """(provider, model, api key present) for the UI."""
    if os.getenv("LLM_PROVIDER", "groq").lower() == "huggingface":
        return "Hugging Face", os.getenv("HF_MODEL_ID", "Qwen/Qwen2.5-7B-Instruct"), bool(os.getenv("HUGGINGFACEHUB_API_TOKEN"))
    return "Groq", os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"), bool(os.getenv("GROQ_API_KEY"))


def _build_llm():
    if os.getenv("LLM_PROVIDER", "groq").lower() == "huggingface":
        from langchain_huggingface import ChatHuggingFace, HuggingFaceEndpoint  # pip install langchain-huggingface

        return ChatHuggingFace(llm=HuggingFaceEndpoint(
            repo_id=os.getenv("HF_MODEL_ID", "Qwen/Qwen2.5-7B-Instruct"),
            task="text-generation", max_new_tokens=400, temperature=0.1,
            huggingfacehub_api_token=os.environ["HUGGINGFACEHUB_API_TOKEN"],
        ))

    from langchain_groq import ChatGroq

    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=0, max_tokens=400, api_key=os.environ["GROQ_API_KEY"],
    )


@lru_cache(maxsize=1)
def get_chain():
    from langchain_core.output_parsers import PydanticOutputParser
    from langchain_core.prompts import ChatPromptTemplate

    parser = PydanticOutputParser(pydantic_object=LLMAnalysis)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", SYSTEM_PROMPT),
            ("human", "Vehicle: {vehicle}\n\nComplaint:\n{complaint}"),
        ]
    ).partial(format_instructions=parser.get_format_instructions())
    return (prompt | _build_llm() | parser).with_retry(stop_after_attempt=2)


def analyze(payload: ComplaintIn) -> ComplaintOut:
    start = time.perf_counter()
    source = "llm"

    try:
        analysis: LLMAnalysis = get_chain().invoke(
            {"complaint": payload.complaint_text, "vehicle": payload.vehicle or "not provided"}
        )
    except Exception as exc:  # missing key, rate limit, bad JSON from the model...
        log.warning("LLM call failed (%s); using rules fallback", exc)
        analysis = rule_based_analysis(payload.complaint_text)
        source = "rules-fallback"

    analysis = apply_guardrails(analysis, payload.complaint_text)

    return ComplaintOut(
        **analysis.model_dump(),
        complaint_id=f"VC-{uuid.uuid4().hex[:8].upper()}",
        customer_name=payload.customer_name,
        vehicle=payload.vehicle,
        contact_email=payload.contact_email,
        complaint_text=payload.complaint_text,
        escalate=analysis.severity == Severity.HIGH,
        source=source,
        latency_ms=int((time.perf_counter() - start) * 1000),
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
