"""
Super Bowl Halftime Show — YouTube Scraper v2
=============================================
- superbowl_year = année réelle du Super Bowl (pas la date d'upload YouTube)
- Retry automatique sur erreur 503 (serveur YouTube indisponible)
- Commentaires triés par pertinence (order=relevance)

Prérequis :
    pip install google-api-python-client pandas

Usage :
    python superbowl_scraper_v2.py --api_key VOTRE_CLE_API

Outputs :
    superbowl_videos.csv     — stats des 12 vidéos
    superbowl_comments.csv   — ~1 200 commentaires par vidéo (max relevance)
"""

import argparse
import time
import pandas as pd
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ─── Les 12 vidéos ────────────────────────────────────────────────────────────
# superbowl_year = année de l'événement (la date d'upload YouTube peut différer)

VIDEOS = [
    {"video_id": "G6FuWd4wNd8",  "artist": "Bad Bunny",         "superbowl_year": 2026},
    {"video_id": "KDorKy-13ak",  "artist": "Kendrick Lamar",    "superbowl_year": 2025},
    {"video_id": "7hYbrdC_-s8",  "artist": "Usher",             "superbowl_year": 2024},
    {"video_id": "HjBo--1n8lI",  "artist": "Rihanna",           "superbowl_year": 2023},
    {"video_id": "gdsUKphmB3Y",  "artist": "Dr. Dre",           "superbowl_year": 2022},
    {"video_id": "9rhadTURsrw",  "artist": "The Weeknd",        "superbowl_year": 2021},
    {"video_id": "pILCn6VO_RU",  "artist": "Shakira & J.Lo",    "superbowl_year": 2020},
    {"video_id": "zIwkhEqVq4s",  "artist": "Maroon 5",          "superbowl_year": 2019},
    {"video_id": "2z3EUY1aXdY",  "artist": "Justin Timberlake", "superbowl_year": 2018},
    {"video_id": "txXwg712zw4",  "artist": "Lady Gaga",         "superbowl_year": 2017},
    {"video_id": "c9cUytejf1k",  "artist": "Coldplay",          "superbowl_year": 2016},
    {"video_id": "ZD1QrIe--_Y",  "artist": "Katy Perry",        "superbowl_year": 2015},
]

MAX_COMMENTS_PER_VIDEO = 10000
MAX_RETRIES = 5          # tentatives max en cas d'erreur 503
RETRY_WAIT  = 10         # secondes d'attente entre chaque tentative

# ─── Fonctions ────────────────────────────────────────────────────────────────

def get_video_stats(youtube, videos: list[dict]) -> list[dict]:
    """Récupère les stats depuis l'API. Garde superbowl_year comme référence."""
    ids = [v["video_id"] for v in videos]
    response = youtube.videos().list(
        part="statistics,snippet,contentDetails",
        id=",".join(ids),
    ).execute()

    stats_map = {}
    for item in response.get("items", []):
        vid_id = item["id"]
        s = item["statistics"]
        stats_map[vid_id] = {
            "title":            item["snippet"]["title"],
            "youtube_upload_date": item["snippet"]["publishedAt"],
            "description":      item["snippet"]["description"][:500],
            "tags":             ", ".join(item["snippet"].get("tags", [])),
            "duration":         item["contentDetails"]["duration"],
            "view_count":       int(s.get("viewCount",    0)),
            "like_count":       int(s.get("likeCount",    0)),
            "comment_count":    int(s.get("commentCount", 0)),
        }

    result = []
    for v in videos:
        row = {
            "video_id":      v["video_id"],
            "artist":        v["artist"],
            "superbowl_year": v["superbowl_year"],
        }
        row.update(stats_map.get(v["video_id"], {}))
        result.append(row)
    return result


