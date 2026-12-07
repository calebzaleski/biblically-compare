# Lexicon Rebuild Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce `build/greek.db` and `build/hebrew.db`: today's data unchanged, plus `word_ref` / `language` / `lexicon_id` on every word, a `lexicon` table holding each full dictionary entry once with a structured `definition_json`, and a `db_info` table.

**Architecture:** Shared pure-Python helpers in `source/` (book numbers, verse refs, two definition parsers) are unit-tested. The Greek builder is re-run from the STEPBible files. The Hebrew builder copies today's hebrew.db and upgrades the copy from `DictBDB.json`. A checker script compares old and new dbs and prints PASS/FAIL lines.

**Tech Stack:** Python 3.15 stdlib only (`sqlite3`, `re`, `json`, `html`, `hashlib`), pytest. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-07-lexicon-rebuild-design.md`

## Global Constraints

- Never write to `./greek.db`, `./hebrew.db` or `./kjv.db`. Output only to `build/greek.db` and `build/hebrew.db`.
- Every existing `word_info`, `verses` and `books` column keeps its exact values, including Hebrew `definition` (still 600-char).
- No downloads, no installs, no API or website changes.
- Bulk work runs in scripts that print short summaries (counts plus at most 5 sample lines). Never print whole entries or tables to the terminal. (Caleb's usage rule.)
- `word_ref` = `book.chapter.verse.word`, numbers only, book 1–66 in canonical order, word from 1 (Hebrew `position + 1`, Greek `position`).
- `lexicon_id` = `AS:<TBESG key>` (Greek) or `BDB:<Hnnnn>` (Hebrew).
- Run everything from the repo root with `.venv/bin/python`. Scripts run as modules (`-m source.…`).
- Tests that import from `source.` must start with `pytest.importorskip(...)`, because `source/` isn't in the Docker image and the Docker build runs pytest.
- Stage files by name. Commit on `dev`.

## Review Focus

1. **Docker build:** `source/` is excluded from the image, so the new test files must skip there, not error. Each new test file starts with `pytest.importorskip("source.lexicon_common")` (Tasks 1–3).
2. **Book abbreviation variants:** Greek refs use `Mat/Matt`, `Jhn/John`, `1Jn/1Jo`, `Psa/Pss/PSS`; BDB uses `Rth`, `Son`, `Eze`, `Joe`, `Joh`, `Jam`, `Mar`, `Phi`; hebrew.db names Psalms `Psalm`. All must map. Test in Task 1.
3. **Entries with no numbered senses** (e.g. ἄν G0302, short BDB entries): must give one group with the intro and no crash. Tests in Tasks 2 and 3.
4. **Broken or nested refs** (`<ref='2Ti.4.8, 10'>II <ref='Tim.4.8'>…`), apocrypha refs (`Sir.`, `1Mac.`): no crash, no wrong 1–66 ref. Unknown books give `"ref": null`. Tests in Tasks 1 and 2.
5. **Words with blank definitions** (8 Hebrew Strong's numbers such as H64, H3111): `lexicon_id` stays null and no `lexicon` row is made for them. Checked by check 5 in Task 4.

---

### Task 1: Shared helpers (book numbers, refs, word refs)

**Files:**
- Create: `source/lexicon_common.py`
- Modify: `.gitignore` (add `/build/`)
- Test: `tests/test_lexicon_common.py`

**Interfaces:**
- Produces:
  - `BOOK_NUMBERS: dict[str, int]`: abbreviation → 1–66. Keys: every STEPBible abbreviation (`Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer Lam Ezk Dan Hos Jol Amo Oba Jon Mic Nam Hab Zep Hag Zec Mal Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit Phm Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn Jud Rev`) plus variants `Matt Mark Luke John Acts 1Cor 1Pet 1Tim Phil Jude Pss PSS 1Jo 2Jo 3Jo Rth Son Eze Joe Joh Jam Mar Phi`. Anything else (Sir, Tob, Wis, 1Mac, 3Ki, bare `Tim`) is absent.
  - `book_number_by_name(name: str) -> int`: English db book name → 1–66. Accepts `Psalm` and `Psalms`. Raises `KeyError` on unknown names.
  - `make_word_ref(book: int, chapter: int, verse: int, word: int) -> str` → `"43.3.16.3"`.
  - `Ref = dict` with keys `ref: str | None` (`"44.17.28"`) and `display: str` (`"Act 17:28"`).
  - `parse_ref_list(abbr_text: str) -> list[Ref]`: parses STEPBible ref attributes like `"Act.14.4; 17.32"`, `"Heb.7.21, 23"`, `"Mat.5.43"`. `;` starts a new chapter.verse in the same book; `,` a new verse in the same chapter; `a-b` keeps the first verse as `ref` and the full range in `display`. Returns `[]` when nothing parses.
  - `ref_sort_key(r: Ref) -> tuple`: canonical refs by (book, chapter, verse); `ref is None` after all canonical ones, in original order (stable sort).

- [ ] **Step 1: Write the failing tests** in `tests/test_lexicon_common.py` (first line after imports: `pytest.importorskip("source.lexicon_common")`):

```python
def test_book_numbers():
    assert BOOK_NUMBERS["Gen"] == 1 and BOOK_NUMBERS["Mal"] == 39
    assert BOOK_NUMBERS["Mat"] == 40 and BOOK_NUMBERS["Jhn"] == 43 and BOOK_NUMBERS["Rev"] == 66
    for a, n in [("Matt", 40), ("1Jo", 62), ("Pss", 19), ("PSS", 19), ("Rth", 8), ("Son", 22), ("Eze", 26), ("Joh", 43), ("Jam", 59)]:
        assert BOOK_NUMBERS[a] == n
    assert "Sir" not in BOOK_NUMBERS and "Tim" not in BOOK_NUMBERS and "3Ki" not in BOOK_NUMBERS

