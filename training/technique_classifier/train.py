"""Train the technique classifier on SynthTab ground truth (dev set).

Usage: python -m training.technique_classifier.train
(run from the repo root, or anywhere with the repo root on PYTHONPATH)
"""
import os
import random

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from training.technique_classifier.dataset_loader import iter_raw_notes
from training.technique_classifier.features import LABELS, derive_label, extract_features

FEATURE_NAMES = [
    "fret_distance",
    "inter_onset_gap",
    "contour_deviation_semitones",
    "ramp_score",
    "vibrato_frequency_hz",
    "duration_seconds",
    "velocity",
    "has_previous_note",
]

MAX_NONE_CLASS_EXAMPLES = 8000  # subsample the ~98%-of-notes "none" class; keep every rare-class example
RANDOM_SEED = 0

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.joblib")


def build_dataset():
    none_rows, none_labels = [], []
    rare_rows, rare_labels = [], []

    for _song, _variant, _string, notes in iter_raw_notes():
        notes_sorted = sorted(notes, key=lambda n: n.onset_seconds)
        previous = None
        for note in notes_sorted:
            label = derive_label(note, previous)
            feats = extract_features(note, previous)
            row = [feats[name] for name in FEATURE_NAMES]
            if label == "none":
                none_rows.append(row)
                none_labels.append(label)
            else:
                rare_rows.append(row)
                rare_labels.append(label)
            previous = note

    return none_rows, none_labels, rare_rows, rare_labels


def main():
    print("Loading SynthTab dev set...")
    none_rows, none_labels, rare_rows, rare_labels = build_dataset()
    print(f"none-class notes: {len(none_rows)}, rare-technique notes: {len(rare_rows)}")

    rng = random.Random(RANDOM_SEED)
    if len(none_rows) > MAX_NONE_CLASS_EXAMPLES:
        sampled_idx = rng.sample(range(len(none_rows)), MAX_NONE_CLASS_EXAMPLES)
        none_rows = [none_rows[i] for i in sampled_idx]
        none_labels = [none_labels[i] for i in sampled_idx]

    X = np.array(none_rows + rare_rows, dtype=float)
    y = np.array(none_labels + rare_labels)
    print(f"training set size after subsampling 'none': {len(X)}")
    for label in LABELS:
        print(f"  {label}: {(y == label).sum()}")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y
    )

    model = HistGradientBoostingClassifier(class_weight="balanced", random_state=RANDOM_SEED)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    print("\nClassification report:")
    print(classification_report(y_test, y_pred, labels=LABELS, zero_division=0))
    print("Confusion matrix (rows=true, cols=pred), label order:", LABELS)
    print(confusion_matrix(y_test, y_pred, labels=LABELS))

    joblib.dump({"model": model, "feature_names": FEATURE_NAMES, "labels": LABELS}, MODEL_PATH)
    print(f"\nSaved model to {MODEL_PATH}")


if __name__ == "__main__":
    main()
