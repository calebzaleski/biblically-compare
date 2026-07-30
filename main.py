import json
import pandas as pd

from model import Bible
import asyncio
from googletrans import Translator

# Load KJV Bible
KJV = Bible("kjv_bible.json")
OT = Bible("hebrew_OT.json")
OT_tagged = Bible("hebrew_OT_tagged.json")


translator = Translator()

# print(KJV.get_verse("genesis", 1, 1))
# print(OT.get_verse("genesis", 1, 1))

def compare(lemma):
    strongs = json.load(open("Strongs_code_glossed.json", encoding="utf-8"))
    return strongs.get(f"H{lemma}")

def translate(book, chapter, verse):
    tagged = OT_tagged.get_verse(book, chapter, verse)
    output = []
    split_lemmas = [int(x["lemma"].strip("abcdefghijklmnopqrstuvwxyz/ ")) for x in tagged]
    for x in split_lemmas:
        out = compare(x)
        output.append(out)
    for x in output:
        print(x["short_gloss"])

print(KJV.get_verse("genesis", 1, 1))
print(OT.get_verse("genesis", 1, 1))
translate("genesis", 1, 1)
