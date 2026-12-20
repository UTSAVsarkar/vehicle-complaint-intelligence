"""Deterministic safety guardrails and an offline fallback classifier.

The LLM does the heavy lifting. These rules exist so that
  1. safety-critical wording can never be under-classified, and
  2. the service still answers if the model endpoint is down or rate-limited.
"""
import re

from .schemas import IssueType, LLMAnalysis, Severity

SAFETY_TERMS = [
    "brake failure", "brakes failed", "no brakes", "brake pedal went to the floor",
    "airbag", "steering lock", "steering locked", "lost steering", "caught fire",
    "on fire", "fire", "smoke", "fuel leak", "gas leak", "accident", "crash",
    "rollover", "stalled on the highway", "stalled on highway", "sudden acceleration",
    "unintended acceleration", "seatbelt failed", "brake pedal went", "unsafe to drive",
    "not safe to drive", "barely avoided", "almost hit", "nearly hit", "almost crashed",
    "nearly crashed", "near miss",
]

ELECTRICAL_TERMS = [
    "battery", "alternator", "infotainment", "touchscreen", "screen", "wiring",
    "sensor", "headlight", "headlights", "ac", "a/c", "dashboard light", "warning light",
    "bluetooth", "software", "fuse", "power window", "central locking", "ecu",
]

SERVICE_TERMS = [
    "service center", "service centre", "dealer", "dealership", "refund", "rude",
    "delay", "delayed", "billing", "overcharged", "warranty", "appointment",
    "customer care", "no response", "invoice", "staff",
]

MEDIUM_TERMS = [
    "noise", "vibration", "leak", "leaking", "stall", "stalling", "not starting",
    "overheat", "overheating", "jerk", "jerking", "shaking", "grinding", "squeal",
]

COMPONENTS = {
    "brakes": ["brake", "brakes"],
    "engine": ["engine", "stall", "overheat", "misfire"],
    "transmission": ["gearbox", "transmission", "clutch", "gear"],
    "steering": ["steering"],
    "battery / charging": ["battery", "alternator"],
    "infotainment": ["infotainment", "touchscreen", "bluetooth", "screen"],
    "air conditioning": ["ac", "a/c", "air conditioning", "cooling"],
    "airbags / restraints": ["airbag", "seatbelt"],
    "suspension": ["suspension", "shock", "vibration"],
    "service process": ["service center", "service centre", "dealer", "billing", "refund", "appointment"],
}


def _has(text: str, terms: list[str]) -> bool:
    return any(re.search(rf"(?<![\w]){re.escape(t)}(?![\w])", text) for t in terms)


def has_safety_terms(text: str) -> bool:
    return _has(text.lower(), SAFETY_TERMS)


def detect_component(text: str) -> str:
    low = text.lower()
    for name, terms in COMPONENTS.items():
        if _has(low, terms):
            return name
    return "general"


def rule_based_analysis(text: str) -> LLMAnalysis:
    low = text.lower()
    safety = has_safety_terms(text)

    if _has(low, SERVICE_TERMS):
        issue = IssueType.SERVICE
    elif _has(low, ELECTRICAL_TERMS):
        issue = IssueType.ELECTRICAL
    else:
        issue = IssueType.MECHANICAL

    if safety:
        severity = Severity.HIGH
    elif _has(low, MEDIUM_TERMS):
        severity = Severity.MEDIUM
    else:
        severity = Severity.LOW

    summary = text.strip().replace("\n", " ")
    summary = summary if len(summary) <= 140 else summary[:137].rstrip() + "..."

    return LLMAnalysis(
        issue_type=issue,
        severity=severity,
        affected_component=detect_component(text),
        summary=summary,
        safety_critical=safety,
        recommended_action=(
            "Contact the customer immediately and arrange an urgent inspection."
            if severity == Severity.HIGH
            else "Review the complaint and schedule a follow-up with the customer."
        ),
    )


def apply_guardrails(result: LLMAnalysis, text: str) -> LLMAnalysis:
    """Never let safety wording slip below High, whatever the model said."""
    if has_safety_terms(text) and result.severity != Severity.HIGH:
        result = result.model_copy(update={"severity": Severity.HIGH, "safety_critical": True})
    return result
