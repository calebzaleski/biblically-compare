# Biblically Compare API

FastAPI service that returns Bible passages and word searches, pairing a translation (KJV from a
local db, ESV from the ESV web API) with the original Hebrew/Greek and word-level data. Used by the
website (`bible_website`) and the Swift app (`Biblically_Compare_App`), which are
separate repos.

`API.md` is the reference for every endpoint's inputs, response shapes, and how to add a
translation. Read it before changing endpoints or translations, and update it when they change.

## Structure

```
app/
  main.py          creates the app, sets up logging, plugs in the routers
  database.py      every db engine and session; reads DATA_DIR
  dependencies.py  API key check, applied to the whole app
  model.py         SQLAlchemy tables
  schema.py        Pydantic response shapes
  routers/         HTTP only: validation, logging, errors -> HTTP status
    search.py        /search_def, /search_text_strict, /search_text_loose
    passages.py      /verse, /verses, /chapter
    translations.py  /translations
    quiz.py          /quiz
    lexicon.py       /lexicon (one dictionary entry by lexicon_id)
    admin.py         /test (runs pytest from the repo root)
  services/        logic behind the routers
    passages.py      request flow for passages (see "REQUEST FLOW" comment), BOOK_NAME_FIXES, NT_BOOKS
    search.py        definition and text search
    esv.py           ESV web API client
    translations.py  registry of db-backed translations
    quiz.py          quiz data
tests/             pytest suite
source/            raw Hebrew/Greek data and the db builders; not in the Docker image
  Greek/build_greek_db.py    builds build/greek.db from STEPBible TAGNT + TBESG
  Hebrew/build_hebrew_db.py  copies hebrew.db to build/ and adds full BDB definitions
  greek_definition.py, bdb_definition.py  turn dictionary entries into definition_json
  check_build.py             compares build/*.db with the live-copy dbs, prints PASS/FAIL
```

New endpoints go in `app/routers/`, with their logic in `app/services/`. Inside `app/` use relative
imports. Tests import from `app.*`.

## Commands

Run from the repo root, using `.venv` (Python 3.15):

```
.venv/bin/fastapi dev app/main.py      # run locally
.venv/bin/python -m pytest             # run tests
docker compose -f docker-compose.local.yml up --build   # same image as prod, on port 3030
```

- `.env` holds `API_KEY` and `ESV_KEY`. Both are required when the app is imported.
- ESV tests call the live ESV API, so they need network access.
- Db-backed tests skip themselves when the `.db` files aren't in `DATA_DIR`, as in the Docker build.
  A passing Docker build therefore doesn't prove the db-backed paths work.

## API rules

- Every endpoint is POST, takes query parameters, and needs the `x-api-key` header.
- `/docs` and `/redoc` are turned off.
- The website and Swift app depend on the current URLs and response shapes. Don't change them
  without saying so first.

## Data and deployment

- Coolify app `biblically-compare` deploys from `main` on push. Pushing to `dev` doesn't deploy.
- The Dockerfile starts `app/main.py` and runs pytest during the build, so failing tests block a deploy.
- `hebrew.db`, `greek.db` and `kjv.db` aren't in git or the image. Prod mounts them at `/app/data`
  (`DATA_DIR`), and there's no SSH access to that server.
- Editing a local db doesn't reach prod, so fix data differences in code. Example:
  `BOOK_NAME_FIXES` in `app/services/passages.py` bridges "Psalm" and "Psalms".
- Text search reads Hebrew/Greek glosses from `search.word_notes()`, which loads both dbs into
  memory once at startup and is never cleared. After `hebrew.db` or `greek.db` change, restart the
  API (or redeploy) before text search shows it. Verse lookups and `/search_def` read the dbs directly.
- The server reads the dbs far slower than a Mac (about 4s vs 0.6s for the startup load), so keep
  per-request work off the big dbs and time changes in the Coolify logs, not just locally.
- Both dbs (schema_version 2 in `db_info`) add `word_info.word_ref` (`book.chapter.verse.word`, numbers
  only), `language`, and `lexicon_id` -> `lexicon(id)`, a table holding each dictionary entry once with
  its full text and `definition_json`. `word_info.definition` keeps the old text (Hebrew cut at 600 chars).
  Rebuild with `.venv/bin/python -m source.Greek.build_greek_db` / `-m source.Hebrew.build_hebrew_db`
  (output in `build/`, never the live files), check with `-m source.check_build greek|hebrew`; Caleb copies
  them to the server. Process these files in scripts that print short summaries, not into chat.
- The API needs these v2 dbs (it selects the new columns). The repo-root greek.db/hebrew.db are still v1,
  so run db-backed tests locally with `DATA_DIR=build` until they're swapped.
- Never read keys or env values from Coolify. Reading logs and deployment status is fine.

## Git

- Day-to-day work goes on `dev`. Get to `main` through a PR, not a direct push.
- Stage files by name, not with `git add .` or `git add -A`. `.gitignore` doesn't cover `__pycache__/`,
  `.DS_Store` or `.idea/`.

## Known issues

- Requests share one db session per database (`database.hebrew`, `database.greek`, and the KJV session
  in `services/translations.py`). Sessions aren't safe when requests overlap; a per-request session
  would fix it.
- `app/services/search.py:11` has an ESV key in a comment. The repo is private; delete the line when
  convenient.