def test_book_number_by_name():
    assert book_number_by_name("Psalm") == 19 == book_number_by_name("Psalms")
    assert book_number_by_name("John") == 43 and book_number_by_name("1 Corinthians") == 46

def test_make_word_ref():
    assert make_word_ref(43, 3, 16, 3) == "43.3.16.3"

def test_parse_ref_list():
    assert [r["ref"] for r in parse_ref_list("Act.14.4; 17.32")] == ["44.14.4", "44.17.32"]
    assert [r["ref"] for r in parse_ref_list("Heb.7.21, 23")] == ["58.7.21", "58.7.23"]
    assert parse_ref_list("Mat.5.43") == [{"ref": "40.5.43", "display": "Mat 5:43"}]
    assert parse_ref_list("Sir.3.4")[0]["ref"] is None
    assert parse_ref_list("garbage") == []

def test_ref_sort_key():
    refs = [{"ref": None, "display": "Sir 3:4"}, {"ref": "44.17.28", "display": "Act 17:28"},
            {"ref": "40.5.43", "display": "Mat 5:43"}, {"ref": "40.22.37", "display": "Mat 22:37"}]
    assert [r["display"] for r in sorted(refs, key=ref_sort_key)] == ["Mat 5:43", "Mat 22:37", "Act 17:28", "Sir 3:4"]
