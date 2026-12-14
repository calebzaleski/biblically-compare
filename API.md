# biblically-compare API

FastAPI app in `app/main.py`, with endpoints in `app/routers/` and their logic in `app/services/`. Run locally with `fastapi dev app/main.py`.
Response shapes are Pydantic models in `app/schema.py`; DB tables are SQLAlchemy models in `app/model.py`.

## Conventions

- **Every endpoint is `POST`** and takes its inputs as **query parameters** (not a JSON body).
  Example: `POST /verse?book=genesis&chapter=1&verse=1&translation=kjv`
- **Auth:** every request needs header `x-api-key: <API_KEY>` (value from `.env`, checked in `dependencies.require_api_key`). Wrong/missing key → `401 {"detail": "Invalid API key"}` / `422`.
- **`book`** is the full English book name, case-insensitive (`genesis`, `1 corinthians`, `song of solomon`). It is matched against `books.name`.
  `psalm` and `psalms` both work: hebrew.db (and the ESV API) say `Psalm`, kjv.db says `Psalms`.
  The dbs are left as-is; `passages.BOOK_NAME_FIXES` bridges them and responses always say `Psalms`.
- **`translation`** defaults to `kjv`. Supported codes come from `TRANSLATIONS` in `app/services/translations.py` (see `/translations`).
  Unsupported code → `400 {"detail": {"error_code": "TRANSLATION_NOT_SUPPORTED", "translation": "<code>"}}`.
- Old Testament books pull originals/word info from `hebrew.db`; books in `passages.NT_BOOKS` from `greek.db`.
- Searches with more than 10,000 matching rows → `413 {"detail": "response is over 10,000 result rows."}`.
- Other errors → `400 {"detail": "<message>"}`.

---

## Endpoints

### `POST /verse`
One verse.

| Param | Type | Required |
|---|---|---|
| `book` | str | yes |
| `chapter` | int | yes |
| `verse` | int | yes |
| `translation` | str | no (`kjv`) |

**Returns:** `VerseResponse`. When nothing is found:
`{"text": null, "translation": "<code>", "original": null, "wordinfo": []}`
Supports `kjv` and `esv`.

### `POST /verses`
A verse range within **one chapter** (inclusive).

| Param | Type | Required |
|---|---|---|
| `book` | str | yes |
| `chapter` | int | yes |
| `verse_s` | int | yes (start) |
| `verse_e` | int | yes (end) |
| `translation` | str | no (`kjv`) |

**Returns:** `list[VerseResponse]`, ordered by verse. `[]` if nothing matches.
Supports `kjv` and `esv`.

### `POST /chapter`
A whole chapter.

| Param | Type | Required |
|---|---|---|
| `book` | str | yes |
| `chapter` | int | yes |
| `translation` | str | no (`kjv`) |

**Returns:** `list[VerseResponse]`, ordered by verse.
Supports `kjv` and `esv`. For `esv`, `text.id` and `text.book_id` are `null` (see "ESV status" below).
Any other `translation` goes through `resolve_translation` (unsupported → `TRANSLATION_NOT_SUPPORTED`).

### `POST /search_def`
Search Hebrew + Greek word definitions (`gloss`, `short_gloss`, `definition`); whole-word match on `definition`.

| Param | Type | Required |
|---|---|---|
| `string` | str | yes |

**Returns:** `SearchResponse`. Lists at most 1000 entries; `occurred` counts them all.

### `POST /search_text_strict`
Search translation text, whole-word match (`"word"` matches `word` but not `words`).

### `POST /search_text_loose`
Search translation text, substring match (`"word"` also matches `words`, `sword`).
If nothing matches, it trims one common ending (`eth`, `est`, `ing`, `ed`, `es`, `s`) off the last
word, keeping at least 3 letters, and searches again: `detests` finds nothing, so it tries `detest`.
`matched` in the response is the term that was actually used.

Both content searches take:

| Param | Type | Required |
|---|---|---|
| `string` | str | yes |
| `translation` | str | no (`kjv`) |
| `book` | str | no (all books) |

