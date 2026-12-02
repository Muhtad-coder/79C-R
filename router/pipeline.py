"""Poll, classify, route. One pass over the unread mail."""
from datetime import datetime

from . import config, db
from .classifier import classify
from .mailbox import fetch_unseen, forward, mark_seen


def run_once(limit=20):
    """Returns a summary: how many were read, forwarded, and held for review."""
    db.init()
    messages = fetch_unseen(limit=limit)
    forwarded = held = skipped = 0
    handled_uids = []

    for m in messages:
        if db.seen(m["message_id"]):
            skipped += 1
            handled_uids.append(m["uid"])
            continue

        text = f"{m['subject']}\n\n{m['body']}"
        department, confidence = classify(text)
        above = confidence >= config.CONFIDENCE_THRESHOLD

        if above:
            target = config.ROUTES.get(department, "")
            if target:
                forward(target, m, department, confidence)
            forwarded += 1
            status, final = "forwarded", department
        else:
            held += 1
            status, final = "review", None

        db.add(message_id=m["message_id"],
               received_at=m["date"] or datetime.now().isoformat(timespec="seconds"),
               sender=m["sender"], subject=m["subject"], body=m["body"],
               predicted=department, confidence=confidence,
               final_department=final, status=status)
        handled_uids.append(m["uid"])

    mark_seen(handled_uids)
    return {"read": len(messages), "forwarded": forwarded,
            "review": held, "already_seen": skipped}
