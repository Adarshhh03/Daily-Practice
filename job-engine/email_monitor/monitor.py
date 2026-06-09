import re
import imaplib
import email
import email.header
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from email.utils import parsedate_to_datetime

logger = logging.getLogger(__name__)


EMAIL_EVENT_PATTERNS = {
    "interview": [
        r"(?i)(interview|meeting|call|chat)\s+(invitation|invite|request|scheduled|confirmed)",
        r"(?i)(would\s+you\s+be\s+available|schedule\s+an?\s+interview)",
        r"(?i)(technical\s+interview|phone\s+screen|video\s+call|zoom|teams\s+meeting)",
        r"(?i)(next\s+step|next\s+round)",
        r"(?i)(moving\s+forward\s+with\s+you\b|we\s+(?:are|were)\s+moving\s+forward)",
        r"(?i)(excited\s+to\s+(speak|talk|chat|meet)\s+with\s+you)",
    ],
    "assessment": [
        r"(?i)(coding\s+(challenge|test|assessment)|take\s+home\s+test)",
        r"(?i)(hackerrank|codility|leetcode|codesignal|hackerearth)",
        r"(?i)(online\s+assessment|technical\s+test|skills\s+assessment)",
        r"(?i)(complete\s+(the\s+)?assessment|assignment\s+attached)",
    ],
    "rejection": [
        r"(?i)(unfortunately|regret\s+to\s+inform|we\s+will\s+not\s+be\s+(moving\s+)?forward)",
        r"(?i)(not\s+(selected|shortlisted|proceed|moving\s+forward)\s+with\s+your)",
        r"(?i)(decided\s+to\s+(pursue|move\s+forward\s+with)\s+(other|different)\s+candidate)",
        r"(?i)(position\s+(has\s+been\s+filled|filled|no\s+longer\s+available))",
        r"(?i)(wish\s+you\s+(all\s+the\s+)?best\s+in\s+your\s+(future\s+)?endeavors)",
    ],
    "offer": [
        r"(?i)(offer\s+(letter|of\s+employment|package)|employment\s+offer)",
        r"(?i)(pleased\s+to\s+offer|we\s+are\s+offering)",
        r"(?i)(congratulations.*position|position.*congratulations)",
        r"(?i)(joining\s+(date|bonus|package)|start\s+date\s+of)",
        r"(?i)(compensation\s+package|base\s+salary\s+of)",
    ],
    "follow_up": [
        r"(?i)(checking\s+in|following\s+up|just\s+wanted\s+to\s+check)",
        r"(?i)(status\s+(of\s+)?your\s+application|application\s+status)",
        r"(?i)(update\s+on\s+your\s+(application|candidacy))",
    ],
    "viewed": [
        r"(?i)(your\s+(application|resume)\s+(has\s+been\s+)?(received|reviewed|viewed))",
        r"(?i)(application\s+confirmation|we\s+received\s+your\s+application)",
        r"(?i)(thank\s+you\s+for\s+(applying|your\s+(application|interest)))",
    ],
}

SUBJECT_COMPANY_PATTERN = re.compile(
    r"(?:application|role|position|job)\s+(?:at|for|with|@)\s+([A-Za-z0-9\s\-&]+)",
    re.IGNORECASE,
)


def decode_header_value(header_value: str) -> str:
    if not header_value:
        return ""
    decoded_parts = []
    for part, charset in email.header.decode_header(header_value):
        if isinstance(part, bytes):
            charset = charset or "utf-8"
            try:
                decoded_parts.append(part.decode(charset, errors="replace"))
            except (LookupError, UnicodeDecodeError):
                decoded_parts.append(part.decode("utf-8", errors="replace"))
        else:
            decoded_parts.append(part)
    return "".join(decoded_parts)


def extract_email_body(msg) -> str:
    body = ""
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain":
                try:
                    charset = part.get_content_charset() or "utf-8"
                    body = part.get_payload(decode=True).decode(charset, errors="replace")
                    break
                except Exception:
                    continue
            elif content_type == "text/html" and not body:
                try:
                    charset = part.get_content_charset() or "utf-8"
                    html = part.get_payload(decode=True).decode(charset, errors="replace")
                    body = re.sub(r"<[^>]+>", " ", html)
                    body = re.sub(r"\s+", " ", body).strip()
                except Exception:
                    continue
    else:
        try:
            charset = msg.get_content_charset() or "utf-8"
            body = msg.get_payload(decode=True).decode(charset, errors="replace")
        except Exception:
            pass
    return body[:3000]