**Returns:** `ContentSearchResponse`. Supports `kjv` and `esv`.
`esv` uses the ESV search API, which matches whole words only, so `loose` with `esv` won't find
substrings (`"word"` won't match `sword`). Both return 413 if there are over 10,000 hits.

Results list at most **1000 verses** (`search.MAX_RESULTS`), in Bible order. `occurred` and
`in_verses` still count every match, so `in_verses > len(results)` means the list was cut.

`book` is the full book name, matched whole and case-insensitive, so `John` returns only John,
not `1 John`, and the Psalms must be passed as `Psalms`. Missing or empty means every book.
The ESV API has no book filter, so `esv` results are filtered afterward; its 10,000-hit limit
counts the whole Bible even when `book` is set.

### `POST /translations`
No params. **Returns:** `list[TranslationInfo]`, e.g. `[{"code": "kjv", "label": "King James Version"}]`

### `POST /test`
No params. Runs the pytest suite in `tests/` (hits the live ESV API, so `ESV_KEY` must be set).
`test_hebrew.py` / `test_greek.py` check the original-language side of `passages.load_passage` against
the local dbs; `test_kjv.py` checks KJV text, kjv search, and the translations registry;
`test_evaluate.py` checks `/search_def`, the 10,000-row limit, Psalm→Psalms bridging, and ESV search;
`test_helper.py` checks book-name variants, verse pairing, the API key check, and ESV passages. Db-backed
tests skip themselves when the dbs aren't in `DATA_DIR` (e.g. during the Docker build).
**Returns:** `{"passed": true, "exit_code": 0, "output": "<pytest output>"}`. `passed` is false when
any test fails (still HTTP 200). 504 if the run takes over 120s.

### `POST /quiz`
No params. **Returns:** one random book (not a schema model):
`{"book": "Genesis", "testament": "OT", "author": "Moses"}`

### `POST /lexicon`
One dictionary entry, loaded when someone taps a word (definitions aren't inside verse replies, to keep
them small). **Params:** `id` (required): a word's `lexicon_id`, e.g. `AS:G0025` (Abbott-Smith, greek.db)
or `BDB:H1254` (Brown-Driver-Briggs, hebrew.db). **Returns:** `LexiconEntry`.
**Errors:** 404 `{"detail": "LEXICON_ENTRY_NOT_FOUND"}` for an unknown id or prefix (prefix is case-sensitive);
422 when `id` is missing.

---

## Response schemas (`app/schema.py`)

### `Verse`
A single verse row: a translation verse, or the Hebrew/Greek original.

| Field | Type | Notes |
|---|---|---|
| `id` | int \| null | Row id in that DB. `null` for API-backed translations (ESV) |
| `book_id` | int \| null | `books.id` in that DB. `null` for API-backed translations (ESV) |
| `chapter` | int | required |
| `verse` | int | required. Used to pair a translation verse with its original |
| `text` | str \| null | verse text |
| `verified` | bool \| null | |

### `WordInfo`
One original-language word in a verse.

| Field | Type |
|---|---|
| `id` | int |
| `verse_id` | int (→ `Verse.id` in hebrew/greek DB) |
| `position` | int (word order in verse) |
| `original` | str (Hebrew or Greek word) |
| `transliteration`, `gloss`, `parsing`, `morph`, `segmented`, `strongs`, `headword`, `pos`, `short_gloss`, `definition` | str \| null |
| `word_ref` | str \| null: `book.chapter.verse.word`, numbers only (book 1-66, word from 1), e.g. `43.3.16.3` |
| `language` | str \| null: `hebrew`, `aramaic` or `greek` |
| `lexicon_id` | str \| null: the word's dictionary entry for `POST /lexicon`; null when it has no definition |

`definition` is the old plain text (Hebrew cut at 600 chars); use `POST /lexicon` for the full entry.

### `LexiconEntry`
| Field | Type | Notes |
|---|---|---|
| `id` | str | `AS:G0025` / `BDB:H1254` |
| `source` | str | `AS` or `BDB` |
| `entry` | str | the dictionary's own number (`G0025`, `H1254`); can differ from a word's `strongs` |
| `headword` | str \| null | |
| `definition` | str \| null | full plain text |
| `definition_json` | object \| null | `{headline, intro, groups: [{label, title, senses: [{label, text, refs: [{ref, display}], senses}]}], notes}`. `ref` is `book.chapter.verse` (null for books outside the 66); refs in each sense are in Bible order |

### `VerseResponse`
What `/verse`, `/verses`, `/chapter` return (per verse).

```json
{
  "text":        { Verse, translation },
  "translation": "kjv",
  "original":    { Verse, hebrew/greek } | null,
  "wordinfo":    [ WordInfo, ... ]
}
```

### `SearchResponse` / `SearchResult`
```json
{
  "results": [
    {"id": 1, "book": "Genesis", "chapter": 1, "verse": 1,
     "short_gloss": "...", "gloss": "...", "definition": "...", "transliteration": "...", "text": null}
  ],
  "occurred": 1
}
```
`occurred` = number of matching words.

### `ContentSearchResponse` / `ContentSearchResult`
```json
{
  "results": [
    {"book": "Genesis", "chapter": 1, "verse": 1, "text": "In the beginning...", "translation": "kjv",
     "word_info": [{"short_gloss": "...", "gloss": "..."}]}
  ],
  "occurred": 3,
  "in_verses": 2,
  "matched": "detest"
}
```
`occurred` = total times the term appears; `in_verses` = number of verses containing it.
`matched` = the term a loose search actually used; `null` for strict searches.
`results` stops at 1000 verses even when `in_verses` is higher.

Search speed: the Hebrew/Greek glosses for every verse (`search.word_notes()`) are loaded into
memory once at startup (about 0.6s and 180 MB), so a text search only reads the translation db.

### `TranslationInfo`
`{"code": "kjv", "label": "King James Version"}`

---

## Internal contract: adding a translation

`/verse`, `/verses`, `/chapter` all go through:

1. `translations.resolve(code)` → `{"label", "engine", "session"}`
2. `passages.fetch_verse_data(session, hebrew, greek, book, chapter, verse_s=None, verse_e=None)`
   → `(translation_v, original_v, word_info)`
3. `passages.build_verse_responses(translation_v, original_v, word_info, code)` → `list[VerseResponse]` dicts

A new translation only has to supply **`translation_v`**: a list, ordered by verse, of objects with
at least `.verse`, `.chapter` and `.text` attributes (`id`, `book_id`, `verified` are optional).
SQLAlchemy rows, `schema.Verse` instances and `types.SimpleNamespace` objects all work, because
`build_verse_responses` only reads attributes. Pairing with the original is done on `.verse`.

- DB-backed translation (KJV): `session` is a SQLAlchemy session over a DB with the `books`/`verses` tables from `app/model.py`.
- API-backed translation (ESV): no DB. Pass `None` as the session to `fetch_verse_data` (it then
  returns `[]` for `translation_v`; ignore it) and build `translation_v` yourself from the API response.

## ESV status (work in progress)

- Source: ESV API `GET https://api.esv.org/v3/passage/text/`, header `Authorization: Token <ESV_KEY>`.
  Docs: https://api.esv.org/docs/passage-text/
- Request params used (`esv.get_esv`): `q` (`"Genesis 1"` or `"Genesis 1:1-5"`),
  `include-verse-numbers=true`, `include-first-verse-numbers=true` (so verse 1 gets its `[1]` marker),
  `indent-paragraphs=0`, and `false` for `include-headings`, `include-footnotes`,
  `include-short-copyright`, `include-passage-references`.
- Response: `passages[0]` is one string with `[n]` markers before each verse, e.g.
  `"[1] In the beginning, ... [2] The earth was ...\n\n[3] And God said, ..."`.
  Paragraph breaks (`\n\n`) come from the ESV and cannot be turned off by a param.
- Splitting on `[n]` only works within one chapter; cross-chapter ranges would mislabel chapters.
- Wired up: `/verse`, `/verses`, `/chapter` with `translation=esv` (shared `passages.load_passage`).
  `/search_text_strict` and `/search_text_loose` use `esv.search`, which pages through
  `GET https://api.esv.org/v3/passage/search/` (100 per page) and returns rows shaped like the db query.
- `esv.get_esv` always returns `list[schema.Verse]`; `get_verse`, `get_verses`, `get_chapter` are thin wrappers.
  It raises on an HTTP error or empty passage; the endpoints turn that into a generic 400.
- Key lives in `.env` as `ESV_KEY` (the app won't start without it).

### How `esv.get_esv` turns the text into verses

```python
parts = re.split(r'\[(\d+)\]', passages[0])[1:]
return [schema.Verse(chapter=int(chapter), verse=int(n), text=t.strip())
        for n, t in zip(parts[::2], parts[1::2])]
```

1. **Split on the markers.** `re.split` with a capture group `( )` keeps the numbers, so the
   numbers and texts take turns in one list. `[1:]` drops the empty string before the first `[1]`:
   `['1', 'Now there was...', '2', 'This man came...', '3', 'Jesus answered...']`
2. **Make two lines.** `parts[::2]` = every other item starting at the 1st → the numbers
   `['1', '2', '3']`. `parts[1::2]` = every other item starting at the 2nd → the texts.
3. **Pair them with `zip`.** `zip` walks both lists together, first with first, second with second:
   `('1', 'Now there...'), ('2', 'This man...'), ('3', 'Jesus answered...')`.
4. **Wrap each pair in a `schema.Verse`.** You read it with dot access
   (`v.verse`, `v.text`), the same way you read a SQLAlchemy row. So `build_verse_responses`,
   which only reads `.verse` to find the matching Greek/Hebrew verse, treats ESV verses exactly
   like KJV rows.
5. **Schema.** ESV verses have no DB `id`/`book_id`, which is why those fields on `schema.Verse`
   are optional.
