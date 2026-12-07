# WORLDVIEW

Global news platform: ingestion of publishers' public RSS feeds, geotagging, story clustering,
an AI assistant that cites retrieved reporting, a news map, live coverage, and a separate
children's edition (Junior) with parental controls.

    ./run.sh            # then open http://localhost:8000

AI answers need Claude access: `ant auth login` or `export ANTHROPIC_API_KEY=...` before starting.
Without it everything works except written AI answers; the assistant returns matching reporting instead.
Model is `claude-opus-5-5` (override with `WORLDVIEW_MODEL`). Feeds refresh every 10 min
(`WORLDVIEW_REFRESH_SECONDS`).

## Layout
- `server/feeds.py`  sources + category taxonomy + keyword classifier
- `server/ingest.py` fetch, normalise, image backfill (og:image), clustering, notifications
- `server/geo.py`    country gazetteer for geotagging (country-centroid precision only)
- `server/ai.py`     hybrid retrieval + grounded prompts + streaming
- `server/main.py`   REST/SSE API, user state, Junior + parental controls
- `static/`          dependency-free SPA (no build step); Leaflet vendored for the map

## Known limits
- Shows headlines, publisher summaries and publisher-supplied images only; full articles stay on publishers' sites.
- Country tags, categories and story groups are automatic heuristics and can be wrong.
- Junior content selection is a conservative keyword filter, not human review.
- Accounts are anonymous per-browser IDs, not real sign-in. Fine for local use; add auth before hosting publicly.

## Quick start (macOS)

Double-click `../WORLDVIEW.command`, or run `./run.sh`. It sets itself up on the first run, starts the server and opens http://127.0.0.1:8000.

For AI answers and the story explainer, create a file named `.env` here containing `ANTHROPIC_API_KEY=your-key`.

## Keyboard shortcuts

`/` search, `b` Brief me, `g` then `h/l/w/f/m/a/q/s` to jump (home, live, world, read in full, map, AI, quiz, saved), `?` list.

## Story pages

Every article page ends with "The full story": a timeline plus every publisher's own summary of the same event, and, with an API key, a cited AI explainer. Only openly licensed sources (The Conversation, Global Voices, NASA) are shown in full; others link out to the publisher.
