# Biblically Compare API

A FastAPI service that returns Bible passages next to the original Hebrew or Greek, with details for
each original word. It also searches verse text and word definitions. The Biblically Compare website
and Swift app both use it.

- **Translations:** KJV (local database) and ESV (from the ESV web API)
- **Original text:** Hebrew for the Old Testament, Greek for the New Testament
- **Dictionaries:** Brown-Driver-Briggs (Hebrew) and Abbott-Smith (Greek)

## Routes

Every route is a `POST`, takes its inputs as query parameters (no JSON body), and needs an
`x-api-key` header.

| Route | What it does | Required | Optional |
|---|---|---|---|
| `/verse` | One verse | `book`, `chapter`, `verse` | `translation` |
| `/verses` | A range of verses in one chapter | `book`, `chapter`, `verse_s`, `verse_e` | `translation` |
| `/chapter` | A whole chapter | `book`, `chapter` | `translation` |
| `/search_def` | Search Hebrew and Greek word definitions | `string` | |
| `/search_text_strict` | Search verse text, whole words only | `string` | `translation`, `book` |
| `/search_text_loose` | Search verse text, parts of words too | `string` | `translation`, `book` |
| `/lexicon` | One dictionary entry, e.g. `BDB:H1254` | `id` | |
| `/translations` | List the translations stored in local databases | | |
| `/quiz` | A random book with its testament and author | | |
| `/test` | Run the test suite | | |

`translation` is `kjv` (the default) or `esv`.

```
curl -X POST -H "x-api-key: $API_KEY" \
  "http://localhost:8000/verse?book=genesis&chapter=1&verse=1&translation=kjv"
```

### Errors

| Code | Meaning |
|---|---|
| 400 | Bad request or unsupported translation |
| 401 | Wrong API key |
| 404 | Unknown `/lexicon` id |
| 413 | The search matched more than 10,000 rows |
| 422 | Missing API key, or a missing or invalid input |
| 504 | `/test` took longer than 120 seconds |

See [API.md](API.md) for full response shapes and how to add a translation.

## Run it locally

You need:

- A `.venv` with the packages in `requirements.txt`
- A `.env` file with `API_KEY` and `ESV_KEY`
- `kjv.db`, `hebrew.db` and `greek.db` in the folder `DATA_DIR` points to (the repo root by default).
  They aren't in git.

```
.venv/bin/fastapi dev app/main.py      # start the API on port 8000
.venv/bin/python -m pytest             # run the tests
```

Tests that need the databases skip themselves when the files are missing. The ESV tests need internet.

## Layout

| Folder | What's in it |
|---|---|
| `app/routers/` | The routes |
| `app/services/` | The logic behind them |
| `tests/` | The test suite |
| `source/` | Raw Hebrew and Greek data, and the scripts that build the databases |