```

- [ ] **Step 2: Run, expect the file to be skipped (module missing, so `importorskip` skips it).** `.venv/bin/python -m pytest tests/test_lexicon_common.py -v` → `1 skipped`. This is the red state; it is also exactly what the Docker build will see.
- [ ] **Step 3: Implement `source/lexicon_common.py`** with the interfaces above. The `display` of a non-canonical ref uses the abbreviation as written.
- [ ] **Step 4: Run, expect PASS:** `.venv/bin/python -m pytest tests/test_lexicon_common.py -v`
- [ ] **Step 5: Add `/build/` to `.gitignore`, commit** `source/lexicon_common.py tests/test_lexicon_common.py .gitignore`, message `Add shared book/ref helpers for lexicon rebuild`.

---

### Task 2: Greek (Abbott-Smith / TBESG) definition parser

**Files:**
- Create: `source/greek_definition.py`
- Test: `tests/test_greek_definition.py`

**Interfaces:**
- Consumes: `parse_ref_list`, `ref_sort_key` (Task 1).
- Produces:
  - `greek_plain_text(html: str) -> str`: the same output today's builder stores (`TAG_RE.sub(" ", …)` then whitespace collapsed). Must equal today's greek.db `definition` for the same entry.
  - `parse_greek_definition(html: str, headline: str | None) -> dict`: returns the spec's JSON shape `{"headline", "intro", "groups": [{"label", "title", "senses": [{"label", "text", "refs", "senses"}]}], "notes"}`.

Rules (the markup in TBESG column 8):
- Split on `__` markers: `__I.`, `__II.` … start a group (title = text up to the next marker); `__1.` … start a sense; `__(a)` … (and the typo `__(with)`) start a sub-sense under the current sense.
- Text before the first marker is `intro`. No markers at all → one group `{"label": None, "title": None}` with zero senses, and the whole text as `intro`.
- `<re>…</re>` content goes to `notes` (plain text), not into senses.
- Each `<ref='X'>…</ref>`: `parse_ref_list(X)` adds refs to the current sense (or intro-level sense list if before any sense: put them on a sense with `label: None`). The ref element's text is removed from `text`; leftover empty separators (`, ,`, ` ;`, `: ;`) are tidied.
- Within each sense, `refs` sorted by `ref_sort_key`. Groups/senses keep dictionary order.
- `headline` is passed in (the TBESG gloss column, e.g. "to love"). Builder's call: this is cleaner than the first bold, which for ὁ is "he (she, it), his".

- [ ] **Step 1: Write the failing tests** (`pytest.importorskip("source.lexicon_common")` first, then a plain import of `source.greek_definition` so a missing parser FAILs). Helpers in the test file: `tbesg(key)` returns column 8 for that key; `current_greek_db_definition(key)` reads one row from `./greek.db` and skips if it's missing. Fixtures: short inline HTML strings copied from TBESG for G0025 (ἀγαπάω), G3588 (ὁ, first 2 groups only) and G0302 (ἄν). Have the test read them from TBESG by key with a small helper that opens the file only when the test runs.

```python
def test_agapao_structure():
    d = parse_greek_definition(tbesg("G0025"), "to love")
    assert d["headline"] == "to love"
    s1 = d["groups"][0]["senses"][0]
    assert s1["label"] == "1." and s1["text"].startswith("Of human affection")
    assert s1["refs"][0] == {"ref": "40.5.43", "display": "Mat 5:43"}
    assert [r["ref"] for r in s1["refs"]] == sorted([r["ref"] for r in s1["refs"]], key=lambda x: tuple(map(int, x.split("."))))
    assert d["groups"][0]["senses"][1]["senses"][0]["label"] == "(a)"
    assert d["notes"].startswith("SYN.")

def test_article_groups():
    d = parse_greek_definition(tbesg("G3588"), "the/this/who")
    assert [g["label"] for g in d["groups"]][:2] == ["I.", "II."]
    assert d["groups"][0]["title"].startswith("As demonstr. pron.")
    assert "__" not in json.dumps(d, ensure_ascii=False)

def test_no_markers_entry():
    d = parse_greek_definition(tbesg("G0302"), "if")
    assert len(d["groups"]) == 1 and d["groups"][0]["senses"] == [] and "conditional particle" in d["intro"]

def test_nested_broken_ref_does_not_crash():
    html = "<b>x</b> __1. <b>y</b>: <ref='2Ti.4.8, 10'>II <ref='Tim.4.8'>Tim 4:8</ref>, 10</ref>, <ref='Sir.3.4'>Sir.3:4</ref>"
    refs = parse_greek_definition(html, None)["groups"][0]["senses"][0]["refs"]
    assert {"ref": "55.4.8", "display": "2Ti 4:8"} in refs
    assert refs[-1]["ref"] is None

def test_plain_text_matches_today():
    assert greek_plain_text(tbesg("G0025")) == current_greek_db_definition("G0025")  # skip if ./greek.db missing
