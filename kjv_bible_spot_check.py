"""
KJV Random Spot Checker
------------------------
Picks 15 random chapters, then 10 random verses each.
Fetches each verse live from bible-api.com and compares
against our local kjv_bible.json (with \n normalized to spaces).
"""

import json
import time
import random
import requests

JSON_FILE = "kjv_bible.json"
BASE_URL  = "https://bible-api.com"

URL_NAME = {
    "1 Samuel":"1+Samuel","2 Samuel":"2+Samuel","1 Kings":"1+Kings",
    "2 Kings":"2+Kings","1 Chronicles":"1+Chronicles","2 Chronicles":"2+Chronicles",
    "Song of Solomon":"Song+of+Solomon","1 Corinthians":"1+Corinthians",
    "2 Corinthians":"2+Corinthians","1 Thessalonians":"1+Thessalonians",
    "2 Thessalonians":"2+Thessalonians","1 Timothy":"1+Timothy",
    "2 Timothy":"2+Timothy","1 Peter":"1+Peter","2 Peter":"2+Peter",
    "1 John":"1+John","2 John":"2+John","3 John":"3+John",
}

def url_name(book): return URL_NAME.get(book, book.replace(" ", "+"))

def normalize(text): return " ".join(text.split())

def fetch_verse(book, chapter, verse, retries=3):
    url = f"{BASE_URL}/{url_name(book)}+{chapter}:{verse}?translation=kjv"
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=15)
            r.raise_for_status()
            data = r.json()
            verses = data.get("verses", [])
            if verses:
                return normalize(verses[0]["text"])
            return None
        except Exception as e:
            time.sleep(3 * (attempt + 1))
    return None

def main():
    random.seed()  # true random each run

    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    # Build flat list of all (book_name, chapter_obj)
    all_chapters = [
        (book["name"], ch)
        for book in bible["books"]
        for ch in book["chapters"]
        if len(ch["verses"]) >= 3  # need enough verses to sample
    ]

    selected_chapters = random.sample(all_chapters, 15)

    total_checks = 0
    total_pass   = 0
    total_fail   = 0
    failures     = []

    print(f"\n{'='*60}")
    print(f"  KJV Random Spot Check  —  15 chapters × 10 verses")
    print(f"{'='*60}\n")

    for i, (book_name, ch_obj) in enumerate(selected_chapters, 1):
        ch_num = ch_obj["chapter"]
        verses = ch_obj["verses"]

        # Pick up to 10 random verses
        sample_size = min(10, len(verses))
        sampled = random.sample(verses, sample_size)

        ch_pass = 0
        ch_fail = 0

        print(f"[{i:02d}/15] {book_name} ch.{ch_num} ({sample_size} verses sampled)")

        for v in sampled:
            v_num   = v["verse"]
            local   = v["text"]  # already normalized (no \n)
            api_raw = fetch_verse(book_name, ch_num, v_num)

            if api_raw is None:
                print(f"        v{v_num}: ⚠️  API returned nothing")
                ch_fail += 1
                failures.append(f"{book_name} {ch_num}:{v_num} — API returned nothing")
            elif api_raw == local:
                ch_pass += 1
            else:
                # Allow minor differences (trailing punctuation, extra space)
                if api_raw.strip(". \n") == local.strip(". \n"):
                    ch_pass += 1  # close enough
                else:
                    ch_fail += 1
                    failures.append(f"{book_name} {ch_num}:{v_num}")
                    print(f"        v{v_num}: ❌ MISMATCH")
                    print(f"          LOCAL: {local[:80]}")
                    print(f"          API:   {api_raw[:80]}")

            total_checks += 1
            time.sleep(1.2)  # polite rate limit

        total_pass += ch_pass
        total_fail += ch_fail
        status = "✅" if ch_fail == 0 else f"⚠️  {ch_fail} mismatch(es)"
        print(f"        → {ch_pass}/{sample_size} match  {status}\n")

    print(f"{'='*60}")
    print(f"  FINAL RESULT")
    print(f"{'='*60}")
    print(f"  Chapters checked: 15")
    print(f"  Verses checked:   {total_checks}")
    print(f"  Passed:           {total_pass}")
    print(f"  Failed:           {total_fail}")
    if failures:
        print(f"\n  Mismatches:")
        for f in failures:
            print(f"    - {f}")
    else:
        print(f"\n  ✅ All {total_checks} verse checks passed!")
    print(f"{'='*60}\n")

if __name__ == "__main__":
    main()
