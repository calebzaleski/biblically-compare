# API: lexicon fields and /lexicon endpoint

Date: 2026-12-07 · Status: approved by Caleb · Builds on `2026-12-07-lexicon-rebuild-design.md`

## Why
The rebuilt greek.db / hebrew.db (live on the server since 2026-12-07) hold `word_ref`, `language`,
`lexicon_id` per word and a `lexicon` table with full definitions and `definition_json`. The website
needs these to show the structured definition panel.

## Approaches
| | Genesis 1 reply | Verdict |
|---|---|---|
| definition_json inside every word | 7.9 MB | too slow on the Pi and phones |
| once per reply (lexicon map) | 1.1 MB, reply shape changes | breaks website + Swift app |
| **load on tap: `/lexicon?id=` (chosen)** | +3 short fields per word | replies stay fast, nothing breaks |

## Design
- `app/model.py`: `word_ref`, `language`, `lexicon_id` on `WordInfo` and `GreekWordInfo`; `Lexicon`
  model (`id, source, entry, headword, definition, definition_json`), usable with either db session.
- `app/schema.py`: `WordInfo` gains the 3 fields (Optional). New `LexiconEntry` with
  `definition_json` parsed to a dict (sent as JSON, not a string).
- `/verse`, `/verses`, `/chapter`: unchanged except the 3 new word fields.
- New `POST /lexicon?id=…`: `AS:` → greek.db, `BDB:` → hebrew.db. Unknown prefix or id → 404
  `{"detail": "LEXICON_ENTRY_NOT_FOUND"}`. API key required (app-wide dependency).
- `/search_*`: unchanged.
- API.md documents both.

## Constraints
- The API now needs schema v2 dbs (server has them). Locally the repo-root dbs are still v1, so
  db-backed tests run with `DATA_DIR=build` until Caleb swaps them.
- No grammar decoding (website does it). No website or Swift changes.
