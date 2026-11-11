"""Spot-check the Gemini labels by hand.

    uv run scripts/check_labels.py sample   # writes docs/label_check.csv (100 comments)
    # fill the my_hostility column by hand, then:
    uv run scripts/check_labels.py score    # agreement with Gemini

Half of the sample is drawn from comments Gemini called hostile, so the rare
labels get checked too.
"""

import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "docs/label_check.csv"


def sample():
    db = duckdb.connect(str(ROOT / "data/halftime.duckdb"), read_only=True)
    df = db.execute("""
        (SELECT comment_id, artist, text, hostility, identity_target FROM comments
         WHERE hostility <> 'none' ORDER BY hash(comment_id) LIMIT 50)
        UNION ALL
        (SELECT comment_id, artist, text, hostility, identity_target FROM comments
         WHERE hostility = 'none' ORDER BY hash(comment_id) LIMIT 50)
    """).df()
    df["my_hostility"] = ""
    df.sample(frac=1, random_state=0).to_csv(CSV, index=False)
    print(f"Wrote {CSV}. Fill my_hostility with: none, music_critique, personal_insult, identity_attack")


def score():
    df = pd.read_csv(CSV).dropna(subset=["my_hostility"])
    agree = (df.hostility == df.my_hostility).mean()
    hostile = ((df.hostility != "none") == (df.my_hostility != "none")).mean()
    print(f"n = {len(df)}")
    print(f"Exact agreement on hostility: {agree:.0%}")
    print(f"Agreement on hostile vs not:  {hostile:.0%}")
    print(pd.crosstab(df.hostility, df.my_hostility, rownames=["gemini"], colnames=["me"]))


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1]]()
