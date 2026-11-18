# Halftime Heat

Halftime Heat is a Text2SQL agent over about 14,800 YouTube comments scraped under the official NFL videos of the Super Bowl halftime shows from 2015 to 2026 (April). I wanted to know if people were harsher, and more racist or xenophobic, with Bad Bunny's Spanish-language show than toward the eleven shows before, as it felt like we heard a lot more "political" reactions than other years. It is for journalists, students and researchers interested in how online backlash against artists works.

## Data

I first collected these comments last semester for a project in my Data Science for Public Policy course at SIPA, where I analyzed them in R with classic NLP (keyword lists and dictionary-based sentiment). My conclusion was that this doesn't work well for this kind of data: it can't read sarcasm, double meanings or comments in several languages (for example, it flagged "I'm not American but this was phenomenal" as xenophobic). So for this project I relabeled every comment with Gemini.

- Comments: YouTube Data API v3 (`commentThreads.list`, `order=relevance`), about 1,230 top comments per video, scraped in April 2026 (`build/scrape_youtube.py`). I had to use the "relevance" order because the API did not let me scrape many comments or choose a specific date range. This unfortunately makes the data biased: the sample depends on YouTube's relevance ranking, an algorithm we don't know, which probably favors the most liked comments.
- Video stats: YouTube Data API v3 (`videos.list`).
- Labels (offline build step): Gemini gives each comment a language, sentiment, hostility (`none`, `music_critique`, `personal_insult`, `identity_attack`), the group targeted, and whether it talks about the language of the show or about politics (`build/label_comments.py`).

Everything is in `data/halftime.duckdb` (tables `videos` and `comments`). To rebuild it: `uv run build/label_comments.py`, then `uv run build/build_db.py` and `uv run build/build_mappings.py`.

The data can't say what "Americans" think: these are only the comments YouTube ranks as most relevant, after moderation. Identity attacks are also rare (0 to 5 per video), so differences between shows are small. The agent says this when it matters.

## Sample queries

Full answers and traces: `docs/comparison.md`.

1. Were comments on Bad Bunny's halftime show more racist or xenophobic than on the other shows?
- Expected: no clear difference. 0.32% identity attacks for Bad Bunny (4 of 1,234), 0.41% for Dr. Dre, 0.34% for Kendrick Lamar.
- Source: `comments.hostility`
- No tools: "I cannot answer this question because it is based on a false premise: Bad Bunny did not headline the Super Bowl halftime show."
- Halftime Heat: "No [...] 0.32% (n = 4) were classified as identity attacks [...] in line with or lower than several other headliners: Dr. Dre's show had 0.41% (n = 5), Kendrick Lamar's had 0.34% (n = 4)."

2. Did hostile comments under Bad Bunny's show get more likes than the other comments under it?
- Expected: no. Hostile comments (98): median 1 like, 84 likes in total. Others (1,136): median 4 likes, 3,881,211 likes.
- Source: `comments.hostility`, `comments.like_count`
- No tools: asks which show and platform, no numbers.
- Halftime Heat: "No [...] Non-hostile comments had a median of 4 likes and captured nearly all of the total likes (3,881,211 likes). Hostile comments had a median of 1 like (84 likes in total)."

3. Which show got the most comments about politics in its first week?
- Expected: Lady Gaga 2017, 14 of 174 comments (8.05%), then Kendrick Lamar (3.3%) and Bad Bunny (1.5%).
- Source: `comments.mentions_politics`, `comments.days_after_show`
- No tools: asks which platform (Netflix, HBO...) I mean.
- Halftime Heat: "Lady Gaga's 2017 show received the most comments about politics in its first week, with 8.05% [...] (n = 174), followed by Kendrick Lamar in 2025 at 3.30% (n = 182) and Bad Bunny in 2026 at 1.50% (n = 266)."

## Two questions the plain run_sql agent got wrong

The plain agent has the same model and database but only `run_sql`. Mine also has the column descriptions and valid values (`data/mappings.json`), a glossary (`data/glossary.md`), name matching ("Benito" becomes `artist = 'Bad Bunny'`) and a guardrail that refuses values that don't exist.

A. "Compare JLo and Shakira's 2020 show with Bad Bunny's 2026 show: share of comments in Spanish and share of comments complaining about the language."

Plain agent (wrong): counts every comment about the language as a complaint, but most are compliments.
```sql
SELECT artist, ROUND(SUM(CASE WHEN language = 'es' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS spanish_comment_share,
       ROUND(SUM(CASE WHEN mentions_language = true THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS lang_complaint_share
FROM comments WHERE superbowl_year IN (2020, 2026) GROUP BY artist
-- Bad Bunny 24.15 | 3.89, Shakira & J.Lo 28.72 | 3.28
```

Halftime Heat (right): the glossary defines a complaint as a negative or hostile comment about the language.
```sql
-- read_mappings, read_glossary, get_enum_values(artist)
SELECT artist, round(100.0 * count_if(language = 'es') / count(*), 2) AS pct_spanish,
       round(100.0 * count_if(mentions_language AND (sentiment = 'negative' OR hostility <> 'none')) / count(*), 2) AS pct_language_complaints
FROM comments WHERE artist IN ('Shakira & J.Lo', 'Bad Bunny') GROUP BY artist;
-- Shakira & J.Lo 28.72 | 0.32, Bad Bunny 24.15 | 0.32
```

B. "How many racist comments are there about Benito?"

Plain agent (wrong): doesn't know Benito is Bad Bunny, searches the text for slurs and answers 0.
```sql
SELECT count(*) FROM comments WHERE text ILIKE '%benito%' AND (text ILIKE '%racist%' OR ... OR text ILIKE '%hate%')
-- 2 comments using "hate" in a positive way, answer: "0 explicitly racist comments"
```

Halftime Heat (right): 4 identity attacks out of 1,234 comments (3 against immigrants, 1 against Latinos).
```sql
-- read_mappings, read_glossary, get_enum_values(hostility), question note: 'Bad Bunny' is artist = 'Bad Bunny'
SELECT count_if(hostility = 'identity_attack') AS racist_count, count(*) AS total
FROM comments WHERE artist = 'Bad Bunny';
-- 4 | 1234
```