```

- [ ] **Step 2: Run, expect FAIL:** `.venv/bin/python -m pytest tests/test_greek_definition.py -v`
- [ ] **Step 3: Implement `source/greek_definition.py`.** Use `html.unescape` on text pieces.
- [ ] **Step 4: Run, expect PASS.** Then run a coverage script, `.venv/bin/python -m source.greek_definition --survey`. It parses every TBESG entry and prints only: entries parsed, entries that raised (should be 0), refs total, refs with `ref: None`, and up to 5 sample unparsed ref attributes.
- [ ] **Step 5: Commit** `source/greek_definition.py tests/test_greek_definition.py`, message `Parse Abbott-Smith definitions into structured JSON`.

---

### Task 3: Hebrew (BDB) definition parser

**Files:**
- Create: `source/bdb_definition.py`
- Test: `tests/test_bdb_definition.py`

**Interfaces:**
- Consumes: `BOOK_NUMBERS`, `make_word_ref`-style formatting, `ref_sort_key` (Task 1).
- Produces:
  - `load_bdb(path: str) -> dict[str, str]`: `top` → raw HTML, skipping `DictInfo`.
  - `bdb_plain_text(html: str) -> str`: tags stripped (each tag → space), `html.unescape`, `‎` removed, whitespace collapsed. Its first 600 chars must line up with today's hebrew.db definition (see test).
  - `parse_bdb_definition(html: str) -> dict`: same JSON shape as Task 2.

Rules (BDB markup):
- Split into `<p>` paragraphs. Paragraph 1 is the `<b>Hnnnn. name</b>` header: dropped from the JSON (it's the entry id).
- The next paragraph is `intro`. `headline` = text of the `<b>` that directly follows the part-of-speech `<b>` (H1254 → "shape, create"); `None` if absent (H430).
- A paragraph starting `<b>X</b>`:
  - X is a stem name (Qal, Niph`al, Pi`el, Pu`al, Hiph`il, Hoph`al, Hithpa`el, Pe`al, Pa`el, Haph`el, Ithpe`el, plus any other bold non-numeric word that isn't a sense label): start a new group, `label: None`, `title: X`.
  - X matches `^\d+\.?$`: new sense in the current group.
  - X matches `^[a-z]\.$`: sub-sense of the last numbered sense (or a top-level sense if none yet).
  - X matches `^\d+\. [a-z]\.$`: new numbered sense with a first sub-sense.
- Other paragraphs append to the current sense's `text` (or `intro` before any sense).
- Refs: each `<a href='bible://Book.C.V'>…</a>` → `{"ref": f"{BOOK_NUMBERS[Book]}.C.V", "display": f"{Book} C:V"}`; unknown Book → `ref: None`. The link element is removed from `text`. Refs sorted per sense with `ref_sort_key`. `notes` is `None`.
- No sense paragraphs → one group `{label: None, title: None, senses: []}`.

- [ ] **Step 1: Write the failing tests** (importorskip `source.lexicon_common` first, then a plain import of `source.bdb_definition`; helpers `current_hebrew_db_definition(strongs_prefix)` reads one row from `./hebrew.db` whose definition starts with that `Hnnnn.` and skips if the db is missing; load `source/Hebrew/DictBDB.json` once in a module-level fixture).

```python
def test_bara(bdb):
    d = parse_bdb_definition(bdb["H1254"])
    assert d["headline"] == "shape, create"
    assert any(g["title"] == "Qal" for g in d["groups"])
    first = next(s for g in d["groups"] for s in g["senses"] if s["label"].startswith("1"))
    assert {"ref": "1.1.1", "display": "Gen 1:1"} in first["refs"]

def test_elohim_letters_nest(bdb):
    d = parse_bdb_definition(bdb["H430"])
    s1 = d["groups"][0]["senses"][0]
    assert s1["label"].startswith("1") and [x["label"] for x in s1["senses"]][:2] == ["a.", "b."]
    assert d["headline"] is None

def test_refs_sorted(bdb):
    for g in parse_bdb_definition(bdb["H430"])["groups"]:
        for s in g["senses"]:
            keys = [ref_sort_key(r) for r in s["refs"]]
            assert keys == sorted(keys)

def test_plain_text_lines_up_with_today(bdb):
    old = current_hebrew_db_definition("H1254")  # skip if ./hebrew.db missing
    assert norm(bdb_plain_text(bdb["H1254"])).startswith(norm(old)[:200])
