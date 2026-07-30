import json
import re
import unicodedata

def remove_hebrew_diacritics(hebrew_text):
    """Remove vowel points and accents from Hebrew text"""
    # Hebrew diacritics are in the range U+0591 to U+05C7
    return ''.join(c for c in hebrew_text if not ('֑' <= c <= 'ׇ'))

def strip_hebrew_prefixes(word):
    """Strip common Hebrew prefixes and return (stripped_word, prefix)"""
    # Common prefixes: ה (the), ו (and), ל (to), כ (like/as), ב (in)
    # These can attach to words
    prefixes = ['וה', 'וו', 'ול', 'וכ', 'וב', 'ה', 'ו', 'ל', 'כ', 'ב']

    for prefix in prefixes:
        if word.startswith(prefix) and len(word) > len(prefix) + 1:
            return word[len(prefix):], prefix

    return word, ''

class Bible:
    def __init__(self, filepath, lexicon_filepath=None, hebrew_mapping_filepath=None):
        with open(filepath) as f:
            data = json.load(f)
        self.books = {}
        for book in data["books"]:
            self.books[book["name"].lower()] = Book(book)

        # Load lexicon for word study
        self.lexicon = {}
        self.hebrew_to_strongs = {}
        if lexicon_filepath:
            with open(lexicon_filepath) as f:
                self.lexicon = json.load(f)
        if hebrew_mapping_filepath:
            with open(hebrew_mapping_filepath) as f:
                self.hebrew_to_strongs = json.load(f)

    def get_verse(self, book, chapter, verse):
        return self.books[book][int(chapter)][int(verse)]

    def get_word_definition(self, hebrew_word_or_strongs):
        """Look up a word definition by Hebrew word or Strong's number"""
        if not self.lexicon:
            return None

        # If it's a Hebrew word, convert to Strong's number first
        if hebrew_word_or_strongs.startswith('H'):
            # It's a Strong's number
            return self.lexicon.get(hebrew_word_or_strongs)
        else:
            # It's a Hebrew word, try lookup with prefixes stripped
            normalized_word = remove_hebrew_diacritics(hebrew_word_or_strongs)

            # Try direct lookup first
            strongs = self.hebrew_to_strongs.get(normalized_word)
            if strongs:
                return self.lexicon.get(strongs)

            # Try after stripping prefixes
            root_word, prefix = strip_hebrew_prefixes(normalized_word)
            strongs = self.hebrew_to_strongs.get(root_word)
            if strongs:
                result = self.lexicon.get(strongs)
                if result and prefix:
                    # Add prefix info to result
                    result = dict(result)
                    result['prefix'] = prefix
                return result

        return None

    def __getitem__(self, book):
        return self.books[book]


class Book:
    def __init__(self, data):
        self.name = data["name"]
        self.testament = data.get("testament")
        self.chapters = {}
        for chapter_obj in data["chapters"]:
            ch = chapter_obj["chapter"]
            self.chapters[ch] = {}
            for verse in chapter_obj["verses"]:
                self.chapters[ch][verse["verse"]] = verse["text"]

    def __getitem__(self, chapter):
        return self.chapters[chapter]
