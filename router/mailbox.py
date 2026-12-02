"""Gmail over IMAP and SMTP, authenticated with an app password.

An app password works with plain login, so there is no OAuth flow, no Cloud
Console project and no restricted-scope review. Turn on 2-step verification,
then create one at https://myaccount.google.com/apppasswords
"""
import email
import imaplib
import smtplib
from email.header import decode_header, make_header
from email.message import EmailMessage

from . import config


def _decode(value):
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value)))
    except Exception:
        return str(value)


def _body(msg):
    """Plain-text body, preferring text/plain over any HTML alternative."""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and \
               "attachment" not in str(part.get("Content-Disposition", "")):
                try:
                    return part.get_payload(decode=True).decode(
                        part.get_content_charset() or "utf-8", errors="replace")
                except Exception:
                    continue
        return ""
    try:
        return msg.get_payload(decode=True).decode(
            msg.get_content_charset() or "utf-8", errors="replace")
    except Exception:
        return str(msg.get_payload())


def fetch_unseen(limit=20):
    """Return unread messages as dicts. Does not mark them read."""
    out = []
    with imaplib.IMAP4_SSL(config.IMAP_HOST) as M:
        M.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
        M.select("INBOX")
        typ, data = M.search(None, "UNSEEN")
        if typ != "OK":
            return out
        ids = data[0].split()[-limit:]
        for num in ids:
            typ, raw = M.fetch(num, "(BODY.PEEK[])")
            if typ != "OK":
                continue
            msg = email.message_from_bytes(raw[0][1])
            out.append({
                "message_id": _decode(msg.get("Message-ID")) or f"no-id-{num.decode()}",
                "sender":     _decode(msg.get("From")),
                "subject":    _decode(msg.get("Subject")),
                "date":       _decode(msg.get("Date")),
                "body":       _body(msg),
                "uid":        num.decode(),
            })
    return out


def mark_seen(uids):
    if not uids:
        return
    with imaplib.IMAP4_SSL(config.IMAP_HOST) as M:
        M.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
        M.select("INBOX")
        for uid in uids:
            M.store(uid, "+FLAGS", "\\Seen")


def forward(to_address, original, department, confidence):
    """Forward a message, keeping the original sender reachable via Reply-To."""
    out = EmailMessage()
    out["From"] = config.GMAIL_ADDRESS
    out["To"] = to_address
    out["Subject"] = f"[{department}] {original['subject']}"
    out["Reply-To"] = original["sender"]
    out["X-Original-From"] = original["sender"]
    out["X-Routed-Department"] = department
    out["X-Routing-Confidence"] = f"{confidence:.4f}"
    out.set_content(
        f"Routed automatically to {department} (confidence {confidence:.2f}).\n"
        f"From: {original['sender']}\n"
        f"Date: {original['date']}\n"
        f"{'-' * 60}\n\n{original['body']}")

    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT) as s:
        s.starttls()
        s.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
        s.send_message(out)
