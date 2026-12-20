"""Google Sheets logging and SMTP escalation emails. Both are optional:
if the env vars are missing the step is skipped and reported as not done."""
import json
import logging
import os
import smtplib
from email.message import EmailMessage

from .schemas import ComplaintOut

log = logging.getLogger("integrations")

HEADERS = [
    "complaint_id", "created_at", "customer_name", "vehicle", "issue_type", "severity",
    "affected_component", "safety_critical", "summary", "recommended_action", "complaint_text",
]


def sheets_configured() -> bool:
    return bool(os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON") and os.getenv("GOOGLE_SHEET_ID"))


def email_configured() -> bool:
    return all(os.getenv(k) for k in ("SMTP_USER", "SMTP_PASSWORD", "ESCALATION_EMAIL"))


def _credentials() -> dict:
    raw = os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"].strip()
    if raw.startswith("{"):
        return json.loads(raw)
    with open(raw) as f:
        return json.load(f)


def log_to_sheet(r: ComplaintOut) -> bool:
    if not sheets_configured():
        return False
    try:
        import gspread

        gc = gspread.service_account_from_dict(_credentials())
        sh = gc.open_by_key(os.environ["GOOGLE_SHEET_ID"])
        tab = os.getenv("GOOGLE_SHEET_TAB", "Complaints")
        try:
            ws = sh.worksheet(tab)
        except gspread.WorksheetNotFound:
            ws = sh.add_worksheet(title=tab, rows=1000, cols=len(HEADERS))
        if not ws.row_values(1):
            ws.append_row(HEADERS)
        data = r.model_dump(mode="json")
        ws.append_row([str(data.get(h, "")) for h in HEADERS], value_input_option="USER_ENTERED")
        return True
    except Exception as exc:
        log.error("Google Sheets logging failed: %s", exc)
        return False


def send_escalation(r: ComplaintOut) -> bool:
    if not email_configured():
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[HIGH SEVERITY] {r.affected_component} complaint {r.complaint_id}"
        msg["From"] = os.environ["SMTP_USER"]
        msg["To"] = os.environ["ESCALATION_EMAIL"]
        msg.set_content(
            f"High-severity vehicle complaint\n\n"
            f"ID: {r.complaint_id}\nCustomer: {r.customer_name or 'n/a'}\nVehicle: {r.vehicle or 'n/a'}\n"
            f"Issue type: {r.issue_type.value}\nComponent: {r.affected_component}\n"
            f"Safety critical: {'yes' if r.safety_critical else 'no'}\n\n"
            f"Summary: {r.summary}\n\nRecommended action: {r.recommended_action}\n\n"
            f"Original complaint:\n{r.complaint_text}\n"
        )
        with smtplib.SMTP(os.getenv("SMTP_HOST", "smtp.gmail.com"), int(os.getenv("SMTP_PORT", "587")), timeout=20) as s:
            s.starttls()
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            s.send_message(msg)
        return True
    except Exception as exc:
        log.error("Escalation email failed: %s", exc)
        return False
