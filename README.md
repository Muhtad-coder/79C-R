# Mail router

Reads a shared Gmail inbox, classifies each message by department, forwards the
confident ones, holds the uncertain ones for review, and shows every decision in
one table.

Built for the graduation project *Comparison of Classical and Transformer-Based
Methods for Automatic Email Classification and Departmental Routing*. The
experiments are the research; this application demonstrates them.

**Departments:** Human Resources · Finance · Sales · Technical Support · Legal

---

## Quick start

Requires **Python 3.9 or newer**. Nothing else — no Node, no build step, no GPU.

```bash
tar xzf mail_router.tar.gz && cd app

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # edit it, see below
uvicorn router.app:app --reload --port 8000
```

Open <http://localhost:8000>.

A trained model ships in `models/classical.joblib`, so the **Try a message** box
works immediately — you can classify pasted text before configuring Gmail at
all. Only **Check mail now** needs the mailbox.

---

## Configuring `.env`

| Key | What it is |
|---|---|
| `GMAIL_ADDRESS` | The shared inbox the system reads |
| `GMAIL_APP_PASSWORD` | A 16-character app password, not your login password |
| `DEPT_*` | Where each department's mail is forwarded |
| `CLASSIFIER` | `classical` or `bert` |
| `CONFIDENCE_THRESHOLD` | Below this, a message waits for human review |
| `DB_PATH` | SQLite file, created on first run |

### Getting a Gmail app password

1. Turn on 2-step verification for the account.
2. Go to <https://myaccount.google.com/apppasswords>, create one, and paste it
   into `.env` (spaces are fine).

Plain IMAP and SMTP login works with an app password, so there is no OAuth flow,
no Google Cloud project and no restricted-scope review. Google rejects ordinary
passwords for IMAP, so this step is not optional.

### Department addresses

The example uses plus-aliases on one account:

```
DEPT_HUMAN_RESOURCES=salehmuhtad+hr@gmail.com
DEPT_FINANCE=salehmuhtad+finance@gmail.com
```

These all land back in the same inbox but carry a distinct `To:` address, which
is enough to demonstrate routing without creating five mailboxes. Replace them
with real addresses if you have them.

---

## The confidence threshold

This is the parameter the research produced, and it should not be guessed.

For each model, the precision–coverage analysis gives the threshold that holds
precision at a chosen level:

| Model | 95% precision | Coverage | 99% precision |
|---|---|---|---|
| Classical (TF-IDF + LogReg) | **0.303** | 71% | 0.374 |
| BERT | **0.850** | 89% | 0.988 |

Messages above the threshold are forwarded; the rest wait in the review queue.
**Change the threshold whenever you change the classifier** — the two models
produce probabilities on different scales, and using BERT's threshold with the
classical model would hold back almost everything.

---

## How a message flows through the system

```
IMAP: fetch unread
   → strip signatures and quoted replies
   → classify(text) -> (department, confidence)
   → confidence >= threshold ?
        yes -> SMTP forward to that department, status "forwarded"
        no  -> hold, status "review"
   → write the message, prediction and confidence to SQLite
   → mark the message read
```

A human reassigning a message in the table sets status `corrected`. Those
corrections accumulate as additional labelled data.

---

## Project layout

| File | What it does |
|---|---|
| `router/config.py` | Reads `.env`; departments, routes, threshold |
| `router/classifier.py` | `classify(text)` plus both model implementations |
| `router/mailbox.py` | IMAP fetch, SMTP forward, MIME decoding |
| `router/pipeline.py` | One polling pass: fetch, classify, route, record |
| `router/db.py` | SQLite schema and queries |
| `router/app.py` | FastAPI — the JSON API and the static page |
| `router/train.py` | Fits and pickles the classical model |
| `static/app.jsx` | React components: `App`, `TryBox`, `Row` |
| `static/app.css` | Styles, including dark mode |
| `static/index.html` | Page shell and CDN script tags |

### The front end

React 18 from a CDN, transpiled in the browser by Babel standalone. No
`npm install`, no `node_modules`, no second dev server — FastAPI serves
`static/index.html` and the browser does the rest. If you later want a build
pipeline, `app.jsx` drops into a Vite project almost unchanged.

### The API

`GET /api/state` · `POST /api/check` · `POST /api/classify` · `POST /api/correct`

Interactive documentation is generated at <http://localhost:8000/docs>, which
makes a useful screenshot for the report.

---

## Retraining the classical model

The shipped model was trained on the 420-message training partition of the
purpose-built corpus. To retrain:

```bash
python -m router.train --data data/gen_train.csv
```

Takes about a tenth of a second and prints a 5-fold cross-validated macro-F1
(0.863 ± 0.038 on the current data).

---

## Swapping in BERT

**In Colab, after fine-tuning**, set the label names before saving — without
this the exported model reports `LABEL_0` … `LABEL_4` and the dashboard will
show those instead of department names:

```python
model.config.id2label = {i: l for i, l in enumerate(LABELS)}
model.config.label2id = {l: i for i, l in enumerate(LABELS)}
model.save_pretrained('/content/drive/MyDrive/grad_project/bert_export')
tok.save_pretrained('/content/drive/MyDrive/grad_project/bert_export')
```

**Locally:**

```bash
pip install torch transformers        # ~2.5 GB
# copy the exported folder to models/bert/
```

Then in `.env`:

```
CLASSIFIER=bert
CONFIDENCE_THRESHOLD=0.850
```

Nothing else changes — both models sit behind the same
`classify(text) -> (department, confidence)` interface. Expect 100–300 ms per
message on CPU, which is irrelevant for mail arriving one at a time.

---

## Demonstrating it

1. Open the dashboard and paste a message into **Try a message**. The verdict
   appears instantly, with the confidence and the address it would forward to.
   This is the reliable demo — it needs no network and cannot fail.
2. Then send a real email to the shared inbox and press **Check mail now**. It
   appears in the table with its department and confidence.
3. Paste something deliberately vague ("hi, about the thing we discussed") to
   show it being held for review rather than guessed at. That behaviour is the
   point of the threshold.

---

## Troubleshooting

| Symptom | Cause |
|---|---|
| `AUTHENTICATIONFAILED` on check | Using the account password, not an app password; or 2-step verification is off |
| `FileNotFoundError: models/classical.joblib` | Run `python -m router.train --data data/gen_train.csv` |
| Everything lands in the review queue | Threshold too high for the active classifier — see the table above |
| Dashboard loads but stays empty | Normal before any mail has been fetched; use **Try a message** |
| Blank page, console shows a Babel error | A CDN script was blocked; check the network tab |
| `imaplib.abort: socket error` | IMAP blocked on the network, or IMAP disabled in Gmail settings |

---

## Notes

`.env` is in `.gitignore` and must never be committed — an app password in a
public repository grants full mailbox access.

Messages are stored in plain text in the SQLite database. For a demonstration
with invented correspondence this is unproblematic; a deployment handling real
mail would need to address retention and access.
