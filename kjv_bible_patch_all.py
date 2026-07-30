"""
KJV Bible Full Patcher
----------------------
Scans kjv_bible.json for ALL empty chapters and re-fetches them.
Uses a 4s delay between requests to stay under the rate limit.

Usage:
    /tmp/kjv_venv/bin/python3 kjv_bible_patch_all.py
"""

import json
import time
import requests

BASE_URL  = "https://bible-api.com"
JSON_FILE = "kjv_bible.json"

# URL encoding map for multi-word book names
URL_NAME = {
    "1 Samuel": "1+Samuel", "2 Samuel": "2+Samuel",
    "1 Kings": "1+Kings", "2 Kings": "2+Kings",
    "1 Chronicles": "1+Chronicles", "2 Chronicles": "2+Chronicles",
    "Song of Solomon": "Song+of+Solomon",
    "1 Corinthians": "1+Corinthians", "2 Corinthians": "2+Corinthians",
    "1 Thessalonians": "1+Thessalonians", "2 Thessalonians": "2+Thessalonians",
    "1 Timothy": "1+Timothy", "2 Timothy": "2+Timothy",
    "1 Peter": "1+Peter", "2 Peter": "2+Peter",
    "1 John": "1+John", "2 John": "2+John", "3 John": "3+John",
}


def url_name(book_name: str) -> str:
    return URL_NAME.get(book_name, book_name.replace(" ", "+"))


def fetch_chapter(book_name: str, chapter: int, retries: int = 5) -> list:
    url = f"{BASE_URL}/{url_name(book_name)}+{chapter}?translation=kjv"
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            data = r.json()
            return [{"verse": v["verse"], "text": v["text"].strip()} for v in data.get("verses", [])]
        except Exception as e:
            wait = 5 * (attempt + 1)
            print(f"    [retry {attempt+1}/{retries}] — {e} (waiting {wait}s)")
            time.sleep(wait)
    return []


def main():
    print(f"Loading {JSON_FILE}...")
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        bible = json.load(f)

    # Find all empty chapters
    empty = []
    for book in bible["books"]:
        for ch in book["chapters"]:
            if len(ch["verses"]) == 0:
                empty.append((book["name"], ch["chapter"]))

    total = len(empty)
    print(f"Found {total} empty chapters to patch.\n")

    if total == 0:
        print("Nothing to do!")
        return

    patched = 0
    failed = []

    for i, (book_name, chapter_num) in enumerate(empty, 1):
        print(f"[{i}/{total}] {book_name} ch.{chapter_num}...", end=" ", flush=True)
        verses = fetch_chapter(book_name, chapter_num)

        if verses:
            # Write back into the bible structure
            for book in bible["books"]:
                if book["name"] == book_name:
                    for ch in book["chapters"]:
                        if ch["chapter"] == chapter_num:
                            ch["verses"] = verses
                            break
                    break
            print(f"✓ ({len(verses)} verses)")
            patched += 1
        else:
            print("✗ FAILED")
            failed.append(f"{book_name} ch.{chapter_num}")

        # Save progress every 20 patches so we don't lose work
        if i % 20 == 0:
            with open(JSON_FILE, "w", encoding="utf-8") as f:
                json.dump(bible, f, indent=2, ensure_ascii=False)
            print(f"  [checkpoint saved at {i}/{total}]")

        time.sleep(4.0)  # 4s delay — well under rate limit

    # Final save
    print(f"\nSaving final result to {JSON_FILE}...")
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(bible, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*40}")
    print(f"  Patched: {patched}/{total}")
    if failed:
        print(f"  Still failed ({len(failed)}):")
        for f in failed:
            print(f"    - {f}")
    else:
        print("  All chapters patched successfully!")
    print(f"{'='*40}")


if __name__ == "__main__":
    main()
