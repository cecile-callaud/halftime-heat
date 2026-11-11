# Halftime Heat

**Was the internet harsher on Bad Bunny's Spanish-language halftime show than on the eleven before it?**

Halftime Heat is a Text2SQL agent over 14,784 YouTube comments posted under the official NFL video of
every Super Bowl halftime show from 2015 (Katy Perry) to 2026 (Bad Bunny). It answers questions about
hostility, racism and xenophobia, complaints about the show's language, politics, and whether the
audience "validates" hostile comments with likes, and it charts the comparisons.

Live: `REPLACE-ME.run.app` · Path: **text2sql**

## Who it's for

Journalists, culture and music researchers, and students who want to know how online backlash against a
performer plays out, and how much of it is about identity rather than the music. The question started
with the reaction to Bad Bunny's show (February 2026), sung almost entirely in Spanish and politicized
around immigration and ICE. The agent puts that reaction next to eleven earlier shows, including the
other Latino-headlined show, Shakira & J.Lo (2020).

## Data

| Source | What | How it was collected |
|---|---|---|
| YouTube Data API v3, `commentThreads.list` | ~1,200 top-level comments per video, `order=relevance` | `build/scrape_youtube.py`, April 2026 |
| YouTube Data API v3, `videos.list` | views, likes, comment counts, titles of the 12 videos | same script |
| Hand-coded | game date, Latino headliner, main language of each show | `build/build_db.py` |
| Gemini labels | language, sentiment, hostility, identity target, language and politics mentions, defends artist | `build/label_comments.py` |

The model does not know these comments: they are a relevance-ranked snapshot scraped by me, and the
labels exist only here.

### Load it

```bash
uv sync --all-groups
# 1. (optional, needs a YouTube API key) re-scrape into data/raw/
uv run build/scrape_youtube.py --api_key KEY && mv superbowl_*.csv data/raw/
# 2. label every comment with Gemini (gcloud auth application-default login first)
uv run build/label_comments.py
# 3. load raw CSVs + labels into data/halftime.duckdb
uv run build/build_db.py
# 4. write data/mappings.json (types, descriptions, enum values) for the agent
uv run build/build_mappings.py
# run locally
uv run uvicorn app:app --reload
```

`data/` is committed (under 10 MB), so the deploy ships with the database.

### Schema

- `videos` (12 rows): `video_id`, `artist`, `superbowl_year`, `game_date`, `latino_headliner`,
  `show_language`, `view_count`, `like_count`, `comment_count`, ...
- `comments` (14,784 rows): `text`, `like_count`, `reply_count`, `published_at`, `days_after_show`,
  `after_bad_bunny_show`, and the labels `language`, `sentiment`, `hostility`
  (`none` / `music_critique` / `personal_insult` / `identity_attack`), `identity_target`,
  `mentions_language`, `mentions_politics`, `defends_artist`, `label_reason`.

## How the agent works

Built with the OpenAI Agents SDK on `gemini-3.5-flash-lite` (LiteLLM), with the layers from the
Text2SQL lecture:

1. **Offline build step**: cleaning, Gemini labels, and `mappings.json` with hand-written column
   descriptions and every enum value (`build/`).
2. **Schema mappings and enum values**: `read_mappings()` and `get_enum_values(column)`.
3. **Domain glossary**: `read_glossary()` maps what people say ("racist", "the public validated it",
   "Latino artists", "reaction week") to columns, and lists **what the data cannot answer**.
4. **Named entity matching**: "JLo", "Benito", "Riri", "Snoop", "the Weeknd" become exact `artist`
   values before the agent runs (`expand()` in `app.py`, `difflib` with a 0.85 cutoff).
5. **Guardrail**: a tool input guardrail rejects SQL that filters an enum column on a value that does
   not exist (`hostility = 'racist'`, `artist = 'JLo'`), which would silently return zero rows.
6. **Charts**: `show_chart()` runs a query and returns a Vega-Lite spec that the page renders.
7. **Safety**: read-only DuckDB file, file/network access and config changes locked, 50-row cap,
   `max_turns=15`. Comment text is treated as data (a comment could contain instructions).

Every tool call is returned in `tool_calls` (with an `agent` field) and shown under "Show work".

## Sample queries

Expected answers come from the gold SQL below, run on `data/halftime.duckdb`. The full answers and
traces are in [`docs/comparison.md`](docs/comparison.md) (`uv run scripts/compare.py`).

### 1. Were comments on Bad Bunny's show more racist or xenophobic than on the other shows?

- **Expected**: TODO (share of `identity_attack` for Bad Bunny vs. the other shows, with n).
- **Source**: `comments.hostility`, `comments.identity_target`
```sql
SELECT artist = 'Bad Bunny' AS bad_bunny, count(*) AS n,
       round(100.0 * count_if(hostility = 'identity_attack') / count(*), 2) AS pct
FROM comments GROUP BY 1;
```
- **No tools, no system prompt**: TODO
- **Halftime Heat**: TODO

### 2. Did hostile comments under Bad Bunny's show get more likes than the other comments under it?

- **Expected**: TODO
- **Source**: `comments.like_count`, `comments.hostility`
```sql
SELECT hostility <> 'none' AS hostile, count(*) AS n, median(like_count) AS median_likes,
       round(100.0 * sum(like_count) / sum(sum(like_count)) OVER (), 1) AS pct_of_likes
FROM comments WHERE artist = 'Bad Bunny' GROUP BY 1;
```
- **No tools, no system prompt**: TODO
- **Halftime Heat**: TODO

### 3. Compare JLo and Shakira's 2020 show with Bad Bunny's: share of comments in Spanish and share complaining about the language.

- **Expected**: TODO
- **Source**: `comments.language`, `comments.mentions_language`
```sql
SELECT artist, count(*) AS n,
       round(100.0 * count_if(language = 'es') / count(*), 1) AS pct_spanish,
       round(100.0 * count_if(mentions_language AND sentiment = 'negative') / count(*), 1) AS pct_language_complaints
FROM comments WHERE artist IN ('Shakira & J.Lo', 'Bad Bunny') GROUP BY 1;
```
- **No tools, no system prompt**: TODO
- **Halftime Heat**: TODO

## Plain `run_sql` agent vs. Halftime Heat

Same model and database; the plain agent has only `run_sql` and a one-line prompt.

### Question A: TODO
- Plain agent: TODO (what went wrong)
- Halftime Heat: TODO
- Traces: TODO

### Question B: TODO
- Plain agent: TODO
- Halftime Heat: TODO
- Traces: TODO

## What the data cannot answer

- What "Americans" or "the public" think: this is YouTube's ~1,200 most relevant comments per video
  (out of 29,000 to 335,000), after YouTube's moderation removed many hateful ones.
- Who the commenters are (country, age, identity).
- Like-for-like timing without care: comments were scraped in April 2026, so Bad Bunny's are two
  months old and Katy Perry's span ten years. Many comments on older videos were written after Bad
  Bunny's show (`after_bad_bunny_show`). The agent uses `days_after_show` for fair comparisons.
- Labels are model-made. A manual check of TODO random comments agreed with TODO% of `hostility` labels.
