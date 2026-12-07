# Lexicon rebuild: greek.db and hebrew.db

Date: 2026-12-07
Status: approved by Caleb

## Why

The goal of the site is that anyone, including people with no Greek or Hebrew, can find what a word
meant when it was first written. The word panel's definition today is one big block of scholar
shorthand with stray `__I.` / `__1.` marks, Hebrew definitions are cut off at 600 characters, and
Greek part of speech / morphology / parsing all show the same code. This round fixes the data so a
later website change can show a clear, structured definition.

## Scope

In: rebuilding `greek.db` and `hebrew.db` (build scripts, new columns, one new table, checks).

Out (later, separate projects):
- API: passing the new fields through, and decoding morph/parsing codes into plain words.
- Website word panel (layout agreed, see "Later" below).
- English-word links (KJV `english_words` + `word_links` tables).

Anti-goals: changing any existing column's values other than Hebrew `definition`; touching the
live databases or the server; downloading anything.

## Findings that shape the design

- Greek: `source/Greek/build_greek_db.py` reads TAGNT + TBESG (Abbott-Smith). It strips all HTML from
  the definition, which is why the structure (`<b>` meanings, `__1.` senses, `<ref=...>` links) is
  lost. Today's db definitions match this source for all 5,550 Strong's numbers (letter-suffixed ones
  like `G0007G` go through `lexicon_lookup`'s fallback).
- Greek `parsing`, `morph` and `pos` all hold the same code (e.g. `T-NSM`). Kept as-is by decision.
- Hebrew: there is no build script. hebrew.db's lexicon fields equal `source/Hebrew/hebrew_final.json`
  exactly, and that file's definitions are capped at 600 characters.
- The full BDB is in `source/Hebrew/DictBDB.json` (8,091 entries, HTML, keyed like `H1254`).
- 514 Hebrew Strong's numbers differ from their BDB entry number (e.g. word strongs `H5921`, definition
  begins `H5922. al ...`). So full definitions must be found by the `Hnnnn.` prefix at the start of
  the current definition, not by the word's Strong's number. This finds 8,531 of 8,539; the other 8
  (e.g. H64, H65, H3111) have blank definitions today and stay blank.
- 73,753 Hebrew words have no short gloss; some short glosses are fragments of the definition. Not
  changed this round (columns kept as-is).
- Hebrew `position` starts at 0, Greek at 1. Greek positions have gaps (John 3:16 has no word 11).

## Approaches considered

1. Separate small `lexicon.db`, one row per entry, joined by the API. Smallest data change, but adds a
   new file and API work.
2. **Rebuild greek.db and hebrew.db with the new fields (chosen by Caleb).** Everything lives with the
   words; no new file to deploy.
3. Parse the text in the website. Ruled out: Hebrew is already truncated and Greek bold markers are gone.

## Storage decision (added after sizing)

Copying the full definition and its JSON onto every word row would make hebrew.db about 6 GB (e.g. אֵת's
entry repeated on 10,937 rows) and slow `/search_def` on the server. So each db gets a `lexicon` table
with one row per dictionary entry, and words point to it with `lexicon_id`. Approved by Caleb.

## Changes to `word_info` (both dbs)

Existing columns keep their names, types and values, including Hebrew `definition` (still the
600-char text, so search and the Swift app are unchanged).

New columns:

| Column | Type | Example | Notes |
|---|---|---|---|
| `word_ref` | VARCHAR(20) | `43.3.16.3` | book.chapter.verse.word, numbers only. Book = canonical number (Genesis 1 … Revelation 66). Word counts from 1 in both languages (Hebrew = `position + 1`, Greek = `position`, gaps kept). Unique, indexed. |
| `language` | VARCHAR(10) | `greek` | `greek`, `hebrew` or `aramaic`. Hebrew vs Aramaic from the first letter of the OSHB `morph` (`H…` / `A…`). 38,486 Hebrew-side words have no morph: they take the language of the other words in their verse, else `hebrew`. |
| `lexicon_id` | VARCHAR(20) | `AS:G0025`, `BDB:H5922` | Points to `lexicon.id`. Greek: the TBESG key `lexicon_lookup` matched. Hebrew: the `Hnnnn` prefix of the current definition. Null when there is no definition. Indexed. |

## New `lexicon` table (both dbs)

```
lexicon(
  id              VARCHAR(20) PRIMARY KEY,   -- 'AS:G0025' / 'BDB:H5922'
  source          VARCHAR(10) NOT NULL,      -- 'AS' / 'BDB'
  entry           VARCHAR(10) NOT NULL,      -- 'G0025' / 'H5922'
  headword        VARCHAR(80),
  definition      TEXT,                      -- full plain text, tags stripped, whitespace collapsed
  definition_json TEXT                       -- see below
)
```

Only entries some word points to are stored (about 5,550 Greek, 8,500 Hebrew).

## `definition_json` shape

