import json
import re
from html.parser import HTMLParser

def remove_hebrew_diacritics(hebrew_text):
    """Remove vowel points and accents from Hebrew text"""
    return ''.join(c for c in hebrew_text if not ('֑' <= c <= 'ׇ'))

class HTMLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []

    def handle_data(self, data):
        self.text.append(data)

    def get_data(self):
        return ''.join(self.text).strip()

def strip_html(html):
    """Remove HTML tags and clean up text"""
    s = HTMLStripper()
    s.feed(html)
    text = s.get_data()
    # Clean up extra whitespace
    text = re.sub(r'\s+', ' ', text)
    return text

def extract_word_info(strongs_num, html_def):
    """Extract key info from HTML definition"""
    clean_text = strip_html(html_def)

    # Extract Strong's number and transliteration
    match = re.match(r'([H|G]\d+)\.\s*(\S+)', clean_text)
    if not match:
        return None

    transliteration = match.group(2)

    # Extract Hebrew word - just use first one from font tag
    hebrew_match = re.search(r'<font[^>]*>([א-ת֐-׿]+)</font>', html_def)
    hebrew_word = hebrew_match.group(1) if hebrew_match else None

    # Get first 300 chars of definition as summary
    summary = clean_text[:300]

    return {
        "strongs": strongs_num,
        "transliteration": transliteration,
        "hebrew": hebrew_word,
        "definition_summary": summary
    }

def build_clean_lexicon():
    """Convert dictBDB.json to a cleaner format"""

    print("Loading dictBDB.json...")
    with open('dictBDB.json', 'r', encoding='utf-8') as f:
        data = json.load(f)

    clean_lexicon = {}
    hebrew_to_strongs = {}  # Hebrew word -> Strong's number mapping
    skipped = 0

    print(f"Processing {len(data)} entries...")
    for i, entry in enumerate(data):
        if i % 1000 == 0:
            print(f"  {i}/{len(data)}")

        strongs = entry.get('top')
        definition = entry.get('def', '')

        # Skip metadata entries
        if strongs in ['DictInfo', 'SourceInfo', 'Copyright']:
            continue

        # Extract info
        info = extract_word_info(strongs, definition)
        if info:
            clean_lexicon[strongs] = info
            # Create reverse mapping if Hebrew word found (normalized, without diacritics)
            if info.get('hebrew'):
                normalized = remove_hebrew_diacritics(info['hebrew'])
                hebrew_to_strongs[normalized] = strongs
        else:
            skipped += 1

    print(f"Skipped {skipped} entries")
    print(f"Created clean lexicon with {len(clean_lexicon)} entries")
    print(f"Created Hebrew-to-Strong's mappings for {len(hebrew_to_strongs)} words")

    # Save both versions
    print("Saving clean_lexicon.json...")
    with open('clean_lexicon.json', 'w', encoding='utf-8') as f:
        json.dump(clean_lexicon, f, ensure_ascii=False, indent=2)

    print("Saving hebrew_to_strongs.json...")
    with open('hebrew_to_strongs.json', 'w', encoding='utf-8') as f:
        json.dump(hebrew_to_strongs, f, ensure_ascii=False, indent=2)

    print("Done!")

    # Show sample
    sample_key = [k for k in clean_lexicon.keys() if k.startswith('H')][0]
    print(f"\nSample entry ({sample_key}):")
    print(json.dumps(clean_lexicon[sample_key], ensure_ascii=False, indent=2))

if __name__ == '__main__':
    build_clean_lexicon()