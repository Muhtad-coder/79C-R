"""One interface, two implementations.

    classify(text) -> (department, confidence)

The application never knows which model is behind it, so BERT can replace the
classical model by changing one line in .env.
"""
import re
from functools import lru_cache

from . import config

_SIGNATURE = re.compile(
    r"^\s*(--+\s*$|sent from my |best regards|kind regards|regards,|sincerely,|thanks,|thank you,)",
    re.I | re.M)
_QUOTED = re.compile(r"^\s*(>|On .{5,80}wrote:)", re.M)


def clean(text: str) -> str:
    """Strip signatures and quoted replies, as in the experiments."""
    text = str(text)
    for pat in (_SIGNATURE, _QUOTED):
        m = pat.search(text)
        if m and m.start() > 40:
            text = text[:m.start()]
    return re.sub(r"\s+", " ", text).strip()


class ClassicalClassifier:
    """TF-IDF + Logistic Regression. A few MB, milliseconds per message, CPU."""
    name = "classical"

    def __init__(self, path):
        import joblib
        self.pipe = joblib.load(path)

    def __call__(self, text):
        proba = self.pipe.predict_proba([clean(text)])[0]
        i = proba.argmax()
        return self.pipe.classes_[i], float(proba[i])


class BertClassifier:
    """Fine-tuned BERT. Needs torch; ~100-300 ms per message on CPU."""
    name = "bert"

    def __init__(self, path):
        import torch
        from transformers import AutoTokenizer, AutoModelForSequenceClassification
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(str(path))
        self.model = AutoModelForSequenceClassification.from_pretrained(str(path))
        self.model.eval()
        cfg = self.model.config
        self.labels = [cfg.id2label[i] for i in range(len(cfg.id2label))]

    def __call__(self, text):
        enc = self.tok(clean(text), truncation=True, max_length=256, return_tensors="pt")
        with self.torch.no_grad():
            logits = self.model(**enc).logits[0]
        proba = self.torch.softmax(logits, dim=-1)
        i = int(proba.argmax())
        return self.labels[i], float(proba[i])


@lru_cache(maxsize=1)
def get_classifier():
    if config.CLASSIFIER == "bert":
        return BertClassifier(config.BERT_PATH)
    return ClassicalClassifier(config.MODEL_PATH)


def classify(text):
    return get_classifier()(text)