```

`norm` = collapse whitespace and drop spaces before `,;:.)`. Builder: if the 200-char prefix doesn't line up, adjust `bdb_plain_text` until it does for H1254, H430 and H853. That's the evidence the right entry is matched.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `source/bdb_definition.py`.**
- [ ] **Step 4: Run, expect PASS.** Then `.venv/bin/python -m source.bdb_definition --survey` prints only: entries parsed, raised (0), entries with no senses, refs total, `ref: None` count, 5 sample unknown book abbreviations.
- [ ] **Step 5: Commit** `source/bdb_definition.py tests/test_bdb_definition.py`, message `Parse BDB definitions into structured JSON`.

---

### Task 4: Checker script

**Files:**
- Create: `source/check_build.py`

**Interfaces:**
- Produces: CLI `.venv/bin/python -m source.check_build {greek|hebrew} [--old .] [--new build] [--show WORD_REF ...]`. Prints one line per check, `PASS <name> <count>` or `FAIL <name> <count>`, plus at most 5 sample ids per FAIL. Exits non-zero if any FAIL.

Checks (spec "Checks" 1–5), done in SQL with `ATTACH DATABASE` so nothing big comes into Python:
1. `counts`: `books`, `verses`, `word_info` row counts and `max(id)` equal.
2. `old_columns`: `SELECT <every old column> FROM old.X EXCEPT SELECT … FROM main.X` is empty, both directions, for all three tables.
3. `full_definitions` (hebrew only): for every word with a non-blank old definition, `lexicon.definition` (via `lexicon_id`) starts with the old text after `norm()` (from Task 3; register it as a SQLite function).
4. `word_ref`: unique, not null, matches `^\d{1,2}\.\d+\.\d+\.\d+$`, and book part equals `book_number_by_name(books.name)`.
5. `lexicon_links`: words with non-blank `definition` have a `lexicon_id` present in `lexicon`; words with blank `definition` have null `lexicon_id`; every `lexicon` row has valid JSON in `definition_json` with keys `headline,intro,groups,notes`.
6. `language`: only `greek` in greek.db; only `hebrew`/`aramaic` in hebrew.db; prints the aramaic count and the books it occurs in (expect Daniel, Ezra, plus a few others like Jer 10:11, Gen 31:47).
7. `db_info`: all six keys from the spec present.

`--show` prints, for each given word_ref, one compact block: original word, `lexicon_id`, `headline`, number of groups and senses, first 3 refs of the first sense.

- [ ] **Step 1:** Implement. Running it now against missing `build/` files must print a clear `FAIL counts build/greek.db not found` and exit 1. Verify: `.venv/bin/python -m source.check_build greek; echo $?` → `1`.
- [ ] **Step 2: Commit** `source/check_build.py`, message `Add old-vs-new db checker for lexicon rebuild`.

---

### Task 5: Greek builder

**Files:**
- Modify: `source/Greek/build_greek_db.py`

**Interfaces:**
- Consumes: Tasks 1, 2, 4.
- Changes:
  - `DB_PATH` → `<repo>/build/greek.db` (create `build/`). Never touches `./greek.db`.
  - `load_lexicon()` also keeps the raw HTML: value becomes `(headword, translit, morph, gloss, definition, raw_html)`.
  - `lexicon_lookup(lexicon, strongs) -> tuple[str, tuple] | None` returns the matched key too.
  - `word_info` gets `word_ref`, `language` (`'greek'`), `lexicon_id` (`'AS:' + key`, or null when no definition). Word ref book number = `BOOK_NUMBERS[book_abbr]`.
  - New `lexicon` table (spec schema), one row per key actually used: `headword` = TBESG col 3, `definition` = `greek_plain_text(raw)`, `definition_json` = `json.dumps(parse_greek_definition(raw, gloss), ensure_ascii=False)`.
  - `db_info` rows: `built_at`, `builder` = `source/Greek/build_greek_db.py`, `sources` = JSON list of `{file, sha256}` for the 3 source files, `lexicon` = `Abbott-Smith via STEPBible TBESG`, `word_ref_format` = `book.chapter.verse.word, numbers only, word from 1`, `schema_version` = `2`.
  - Indexes: `CREATE UNIQUE INDEX ix_word_info_word_ref ON word_info(word_ref)`, `CREATE INDEX ix_word_info_lexicon_id ON word_info(lexicon_id)`.
  - Run as `.venv/bin/python -m source.Greek.build_greek_db`.

- [ ] **Step 1:** Make the changes.
- [ ] **Step 2: Build:** `.venv/bin/python -m source.Greek.build_greek_db` → prints the existing 3 summary lines plus `lexicon rows: N`.
- [ ] **Step 3: Check:** `.venv/bin/python -m source.check_build greek --show 43.3.16.3 43.3.16.4` → all PASS. If `old_columns` FAILs, the source files differ from what built today's greek.db: **stop and report to Caleb with the sample ids**, don't adjust the old columns.
- [ ] **Step 4: Commit** `source/Greek/build_greek_db.py`, message `Greek builder: word_ref, language, lexicon table, db_info`.

---

### Task 6: Hebrew builder

**Files:**
- Create: `source/Hebrew/build_hebrew_db.py`

**Interfaces:**
- Consumes: Tasks 1, 3, 4.
- Behaviour:
  1. `shutil.copyfile("hebrew.db", "build/hebrew.db")`; all writes go to the copy.
  2. `ALTER TABLE word_info ADD COLUMN word_ref VARCHAR(20)`, `language VARCHAR(10)`, `lexicon_id VARCHAR(20)`.
  3. Stream `word_info.id, position, morph, definition, headword, verse_id, books.name, chapter, verse` in id order.
  4. `word_ref` = `make_word_ref(book_number_by_name(name), chapter, verse, position + 1)`.
  5. `language` = `aramaic` if morph starts with `A`, `hebrew` if `H`; words with no morph take the majority language of morph-bearing words in the same verse, else `hebrew`.
  6. `lexicon_id`: match `^(H\d+[a-z]?)\.` at the start of `definition`. Set to `BDB:<match>` if that key is in DictBDB; else null and count it (expected 0 non-blank misses).
  7. `lexicon` rows, one per used key: `source='BDB'`, `entry=key`, `headword` = first word's `headword`, `definition = bdb_plain_text(html)`, `definition_json = json.dumps(parse_bdb_definition(html), ensure_ascii=False)`.
  8. Updates via `executemany` in one transaction. Then the same two indexes and `db_info` as Task 5 (`builder` = `source/Hebrew/build_hebrew_db.py`, `sources` = `hebrew.db` + `DictBDB.json` sha256, `lexicon` = `BDB via DictBDB.json`). Finish with `VACUUM`.
  9. Print only: rows updated, aramaic count, lexicon rows, unmatched-definition count, output file size in MB.

- [ ] **Step 1:** Implement.
- [ ] **Step 2: Build:** `.venv/bin/python -m source.Hebrew.build_hebrew_db` → expect lexicon rows ≈ 8,500, unmatched 0, size roughly 0.3–0.4 GB.
- [ ] **Step 3: Check:** `.venv/bin/python -m source.check_build hebrew --show 1.1.1.1 1.1.1.2 1.1.1.4` → all PASS. If `word_ref` uniqueness FAILs, stop and report the sample ids to Caleb.
- [ ] **Step 4: Commit** `source/Hebrew/build_hebrew_db.py`, message `Add Hebrew builder: full BDB in lexicon table, word_ref, language`.

---

### Task 7: Final verification and handoff notes

**Files:**
- Modify: `CLAUDE.md` (Structure: `source/` line now names the builders and `check_build.py`; Data section: one line saying the dbs carry `word_ref` / `language` / `lexicon_id` + `lexicon` + `db_info` tables, built into `build/` and copied to the server by Caleb)

- [ ] **Step 1: Hand checks:** `.venv/bin/python -m source.check_build greek --show $(seq -f "43.3.16.%g" 1 26 | tr '\n' ' ')` and `… hebrew --show 1.1.1.1 … 1.1.1.7` plus one Aramaic word in Daniel 2:4 and the H5921 case (pick its word_ref with a one-line `sqlite3 … LIMIT 1`). Read the compact output; confirm headlines and first refs make sense (e.g. ὁ → `AS:G3588`, עַל → `BDB:H5922`).
- [ ] **Step 2: Tests against the new files:** `ln -sf ../kjv.db build/kjv.db && DATA_DIR=build .venv/bin/python -m pytest -q` → all pass (ESV tests need network).
- [ ] **Step 3: Startup load time:** `DATA_DIR=build .venv/bin/python -c "import time,app.services.search as s;t=time.time();s.word_notes();print(round(time.time()-t,2))"` and the same with `DATA_DIR=.`. New should be within ~20% of old.
- [ ] **Step 4: Full suite on old files still passes:** `.venv/bin/python -m pytest -q`.
- [ ] **Step 5: Update CLAUDE.md, commit** `CLAUDE.md`, message `CLAUDE.md: note lexicon rebuild outputs and builders`.
- [ ] **Step 6: Report to Caleb:** a table of check results, file sizes, and the copy-to-server steps: copy `build/greek.db` and `build/hebrew.db` over the server's `/app/data` files, then restart the API. Also note that BDB refs use Hebrew verse numbers (e.g. Psa 8:6 in BDB is 8:5 in English Bibles); left as-is for now.
