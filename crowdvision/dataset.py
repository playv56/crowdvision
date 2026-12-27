"""Synthetic training data.

No real footfall data is used anywhere in this project. Labels come from three
hand-written rules, then a share of them is flipped at random so the classifier
has to learn from imperfect data instead of memorising the rules.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURES = ["hour", "is_weekend", "is_event"]
TARGET = "crowd_level"
LEVELS = ["Low", "Medium", "High"]


def rule_based_level(hour: int, is_weekend: int, is_event: int) -> str:
    """The pattern behind the labels: events and weekend evenings are busiest."""
    if is_event or (is_weekend and 18 <= hour <= 23):
        return "High"
    if 7 <= hour <= 9 or 16 <= hour <= 18:
        return "Medium"
    return "Low"


def make_dataset(rows: int = 20_000, noise: float = 0.08, seed: int = 42) -> pd.DataFrame:
    """Build a reproducible dataset. `noise` is the share of labels reassigned at random."""
    rng = np.random.default_rng(seed)
    df = pd.DataFrame(
        {
            "hour": rng.integers(0, 24, rows),
            "is_weekend": rng.integers(0, 2, rows),
            "is_event": rng.choice([0, 1], rows, p=[0.85, 0.15]),
        }
    )
    df[TARGET] = [
        rule_based_level(h, w, e)
        for h, w, e in zip(df["hour"], df["is_weekend"], df["is_event"], strict=True)
    ]
    flipped = rng.random(rows) < noise
    df.loc[flipped, TARGET] = rng.choice(LEVELS, int(flipped.sum()))
    return df