```json
{
  "headline": "to love",
  "intro": "ἀγαπάω, -ῶ, [in LXX chiefly for אהב ;]",
  "groups": [
    {
      "label": "I.",
      "title": "As demonstr. pron.",
      "senses": [
        {
          "label": "1.",
          "text": "Of human affection, to men: τ. πλησίον; to Christ; to God",
          "refs": [
            {"ref": "40.5.43", "display": "Mat 5:43"},
            {"ref": "40.22.37", "display": "Mat 22:37"}
          ],
          "senses": []
        }
      ]
    }
  ],
  "notes": "SYN.: φιλέω. ..."
}
```

- `headline`: the first bold meaning in the entry (Greek `<b>…</b>` after the headword; Hebrew the
  first `<b>` after the part-of-speech). May be null.
- `groups`: top-level Roman-numeral sections. Entries without them get one group with null label/title.
- `senses`: numbered/lettered meanings, nested as in the dictionary (`1.` → `(a)`).
- `refs`: verse references found in that sense, as numeric `book.chapter.verse` plus a readable label.
  Ranges and continuations (`Act.14:4, 17:32`, `Heb.7:21, 23`, `5:1-2`) expand to each verse; a range
  keeps its first verse as `ref` and the full range in `display`.
- `notes`: trailing material such as SYN./etymology blocks, kept as text.

Ordering: groups and senses stay in dictionary order (so numbering reads 1, 2, 3). Inside each sense,
`refs` are sorted Genesis → Revelation, then chapter, then verse. This is the "by book ascending where
it makes sense" rule.

Text in `text`/`intro`/`notes` is plain text (tags stripped). Nothing from the dictionary is dropped:
every piece of `lexicon.definition` appears somewhere in the JSON.

Refs to books outside the 66 (Sirach, Tobit, 1 Maccabees and other LXX books cited by Abbott-Smith)
are kept with `"ref": null` and sorted after the canonical ones.

## New `db_info` table (both dbs)

```
db_info(key TEXT PRIMARY KEY, value TEXT)
```

Rows: `built_at` (ISO time), `builder` (script name), `sources` (file names + SHA-256), `lexicon`
(`Abbott-Smith via STEPBible TBESG` / `BDB via DictBDB.json`), `word_ref_format`
(`book.chapter.verse.word, numbers only, word from 1`), `schema_version` (`2`).

## Build scripts

- `source/Greek/build_greek_db.py`: keep everything it does; also keep the raw HTML definition long
  enough to build `definition_json`, and add the new columns and `db_info`.
- `source/Hebrew/build_hebrew_db.py` (new): copy today's hebrew.db and upgrade the copy (new columns,
  `lexicon`, `db_info`) from `DictBDB.json`. Builder's call: a from-scratch rebuild isn't possible from
  `hebrew_final.json` alone, because `verses.text` comes from another file, and the checks require
  every existing column to stay identical anyway.
- Shared helpers (book numbers, reference parsing, sense splitting) in `source/lexicon_common.py`.
- Output goes to `build/greek.db` and `build/hebrew.db` (git-ignored). The current dbs are never written.
- Book-name tables: Greek refs use STEPBible abbreviations (`Mat`, `Jhn`, `1Co`); BDB uses OSIS-like
  (`Gen`, `Psa`, `1Kin` in text, `bible://Gen.1.1` in links). Both map to 1–66.

## Checks (must pass before handoff)

1. Same `books`, `verses` and `word_info` row counts and ids as the current dbs.
2. Every existing column identical to the current db (both dbs, all rows).
3. For every Hebrew word with a non-blank old definition, its `lexicon.definition` starts with that
   old (600-char) text, modulo whitespace.
4. `word_ref` unique and well-formed in both dbs.
5. Every word with a non-blank `definition` has a `lexicon_id` that exists in `lexicon`, and every
   `lexicon` row has `definition_json`.
6. Hand check ~20 words: John 3:16 (all), Genesis 1:1 (all), ὁ G3588, אֵת H853, אֱלֹהִים H430,
   an Aramaic word in Dan 2, a Hebrew mismatch case (H5921 → BDB H5922).
7. Existing pytest suite passes with `DATA_DIR=build` (kjv.db linked in).
8. Text-search startup still works (`word_notes()` loads), and load time is not much slower.
9. All bulk work runs in scripts that print short summaries (Caleb's usage rule).

## Handoff

Caleb copies `build/greek.db` and `build/hebrew.db` to the server himself, over the old ones, and restarts the API.
Old files stay on the Mac untouched as the backup.

## Later (not this round)

- API: add `word_ref`, `language`, `lexicon_id` and the joined `lexicon.definition_json` to the word response; decode Greek
  and Hebrew morph codes into plain words.
- Website word panel: Basic meaning, Strong's, Headword, Part of speech at the top; "In this verse"
  gloss + decoded parsing in one small line under the word; `definition_json` as groups → bullets →
  sorted verses below.
- English-word links: `english_words` + `word_links` in kjv.db, joined on `word_ref`, from a free
  Strong's-tagged KJV (download needs Caleb's yes). ESV not linked.

## Left to the builder

- Exact regexes for splitting senses in each dictionary's markup.
- How to handle odd refs the parser can't read (keep them in `text`, skip from `refs`, count them in
  the check output).
- Index choices beyond the unique `word_ref` index.
