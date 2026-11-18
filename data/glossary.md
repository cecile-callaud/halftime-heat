# Glossary

Terms people use, and what they mean in this database.

## Measures
- **Hostile comment**: `hostility <> 'none'`.
- **Racist / xenophobic comment**: `hostility = 'identity_attack'`. Narrow it with `identity_target`
  (racism against Latinos: `identity_target = 'latino_hispanic'`, against Black people: `'black'`,
  anti-immigrant: `'immigrants'`).
- **Hate that is about the person, not the music**: `hostility IN ('personal_insult', 'identity_attack')`.
- **Just disliked the music**: `hostility = 'music_critique'`.
- **Comments about the language** ("speak English", "I didn't understand"): `mentions_language`.
  Many of them are praise ("I understood 2% but felt 100%").
- **Complaints about the language**: `mentions_language AND (sentiment = 'negative' OR hostility <> 'none')`.
  Never call all `mentions_language` comments complaints.
- **Political comments** (ICE, Trump, "this is America"): `mentions_politics`.
- **Did the public validate it / endorse it?**: compare `like_count` of the comments. Report the median
  and the share of all likes (`sum(like_count)`), not only the mean: a few viral comments dominate.
- **Rate**: always compare shares (`100.0 * count_if(...) / count(*)`), never raw counts, and give
  the number of comments behind each share.
- **Reaction week**: `days_after_show BETWEEN 0 AND 7`.
- **Spanish share**: `language = 'es'`.

## Groups of shows
- **Latino headliners / Latino artists**: `latino_headliner` (Shakira & J.Lo 2020, Bad Bunny 2026).
- **Black headliners** (as the shows are usually described): Dr. Dre 2022 (with Snoop Dogg, Eminem,
  Mary J. Blige, Kendrick Lamar, 50 Cent), Rihanna 2023, Usher 2024, Kendrick Lamar 2025,
  The Weeknd 2021.
- **The Bad Bunny backlash period**: `after_bad_bunny_show`. Comments on older videos posted then
  often compare those shows with Bad Bunny's.

## What the data cannot answer
- **What "people" or "Americans" think.** These are the ~1,200 comments YouTube ranks as most
  relevant per video, out of 29,000 to 335,000 per video. YouTube's ranking favors liked comments
  and its moderation removes many hateful ones. We see what survived and rose, not the full reaction.
- **Who the commenters are**: no country, age or identity of commenters.
- **Comparisons at the same moment**: comments were scraped in April 2026. Bad Bunny's comments are
  two months old, Katy Perry's span ten years. Use `days_after_show` to compare like with like.
- **TV audience, ratings, ticket sales, social media other than YouTube**: not in the data.
- **Certainty about each label**: labels come from Gemini (`label_reason` shows why). Small counts
  (fewer than ~10 comments) are anecdotes, not trends: say so.
