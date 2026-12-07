"""Compare a rebuilt db in build/ against today's db and print one PASS/FAIL line per check.

    python -m source.check_build greek|hebrew [--old .] [--new build] [--show WORD_REF ...]

Exits 1 if any check fails. Output stays short on purpose: counts plus at most 5 sample ids.
"""
import argparse
import json
import os
import re
import sqlite3
import sys

from .lexicon_common import book_number_by_name, norm

TABLES = ("books", "verses", "word_info")
DB_INFO_KEYS = {"built_at", "builder", "sources", "lexicon", "word_ref_format", "schema_version"}
JSON_KEYS = {"headline", "intro", "groups", "notes"}
WORD_REF_RE = re.compile(r"^\d{1,2}\.\d+\.\d+\.\d+$")

MIN_COVERAGE = 0.9
# Book names BDB / Abbott-Smith write as link text; the parser moves them into refs.
REF_WORDS = {"1John", "Acts", "Amos", "Deut", "Eccl", "Exod", "Ezek", "Ezra", "Hosea", "James", "Joel",
             "John", "Jonah", "Josh", "Judg", "Luke", "Mark", "Matt", "Micah", "Nahum", "Phil", "Prov",
             "Ruth", "Song", "Titus", "Zech", "Zeph", "Esdra", "Jdth", "Joshua", "Macc", "also"}
_WORD_RE = re.compile(r"[^\W\d_]{4,}")

failed = False


def _words(text):
    return _WORD_RE.findall(text or "")


def _json_text(d):
    parts = [d["intro"] or "", d["notes"] or "", d["headline"] or ""] + [g["title"] or "" for g in d["groups"]]
    stack = [s for g in d["groups"] for s in g["senses"]]
    while stack:
        s = stack.pop()
        stack.extend(s["senses"])
        parts.append(s["text"])
    return " ".join(parts)


def report(name, ok, count, samples=()):
    global failed
    failed |= not ok
    line = f"{'PASS' if ok else 'FAIL'} {name} {count}"
    if not ok and samples:
        line += "  e.g. " + ", ".join(str(s) for s in list(samples)[:5])
    print(line)


