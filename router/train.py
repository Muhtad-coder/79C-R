"""Fit the classical model on the Phase 5 corpus and pickle it.

    python -m router.train --data data/gen_train.csv

Takes about a tenth of a second. The fitted pipeline is what the application
loads; nothing is trained at request time.
"""
import argparse

from . import config
from .classifier import clean


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="CSV with text,label columns")
    ap.add_argument("--out", default=str(config.MODEL_PATH))
    args = ap.parse_args()

    import pandas as pd, joblib
    from sklearn.pipeline import make_pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import cross_val_score

    df = pd.read_csv(args.data).dropna(subset=["text", "label"])
    X = df["text"].astype(str).map(clean)
    y = df["label"]
    print(f"{len(df)} messages, {y.nunique()} departments")
    print(y.value_counts().to_string())

    pipe = make_pipeline(
        TfidfVectorizer(max_features=30000, ngram_range=(1, 2), min_df=2),
        LogisticRegression(max_iter=2000, class_weight="balanced"))

    scores = cross_val_score(pipe, X, y, cv=5, scoring="f1_macro")
    print(f"\n5-fold macro-F1: {scores.mean():.3f} (+/- {scores.std():.3f})")

    pipe.fit(X, y)
    joblib.dump(pipe, args.out)
    print(f"saved -> {args.out}")


if __name__ == "__main__":
    main()