def classify_email(subject: str, body: str) -> str:
    combined = f"{subject} {body[:1000]}".lower()

    priority_order = ["offer", "interview", "assessment", "rejection", "viewed", "follow_up"]

    for event_type in priority_order:
        patterns = EMAIL_EVENT_PATTERNS.get(event_type, [])
        for pattern in patterns:
            if re.search(pattern, combined):
                return event_type

    return "unknown"


def extract_company_from_email(sender: str, subject: str, body: str) -> Optional[str]:
    match = SUBJECT_COMPANY_PATTERN.search(subject)
    if match:
        return match.group(1).strip()

    domain_match = re.search(r"@([A-Za-z0-9\-]+)\.", sender)
    if domain_match:
        domain = domain_match.group(1)
        if domain not in ("gmail", "yahoo", "outlook", "hotmail", "noreply", "no-reply"):
            return domain.title()

    return None


class EmailMonitor:
    def __init__(
        self,
        email_user: str,
        email_password: str,
        imap_host: str = "imap.gmail.com",
        imap_port: int = 993,
        use_ssl: bool = True,
    ):
        self.email_user = email_user
        self.email_password = email_password
        self.imap_host = imap_host
        self.imap_port = imap_port
        self.use_ssl = use_ssl

    def _connect(self) -> imaplib.IMAP4_SSL:
        if self.use_ssl:
            conn = imaplib.IMAP4_SSL(self.imap_host, self.imap_port)
        else:
            conn = imaplib.IMAP4(self.imap_host, self.imap_port)
        conn.login(self.email_user, self.email_password)
        return conn

    def check_emails(
        self,
        since_days: int = 7,
        known_applications: Optional[List[Dict]] = None,
    ) -> List[Dict]:
        events = []
        try:
            conn = self._connect()
            conn.select("INBOX")

            since_date = (datetime.now() - timedelta(days=since_days)).strftime("%d-%b-%Y")
            _, message_ids = conn.search(None, f"SINCE {since_date}")

            if not message_ids or not message_ids[0]:
                return events

            ids = message_ids[0].split()
            logger.info(f"Checking {len(ids)} emails since {since_date}")

            known_companies = {}
            if known_applications:
                for app in known_applications:
                    company = (app.get("company") or "").lower()
                    if company:
                        known_companies[company] = app.get("id")

            for msg_id in ids[-100:]:
                try:
                    _, msg_data = conn.fetch(msg_id, "(RFC822)")
                    raw_email = msg_data[0][1]
                    msg = email.message_from_bytes(raw_email)

                    subject = decode_header_value(msg.get("Subject", ""))
                    sender = decode_header_value(msg.get("From", ""))
                    date_str = msg.get("Date", "")

                    try:
                        email_date = parsedate_to_datetime(date_str) if date_str else datetime.utcnow()
                    except Exception:
                        email_date = datetime.utcnow()

                    body = extract_email_body(msg)
                    event_type = classify_email(subject, body)

                    if event_type == "unknown":
                        continue

                    company_name = extract_company_from_email(sender, subject, body)
                    application_id = None
                    if company_name and known_companies:
                        application_id = known_companies.get(company_name.lower())

                    snippet = (subject + " " + body[:200]).strip()
                    events.append({
                        "email_subject": subject,
                        "email_from": sender,
                        "email_date": email_date,
                        "event_type": event_type,
                        "raw_snippet": snippet[:500],
                        "company_hint": company_name,
                        "application_id": application_id,
                    })

                except Exception as e:
                    logger.warning(f"Error processing email {msg_id}: {e}")

            conn.logout()
            logger.info(f"Found {len(events)} job-related emails")

        except imaplib.IMAP4.error as e:
            logger.error(f"IMAP error: {e}")
        except Exception as e:
            logger.error(f"Email monitor error: {e}")

        return events

    def get_application_status_from_events(self, events: List[Dict]) -> Dict[int, str]:
        status_map = {}
        priority = {
            "offer": 7,
            "interview": 6,
            "assessment": 5,
            "follow_up": 4,
            "viewed": 3,
            "rejection": 2,
            "unknown": 1,
        }

        for event in events:
            app_id = event.get("application_id")
            if not app_id:
                continue
            event_type = event.get("event_type", "unknown")
            current = status_map.get(app_id, "unknown")
            if priority.get(event_type, 0) > priority.get(current, 0):
                status_map[app_id] = event_type

        return status_map