def get_comments(youtube, video_id: str, artist: str, superbowl_year: int,
                 max_comments: int = MAX_COMMENTS_PER_VIDEO) -> list[dict]:
    """
    Récupère les commentaires triés par pertinence avec retry automatique.
    En cas d'erreur 503 (serveur indisponible), attend et réessaie jusqu'à
    MAX_RETRIES fois avant d'abandonner.
    """
    comments = []
    next_page_token = None

    while len(comments) < max_comments:
        # Retry loop pour cette page
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = youtube.commentThreads().list(
                    part="snippet",
                    videoId=video_id,
                    maxResults=min(100, max_comments - len(comments)),
                    pageToken=next_page_token,
                    textFormat="plainText",
                    order="relevance",
                ).execute()
                break  # succès, on sort du retry loop

            except HttpError as e:
                if e.status_code == 503 and attempt < MAX_RETRIES:
                    print(f"\n    ⚠️  Erreur 503, tentative {attempt}/{MAX_RETRIES}, "
                          f"attente {RETRY_WAIT}s...", end=" ", flush=True)
                    time.sleep(RETRY_WAIT)
                elif e.status_code == 403:
                    print(f"\n    ⛔ Commentaires désactivés pour cette vidéo.")
                    return comments
                else:
                    print(f"\n    ❌ Erreur {e.status_code} après {attempt} tentatives : {e}")
                    return comments

        for item in response.get("items", []):
            top = item["snippet"]["topLevelComment"]["snippet"]
            comments.append({
                "video_id":       video_id,
                "artist":         artist,
                "superbowl_year": superbowl_year,
                "text":           top.get("textDisplay", ""),
                "like_count":     top.get("likeCount", 0),
                "reply_count":    item["snippet"].get("totalReplyCount", 0),
                "published_at":   top.get("publishedAt", ""),
            })

        next_page_token = response.get("nextPageToken")
        if not next_page_token:
            break
        time.sleep(0.3)

    return comments


# ─── Pipeline principal ───────────────────────────────────────────────────────

def main(api_key: str):
    print("🎤 Super Bowl Halftime Show — YouTube Scraper v2")
    print("=" * 52)

    youtube = build("youtube", "v3", developerKey=api_key)

    # ── 1. Stats vidéos ──
    print("\n📊 Récupération des stats vidéo...")
    videos_data = get_video_stats(youtube, VIDEOS)

    videos_df = pd.DataFrame(videos_data)
    videos_df.to_csv("superbowl_videos.csv", index=False, encoding="utf-8-sig")

    print(f"  ✅ {len(videos_data)} vidéos sauvegardées → superbowl_videos.csv\n")
    print(f"  {'Artist':<22} {'Year'} {'Views':>12} {'Likes':>9} {'Comments':>10}")
    print(f"  {'-'*22} {'-'*4} {'-'*12} {'-'*9} {'-'*10}")
    for v in videos_data:
        print(f"  {v['artist']:<22} {v['superbowl_year']} "
              f"{v.get('view_count',0):>12,} "
              f"{v.get('like_count',0):>9,} "
              f"{v.get('comment_count',0):>10,}")

    # ── 2. Commentaires ──
    print(f"\n💬 Collecte des commentaires (ordre : pertinence)...")
    all_comments = []
    for v in videos_data:
        print(f"  → {v['artist']} ({v['superbowl_year']})...", end=" ", flush=True)
        comments = get_comments(youtube, v["video_id"], v["artist"], v["superbowl_year"])
        print(f"{len(comments)} commentaires")
        all_comments.extend(comments)
        time.sleep(0.5)

    comments_df = pd.DataFrame(all_comments)
    comments_df.to_csv("superbowl_comments.csv", index=False, encoding="utf-8-sig")

    # ── 3. Résumé ──
    print("\n" + "=" * 52)
    print("✅ TERMINÉ")
    print(f"  superbowl_videos.csv   → {len(videos_data)} lignes")
    print(f"  superbowl_comments.csv → {len(all_comments)} lignes")
    print(f"\n  Colonnes vidéos    : {list(videos_df.columns)}")
    print(f"  Colonnes comments  : {list(comments_df.columns)}")
    quota = len(videos_data) + (len(all_comments) // 100) + 1
    print(f"\n  Quota API utilisé  : ~{quota} unités / 10 000")


# ─── Entry point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api_key", required=True, help="Clé API YouTube Data v3")
    args = parser.parse_args()
    main(api_key=args.api_key)
