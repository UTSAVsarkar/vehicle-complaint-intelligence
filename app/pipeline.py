"""The orchestrator. One LangChain runnable chain runs every step in order:

    complaint -> classify (Hugging Face LLM) -> log to Google Sheets -> [High severity?] -> email escalation
"""
from functools import lru_cache

from langchain_core.runnables import RunnableBranch, RunnableLambda, RunnablePassthrough

from .analyzer import analyze
from .integrations import log_to_sheet, send_escalation
from .schemas import ComplaintIn, ComplaintOut


def _classify(payload: ComplaintIn) -> ComplaintOut:
    return analyze(payload)


def _log(result: ComplaintOut) -> ComplaintOut:
    result.logged_to_sheets = log_to_sheet(result)
    return result


def _escalate(result: ComplaintOut) -> ComplaintOut:
    result.escalation_email_sent = send_escalation(result)
    return result


@lru_cache(maxsize=1)
def get_pipeline():
    route = RunnableBranch(
        (lambda r: r.escalate, RunnableLambda(_escalate)),  # High severity -> email
        RunnablePassthrough(),                              # otherwise nothing more to do
    )
    return RunnableLambda(_classify) | RunnableLambda(_log) | route


def process_complaint(payload: ComplaintIn) -> ComplaintOut:
    return get_pipeline().invoke(payload)
