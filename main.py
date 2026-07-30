from model import Bible
import asyncio
from googletrans import Translator

# Load KJV Bible
KJV = Bible("kjv_bible.json")
OT = Bible("hebrew_OT.json", lexicon_filepath="clean_lexicon.json", hebrew_mapping_filepath="hebrew_to_strongs.json")


translator = Translator()

async def translate_hebrew(text):
    """Translate Hebrew text to English"""
    result = await translator.translate(text, src_language='he', dest_language='en')
    return result.text


async def translate_OT(book, chapter, verse):
    verse = OT.get_verse(book, chapter, verse)
    words = verse.split()
    results = await asyncio.gather(*[translate_hebrew(word) for word in words])
    print(results)

# Test it
async def demo():
    # Get verse
    verse_text = OT.get_verse("genesis", 1, 1)
    print(f"Genesis 1:1: {verse_text}\n")

    # Get full translation
    translation = await translate_hebrew(verse_text)
    print(f"Translation: {translation}\n")

    # Word-by-word lexicon study (no translation, just definitions)
    print("Word-by-word breakdown:")
    words = verse_text.split()
    for word in words:
        word_info = OT.get_word_definition(word)
        if word_info:
            prefix = f" [prefix: {word_info.get('prefix')}]" if word_info.get('prefix') else ""
            print(f"{word} ({word_info.get('transliteration')}): {word_info.get('definition_summary')[:80]}...{prefix}")
        else:
            print(f"{word}: [not in lexicon]")

asyncio.run(demo())