def old_columns(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA old.table_info({table})")]


def check(lang, old_dir, new_dir, show):
    old_path, new_path = os.path.join(old_dir, f"{lang}.db"), os.path.join(new_dir, f"{lang}.db")
    for p in (old_path, new_path):
        if not os.path.exists(p):
            report("counts", False, f"{p} not found")
            return
    conn = sqlite3.connect(new_path)
    conn.execute("ATTACH DATABASE ? AS old", (old_path,))
    conn.create_function("norm", 1, norm, deterministic=True)

    # 1. counts
    bad = [t for t in TABLES if conn.execute(f"SELECT count(*), max(id) FROM old.{t}").fetchone()
           != conn.execute(f"SELECT count(*), max(id) FROM main.{t}").fetchone()]
    report("counts", not bad, ", ".join(f"{t}={conn.execute(f'SELECT count(*) FROM main.{t}').fetchone()[0]}"
                                        for t in TABLES), bad)

    # 2. every old column unchanged
    diffs = {}
    for t in TABLES:
        cols = ", ".join(old_columns(conn, t))
        n = conn.execute(f"SELECT count(*) FROM (SELECT {cols} FROM old.{t} EXCEPT SELECT {cols} FROM main.{t})").fetchone()[0]
        n += conn.execute(f"SELECT count(*) FROM (SELECT {cols} FROM main.{t} EXCEPT SELECT {cols} FROM old.{t})").fetchone()[0]
        if n:
            ids = [r[0] for r in conn.execute(
                f"SELECT id FROM (SELECT {cols} FROM old.{t} EXCEPT SELECT {cols} FROM main.{t}) LIMIT 5")]
            diffs[t] = (n, ids)
    report("old_columns", not diffs, "rows differing: " + str({t: n for t, (n, _) in diffs.items()} or 0),
           [f"{t}:{ids}" for t, (_, ids) in diffs.items()])

    new_cols = {r[1] for r in conn.execute("PRAGMA main.table_info(word_info)")}
    tables = {r[0] for r in conn.execute("SELECT name FROM main.sqlite_master WHERE type = 'table'")}
    missing = ({"word_ref", "language", "lexicon_id"} - new_cols) | ({"lexicon", "db_info"} - tables)
    report("schema", not missing, "new columns and tables present" if not missing else "missing", sorted(missing))
    if missing:
        return

    # 3. full definitions start with today's text (hebrew)
    if lang == "hebrew":
        rows = conn.execute("""SELECT DISTINCT w.definition, l.definition, w.lexicon_id FROM main.word_info w
                               LEFT JOIN lexicon l ON l.id = w.lexicon_id
                               WHERE w.definition IS NOT NULL AND w.definition <> ''""").fetchall()
        bad = [lid for old, full, lid in rows if not full or not norm(full).startswith(norm(old))]
        report("full_definitions", not bad, f"{len(rows) - len(bad)}/{len(rows)} entries", bad)

    # 4. word_ref
    rows = conn.execute("""SELECT w.id, w.word_ref, b.name FROM word_info w
                           JOIN verses v ON v.id = w.verse_id JOIN books b ON b.id = v.book_id""").fetchall()
    bad = [i for i, ref, name in rows
           if not ref or not WORD_REF_RE.match(ref) or int(ref.split(".")[0]) != book_number_by_name(name)]
    dupes = conn.execute("SELECT count(*) - count(DISTINCT word_ref) FROM word_info").fetchone()[0]
    report("word_ref", not bad and not dupes, f"{len(rows)} refs, {dupes} duplicates", bad)

    # 5. lexicon links
    missing = [r[0] for r in conn.execute("""SELECT w.id FROM word_info w LEFT JOIN lexicon l ON l.id = w.lexicon_id
        WHERE w.definition IS NOT NULL AND w.definition <> '' AND l.id IS NULL LIMIT 5""")]
    stray = [r[0] for r in conn.execute("""SELECT id FROM word_info
        WHERE (definition IS NULL OR definition = '') AND lexicon_id IS NOT NULL LIMIT 5""")]
    bad_json = []
    for lid, js in conn.execute("SELECT id, definition_json FROM lexicon"):
        try:
            if set(json.loads(js)) != JSON_KEYS:
                bad_json.append(lid)
        except (TypeError, ValueError):
            bad_json.append(lid)
    n_lex = conn.execute("SELECT count(*) FROM lexicon").fetchone()[0]
    report("lexicon_links", not (missing or stray or bad_json),
           f"{n_lex} lexicon rows; missing {len(missing)}, stray {len(stray)}, bad json {len(bad_json)}",
           missing + stray + bad_json)

    # 5b. definition_json keeps the dictionary's words (book names moved into refs don't count)
    low = []
    for lid, definition, js in conn.execute("SELECT id, definition, definition_json FROM lexicon"):
        # [2:]: BDB header "H7072. qanno"; "(with)" is the OCR typo for "(c)" that the parser relabels
        want = [w for w in _words((definition or "").replace("(with)", ""))[2:] if w not in REF_WORDS]
        if len(want) < 5:
            continue
        have = set(_words(_json_text(json.loads(js))))
        cov = sum(w in have for w in want) / len(want)
        if cov < MIN_COVERAGE:
            low.append((round(cov, 2), lid))
    report("json_coverage", not low, f"{len(low)} entries under {MIN_COVERAGE:.0%}", sorted(low)[:5])

    # 6. foreign keys (word_info.lexicon_id -> lexicon.id, word_info.verse_id -> verses.id, ...)
    fk = conn.execute("PRAGMA main.foreign_key_check").fetchall()
    has_fk = any(r[2] == "lexicon" for r in conn.execute("PRAGMA main.foreign_key_list(word_info)"))
    report("foreign_keys", has_fk and not fk, f"lexicon FK {'declared' if has_fk else 'MISSING'}, {len(fk)} violations",
           [f"{r[0]}:{r[1]}" for r in fk])

    # 7. language
    langs = dict(conn.execute("SELECT language, count(*) FROM word_info GROUP BY language").fetchall())
    allowed = {"greek"} if lang == "greek" else {"hebrew", "aramaic"}
    report("language", set(langs) <= allowed, langs, set(langs) - allowed)
    if "aramaic" in langs:
        books = conn.execute("""SELECT b.name, count(*) FROM word_info w JOIN verses v ON v.id = w.verse_id
            JOIN books b ON b.id = v.book_id WHERE w.language = 'aramaic' GROUP BY b.name""").fetchall()
        print("     aramaic by book:", dict(books))

    # 8. db_info
    keys = {r[0] for r in conn.execute("SELECT key FROM db_info")} if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'db_info'").fetchone() else set()
    report("db_info", keys >= DB_INFO_KEYS, sorted(keys), DB_INFO_KEYS - keys)

    word_col = "greek" if lang == "greek" else "hebrew"
    for ref in show:
        row = conn.execute(f"""SELECT w.{word_col}, w.strongs, w.lexicon_id, w.language, l.definition_json
                               FROM word_info w LEFT JOIN lexicon l ON l.id = w.lexicon_id WHERE w.word_ref = ?""",
                           (ref,)).fetchone()
        if not row:
            print(f"  {ref}: not found")
            continue
        word, strongs, lid, language, js = row
        d = json.loads(js) if js else None
        if not d:
            print(f"  {ref} {word} {strongs} {lid} {language}: no definition")
            continue
        senses = [s for g in d["groups"] for s in g["senses"]]
        first = next((s for s in senses if s["refs"]), None)
        print(f"  {ref} {word} {strongs} {lid} {language} | headline: {d['headline']} | "
              f"groups {len(d['groups'])}, senses {len(senses)} | first refs: "
              f"{[r['display'] for r in first['refs'][:3]] if first else []}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lang", choices=["greek", "hebrew"])
    ap.add_argument("--old", default=".")
    ap.add_argument("--new", default="build")
    ap.add_argument("--show", nargs="*", default=[])
    args = ap.parse_args()
    check(args.lang, args.old, args.new, args.show)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
