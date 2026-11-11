"""Step 3 of the offline build: load the raw CSVs and the labels into DuckDB.

    uv run build/build_db.py

Reads  data/raw/superbowl_comments.csv, data/raw/superbowl_videos.csv,
       data/labels.jsonl (written by label_comments.py)
Writes data/halftime.duckdb with two tables: videos and comments.
"""

import json
from pathlib import Path

import duckdb
import pandas as pd

from common import DATA, clean_comments

# Hand-coded facts about each show (not in the YouTube data).
# game_date: date of the Super Bowl. show_language: main language of the set list.
SHOWS = {
    "Katy Perry":        ("2015-02-01", False, "en"),
    "Coldplay":          ("2016-02-07", False, "en"),
    "Lady Gaga":         ("2017-02-05", False, "en"),
    "Justin Timberlake": ("2018-02-04", False, "en"),
    "Maroon 5":          ("2019-02-03", False, "en"),
    "Shakira & J.Lo":    ("2020-02-02", True,  "en+es"),
    "The Weeknd":        ("2021-02-07", False, "en"),
    "Dr. Dre":           ("2022-02-13", False, "en"),
    "Rihanna":           ("2023-02-12", False, "en"),
    "Usher":             ("2024-02-11", False, "en"),
    "Kendrick Lamar":    ("2025-02-09", False, "en"),
    "Bad Bunny":         ("2026-02-08", True,  "es"),
}
BAD_BUNNY_SHOW = pd.Timestamp("2026-02-08", tz="UTC")


def load_videos() -> pd.DataFrame:
    v = pd.read_csv(DATA / "raw/superbowl_videos.csv", encoding="utf-8-sig")
    v["game_date"] = pd.to_datetime(v.artist.map(lambda a: SHOWS[a][0])).dt.date
    v["latino_headliner"] = v.artist.map(lambda a: SHOWS[a][1])
    v["show_language"] = v.artist.map(lambda a: SHOWS[a][2])
    v["youtube_upload_date"] = pd.to_datetime(v.youtube_upload_date).dt.tz_localize(None)
    return v[["video_id", "artist", "superbowl_year", "game_date", "latino_headliner",
              "show_language", "title", "youtube_upload_date", "view_count",
              "like_count", "comment_count"]]


def load_labels() -> pd.DataFrame:
    path = DATA / "labels.jsonl"
    rows = [json.loads(l) for l in path.read_text().splitlines() if l.strip()]
    labels = pd.DataFrame(rows).drop_duplicates("comment_id", keep="last")
    for col in ["mentions_language", "mentions_politics", "defends_artist"]:
        labels[col] = labels[col].astype("boolean")
    return labels


def main():
    videos = load_videos()
    comments = clean_comments()
    labels = load_labels()

    comments = comments.merge(labels, on="comment_id", how="left")
    missing = comments.language.isna().sum()
    if missing:
        print(f"Warning: {missing} comments have no label yet (rerun label_comments.py)")

    game = comments.artist.map(lambda a: pd.Timestamp(SHOWS[a][0], tz="UTC"))
    comments["days_after_show"] = (comments.published_at - game).dt.days
    comments["after_bad_bunny_show"] = comments.published_at >= BAD_BUNNY_SHOW
    # Store UTC as plain TIMESTAMP: TIMESTAMPTZ needs DuckDB's ICU extension at query time.
    comments["published_at"] = comments.published_at.dt.tz_localize(None)

    out = DATA / "halftime.duckdb"
    out.unlink(missing_ok=True)
    with duckdb.connect(str(out)) as db:
        db.execute("CREATE TABLE videos AS SELECT * FROM videos")
        db.execute("CREATE TABLE comments AS SELECT * FROM comments")
        print(db.execute("SELECT artist, count(*) FROM comments GROUP BY 1 ORDER BY 1").fetchall())
    print(f"Wrote {out}: {len(videos)} videos, {len(comments)} comments")


if __name__ == "__main__":
    main()
