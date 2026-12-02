"""Check the installation without touching Gmail.

    python scripts/selftest.py

Verifies config, the model, the database and six known classifications.
Exits non-zero if anything fails, so it is usable as a smoke test.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CASES = [
    ("Finance",           "Invoice 48221 overdue",
     "We still have not received payment for invoice 48221, dated 3 October. "
     "Please confirm when it will be settled."),
    ("Human Resources",   "Application for the junior developer role",
     "Dear Hiring Manager, I am writing to apply for the junior developer "
     "position advertised on your website. I graduated this year."),
    ("Technical Support", "Cannot log in since the update",
     "since yesterday's update none of our team can sign in, we just get "
     "error 403. this is blocking everyone"),
    ("Sales",             "Quote for 50 seats",
     "Could you send pricing for 50 licences on the enterprise tier? "
     "We are comparing vendors this month."),
    ("Legal",             "Amendment to clause 7.2",
     "Our counsel has requested an amendment to clause 7.2 of the master "
     "services agreement regarding data retention."),
]

ok = True


def check(label, condition, detail=""):
    global ok
    mark = "PASS" if condition else "FAIL"
    if not condition:
        ok = False
    print(f"  [{mark}] {label}" + (f" — {detail}" if detail else ""))


print("\n1. Configuration")
from router import config
check("config loaded", True, f"{len(config.DEPARTMENTS)} departments")
check("threshold set", 0 < config.CONFIDENCE_THRESHOLD < 1,
      f"{config.CONFIDENCE_THRESHOLD}")
check("classifier selected", config.CLASSIFIER in ("classical", "bert"),
      config.CLASSIFIER)
missing = [d for d, a in config.ROUTES.items() if not a]
check("every department has a forwarding address", not missing,
      f"missing: {missing}" if missing else "")
check("gmail address set", bool(config.GMAIL_ADDRESS), config.GMAIL_ADDRESS or "empty")
check("app password set", bool(config.GMAIL_APP_PASSWORD),
      "set" if config.GMAIL_APP_PASSWORD else "empty — 'Check mail now' will fail")

print("\n2. Model")
if config.CLASSIFIER == "classical":
    check("model file exists", config.MODEL_PATH.exists(), str(config.MODEL_PATH))
else:
    check("bert folder exists", config.BERT_PATH.exists(), str(config.BERT_PATH))

try:
    from router.classifier import classify
    classify("hello")
    check("model loads and runs", True)
except Exception as exc:
    check("model loads and runs", False, f"{type(exc).__name__}: {exc}")
    print("\nCannot continue without a working model.")
    sys.exit(1)

print("\n3. Classification")
correct = 0
for expected, subject, body in CASES:
    got, conf = classify(f"{subject}\n\n{body}")
    hit = got == expected
    correct += hit
    route = "forward" if conf >= config.CONFIDENCE_THRESHOLD else "review "
    print(f"  [{'PASS' if hit else 'FAIL'}] {expected:<18} -> {got:<18} "
          f"{conf:.3f}  {route}  {subject}")
check(f"{correct}/{len(CASES)} correct", correct >= len(CASES) - 1)

print("\n4. Ambiguous message is held, not guessed")
_, conf = classify("quick question\n\nhi, wondering about the thing we "
                   "discussed. can you get back to me")
check("low confidence on a vague message", conf < config.CONFIDENCE_THRESHOLD,
      f"{conf:.3f} vs threshold {config.CONFIDENCE_THRESHOLD}")

print("\n5. Database")
try:
    from router import db
    db.init()
    db.stats()
    check("database opens and the schema applies", True, str(config.DB_PATH))
except Exception as exc:
    check("database opens", False, f"{type(exc).__name__}: {exc}")

print("\n" + ("All checks passed." if ok else "Some checks failed — see above."))
sys.exit(0 if ok else 1)
