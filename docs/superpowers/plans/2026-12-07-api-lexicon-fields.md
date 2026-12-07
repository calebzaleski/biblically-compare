# API Lexicon Fields Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use `- [ ]`.

**Goal:** expose `word_ref`, `language`, `lexicon_id` on words and add `POST /lexicon?id=`.
**Architecture:** SQLAlchemy columns + a `Lexicon` model; service `services/lexicon.py` picks the db by id prefix; router `routers/lexicon.py`.
**Tech Stack:** FastAPI, SQLAlchemy, pydantic, pytest. **Spec:** `docs/superpowers/specs/2026-12-07-api-lexicon-fields-design.md`

## Global Constraints
- Existing response fields and URLs unchanged; only additions. Every endpoint POST with query params.
- Db-backed tests use the `needs_dbs` marker; run them with `DATA_DIR=build` (v2 dbs).

## Review Focus
1. Old (v1) dbs: API errors — accepted; documented in CLAUDE.md/API.md.
2. `/lexicon` with lowercase or missing prefix (`as:G0025`, `G0025`) → 404, not 500.
3. Words with no definition: `lexicon_id` null in replies.

### Task 1: word fields
**Files:** `app/model.py`, `app/schema.py`, `tests/test_api.py`
- [ ] Test `test_verse_words_have_lexicon_fields`: `/verse?book=John&chapter=3&verse=16&translation=kjv` → word with position 3 has `word_ref == "43.3.16.3"`, `language == "greek"`, `lexicon_id == "AS:G0025"`; Genesis 1:1 word position 1 → `word_ref "1.1.1.2"`, `lexicon_id "BDB:H1254"`, `language "hebrew"`.
- [ ] RED with `DATA_DIR=build`, add columns + schema fields, GREEN. Commit.

### Task 2: /lexicon endpoint
**Files:** create `app/services/lexicon.py` (`get_entry(entry_id: str) -> schema.LexiconEntry | None`), `app/routers/lexicon.py`; modify `app/main.py`, `app/model.py`, `app/schema.py`, `tests/test_api.py`
- [ ] Tests: `AS:G0025` → 200, `definition_json["headline"] == "to love"`, `headword == "ἀγαπάω"`; `BDB:H1254` → headline "shape, create"; `BDB:H99999999`, `as:G0025`, `G0025` → 404 `LEXICON_ENTRY_NOT_FOUND`; missing id → 422; wrong key → 401.
- [ ] RED, implement, GREEN. Commit.

### Task 3: docs
- [ ] API.md: new word fields + `/lexicon` section. CLAUDE.md: routers list + v2-db note. Full suite `DATA_DIR=build` green. Commit.
