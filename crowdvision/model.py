"""Train, save, load and query the crowd-level classifier.

Run `python -m crowdvision.model` to retrain and print the evaluation report.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split

from .dataset import FEATURES, TARGET, make_dataset

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "crowd_level.joblib"


@dataclass(frozen=True)
class Prediction:
    level: str
    confidence: float
    chance_of_high: float


def train(rows: int = 20_000, seed: int = 42) -> tuple[RandomForestClassifier, float, str]:
    """Fit on 80% of the synthetic data and score on the held-out 20%."""
    df = make_dataset(rows=rows, seed=seed)
    x_train, x_test, y_train, y_test = train_test_split(
        df[FEATURES], df[TARGET], test_size=0.2, random_state=seed, stratify=df[TARGET]
    )
    model = RandomForestClassifier(
        n_estimators=120, min_samples_leaf=20, random_state=seed, n_jobs=-1
    )
    model.fit(x_train, y_train)
    predicted = model.predict(x_test)
    return model, accuracy_score(y_test, predicted), classification_report(y_test, predicted)


def load_or_train(path: Path = MODEL_PATH) -> RandomForestClassifier:
    """Load the saved model, training it first if it is missing.

    The model file is generated locally and never committed: joblib files are
    tied to the scikit-learn version that wrote them.
    """
    if path.exists():
        return joblib.load(path)
    model, _, _ = train()
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)
    return model


def predict(
    model: RandomForestClassifier, hour: int, is_weekend: bool, is_event: bool
) -> Prediction:
    row = pd.DataFrame([[hour, int(is_weekend), int(is_event)]], columns=FEATURES)
    probabilities = model.predict_proba(row)[0]
    best = probabilities.argmax()
    return Prediction(
        level=str(model.classes_[best]),
        confidence=float(probabilities[best]),
        chance_of_high=float(probabilities[list(model.classes_).index("High")]),
    )


if __name__ == "__main__":
    trained, accuracy, report = train()
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(trained, MODEL_PATH)
    print(report)
    print(f"Held-out accuracy: {accuracy:.1%} (synthetic data)")
    print(f"Saved to {MODEL_PATH}")
