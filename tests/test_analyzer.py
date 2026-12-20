from app.pipeline import process_complaint
from app.rules import apply_guardrails, rule_based_analysis
from app.schemas import ComplaintIn, IssueType, LLMAnalysis, Severity


def test_brake_failure_is_high_and_mechanical():
    r = rule_based_analysis("My brakes failed on the highway and I almost crashed.")
    assert r.severity == Severity.HIGH and r.safety_critical
    assert r.issue_type == IssueType.MECHANICAL


def test_infotainment_is_low_electrical():
    r = rule_based_analysis("The infotainment screen is slow to load sometimes.")
    assert r.issue_type == IssueType.ELECTRICAL and r.severity == Severity.LOW


def test_service_complaint():
    r = rule_based_analysis("The service center was rude and the billing was wrong.")
    assert r.issue_type == IssueType.SERVICE


def test_near_miss_brake_wording_is_high():
    r = rule_based_analysis("The brake pedal went almost to the floor and I barely avoided hitting a truck.")
    assert r.severity == Severity.HIGH


def test_guardrail_overrides_low_model_output():
    low = LLMAnalysis(
        issue_type=IssueType.MECHANICAL, severity=Severity.LOW, affected_component="x",
        summary="s", safety_critical=False, recommended_action="a",
    )
    fixed = apply_guardrails(low, "There was smoke coming from the engine bay")
    assert fixed.severity == Severity.HIGH and fixed.safety_critical


def test_pipeline_without_credentials(monkeypatch):
    for k in ("GROQ_API_KEY", "HUGGINGFACEHUB_API_TOKEN", "GOOGLE_SERVICE_ACCOUNT_JSON", "GOOGLE_SHEET_ID",
              "SMTP_USER", "SMTP_PASSWORD", "ESCALATION_EMAIL"):
        monkeypatch.delenv(k, raising=False)
    r = process_complaint(ComplaintIn(complaint_text="Airbag light stays on and the car smells of smoke."))
    assert r.severity == Severity.HIGH and r.escalate
    assert r.source == "rules-fallback"
    assert r.logged_to_sheets is False and r.escalation_email_sent is False


def test_email_only_sent_for_high(monkeypatch):
    sent = []
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("app.pipeline.log_to_sheet", lambda r: True)
    monkeypatch.setattr("app.pipeline.send_escalation", lambda r: sent.append(r.complaint_id) or True)
    low = process_complaint(ComplaintIn(complaint_text="The infotainment screen is a bit slow sometimes."))
    assert sent == [] and low.logged_to_sheets and not low.escalation_email_sent
    high = process_complaint(ComplaintIn(complaint_text="There is smoke coming from under the bonnet."))
    assert sent == [high.complaint_id] and high.escalation_email_sent


def test_groq_chain_builds_and_parses(monkeypatch):
    """Chain wiring works: a fake chat model's JSON reply is parsed into the schema."""
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    from app import analyzer

    reply = ('{"issue_type": "Electrical", "severity": "Medium", "affected_component": "battery", '
             '"summary": "Battery drains overnight.", "safety_critical": false, '
             '"recommended_action": "Test the battery."}')
    monkeypatch.setattr(analyzer, "_build_llm", lambda: FakeListChatModel(responses=[reply]))
    analyzer.get_chain.cache_clear()
    r = process_complaint(ComplaintIn(complaint_text="Battery is dead every morning after parking."))
    analyzer.get_chain.cache_clear()
    assert r.source == "llm" and r.issue_type == IssueType.ELECTRICAL and r.severity == Severity.MEDIUM
