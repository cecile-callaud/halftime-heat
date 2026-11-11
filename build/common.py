"""Shared cleaning step for the offline build."""

import hashlib
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def clean_comments() -> pd.DataFrame:
    """Raw scrape -> one row per distinct comment, with a stable comment_id."""
    c = pd.read_csv(DATA / "raw/superbowl_comments.csv", encoding="utf-8-sig")
    c = c.dropna(subset=["text"])
    c["text"] = c.text.str.strip()
    c = c[c.text != ""]
    # The API sometimes returns the same thread on two pages.
    c = c.drop_duplicates(["video_id", "text", "published_at"])
    c["published_at"] = pd.to_datetime(c.published_at, utc=True)
    key = c.video_id + "|" + c.published_at.astype(str) + "|" + c.text
    c["comment_id"] = key.map(lambda k: hashlib.md5(k.encode()).hexdigest()[:12])
    c = c.drop_duplicates("comment_id")
    return c[["comment_id", "video_id", "artist", "superbowl_year", "text",
              "like_count", "reply_count", "published_at"]].reset_index(drop=True)
