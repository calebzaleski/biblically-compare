"""
KJV Targeted Verse Patcher
--------------------------
Fixes the 11 specific verse count mismatches found by the verifier.
Uses explicit verse ranges in the URL to force the correct result.
"""

import json
import time
import requests

BASE_URL  = "https://bible-api.com"
JSON_FILE = "kjv_bible.json"

# (book_name, chapter, url_with_range, expected_verse_count)
# Single-chapter books need "book+1:1-N" format to avoid being parsed as a verse reference
FIXES = [
    ("Exodus",         21, "Exodus+21?translation=kjv",              37),
    ("Exodus",         22, "Exodus+22?translation=kjv",              30),
    ("Psalms",        140, "Psalms+140?translation=kjv",             14),
    ("Psalms",        142, "Psalms+142?translation=kjv",              8),
    ("Obadiah",         1, "Obadiah+1:1-21?translation=kjv",         21),
    ("Romans",         14, "Romans+14?translation=kjv",              26),
    ("1 Corinthians",   1, "1+Corinthians+1?translation=kjv",        47),
    ("Philemon",        1, "Philemon+1:1-25?translation=kjv",        25),
    ("2 John",          1, "2+John+1:1-13?translation=kjv",          13),
    ("3 John",          1, "3+John+1:1-14?translation=kjv",          14),
    ("Jude",            1, "Jude+1:1-25?translation=kjv",            25),
]


def fetch(url_path: str, retries: int = 5) -> list:
    url = f"{BASE_URL}/{url_path}"
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            data = r.json()
            return [{"verse": v["verse"], "text": v["text"].strip()} for v in data.get("verses", [])]
        except Exception as e:
            wait = 5 * (attempt + 1)
            print(f"    [retry {attempt+1}] {e} (waiting {wait}s)")
            time.sleep(wait)
    return []


def main():
    print(f"Loading {JSON_FILE}...")
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    book_map = {b["name"]: b for b in bible["books"]}

    total = len(FIXES)
    ok = 0
    for i, (book_name, ch_num, url_path, expected) in enumerate(FIXES, 1):
        print(f"[{i}/{total}] {book_name} ch.{ch_num} (expecting {expected} verses)...", end=" ", flush=True)
        verses = fetch(url_path)

        if verses:
            got = len(verses)
            # Write back
            for ch in book_map[book_name]["chapters"]:
                if ch["chapter"] == ch_num:
                    ch["verses"] = verses
                    break
            status = "✓" if got == expected else f"⚠️  got {got}"
            print(f"{status} ({got} verses)")
            ok += 1
        else:
            print("✗ FAILED")

        time.sleep(4)

    print(f"\nSaving to {JSON_FILE}...")
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(bible, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Done — {ok}/{total} fixes applied.")


if __name__ == "__main__":
    main()
