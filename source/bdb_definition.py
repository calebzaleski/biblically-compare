"""Turn a Brown-Driver-Briggs entry from DictBDB.json (HTML) into structured JSON.

Markup in DictBDB.json:
  <p><b>H1254. bara</b></p>   header paragraph (the entry id), dropped
  next <p>                    intro: headword, count, <b>part of speech</b> <b>headline</b>, notes
  <p><b>Qal</b> ...           verb stem -> new group
  <p><b>1</b> ...             numbered sense
  <p><b>a.</b> ...            lettered sub-sense of the last numbered sense
  <p><b>1. a.</b> ...         numbered sense that opens with sub-sense a.
  <a href='bible://Gen.1.1'>  verse ref; the link text may be just '19' (same book/chapter)

Run `python -m source.bdb_definition --survey` to parse every entry and print a short summary.
"""
import html
import json
import re
import sys

from .lexicon_common import BOOK_NUMBERS, sorted_unique_refs

_TAG_RE = re.compile(r"<[^>]+>")
_PARA_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S)   # some are <p style="sub1">
_LEAD_BOLD_RE = re.compile(r"^\s*<b>(.*?)</b>", re.S)
_LINK_RE = re.compile(r"<a href='bible://([^']*)'>.*?</a>", re.S)
_HREF_RE = re.compile(r"^([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)$")
_HEADLINE_RE = re.compile(r"<b>[^<]*</b>\s*<b>([^<]*)</b>")
_PLACEHOLDER_RE = re.compile(r"\x00(\d+)\x00")


def load_bdb(path):
    with open(path, encoding="utf-8") as f:
        return {e["top"]: e["def"] for e in json.load(f) if e["top"] != "DictInfo"}


def _text(fragment):
    text = html.unescape(_TAG_RE.sub(" ", fragment)).replace("‎", " ")
    return re.sub(r"\s+", " ", text).strip()


def bdb_plain_text(raw):
    """Full entry as plain text: same style as today's (600-char) hebrew.db definition."""
    return _text(raw)


def _clean(fragment):
    text = _text(fragment)
    text = re.sub(r"\s+([,;:.)])", r"\1", text)
    text = re.sub(r"([,;:])(?:\s*[,;])+", r"\1", text)
    text = re.sub(r"\(\s*[,;]?\s*\)", "", text)
    text = re.sub(r"\(\s*[,;]\s*", "(", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" ,;")


def _ref(href):
    m = _HREF_RE.match(href)
    if not m:
        return None
    abbr, chapter, verse = m.groups()
    num = BOOK_NUMBERS.get(abbr)
    return {"ref": f"{num}.{chapter}.{verse}" if num else None, "display": f"{abbr} {chapter}:{verse}"}


def _sense(label, text="", refs=None):
    return {"label": label, "text": text, "refs": sorted_unique_refs(refs or []), "senses": []}


def parse_bdb_definition(raw):
    paras = _PARA_RE.findall(raw)
    if paras and re.match(r"^\s*<b>H\d+[a-z]?\.", paras[0]):
        paras = paras[1:]

    def split(fragment):
        refs = []

        def take(m):
            r = _ref(m.group(1))
            if r:
                refs.append(r)
            return " "
        return _clean(_LINK_RE.sub(take, fragment)), refs

    headline = None
    intro_parts, groups = [], [{"label": None, "title": None, "senses": []}]
    current = None          # last numbered sense
    last = None             # last sense of any level, where loose paragraphs go
    for i, para in enumerate(paras):
        if i == 0:
            m = _HEADLINE_RE.search(para)
            headline = html.unescape(m.group(1)).strip() or None if m else None
        lead = _LEAD_BOLD_RE.match(para)
        label = html.unescape(lead.group(1)).strip() if lead else ""
        body = para[lead.end():] if lead else para
        text, refs = split(body)
        if i > 0 and re.fullmatch(r"\d+\.?", label):
            current = last = _sense(label.rstrip(".") + ".", text, refs)
            groups[-1]["senses"].append(current)
        elif i > 0 and re.fullmatch(r"\d+\.\s*[a-z]\.", label):
            num, letter = label.split(".", 1)
            current = _sense(num + ".")
            last = _sense(letter.strip(), text, refs)
            current["senses"].append(last)
            groups[-1]["senses"].append(current)
        elif i > 0 and re.fullmatch(r"[a-z]\.?", label):
            last = _sense(label.rstrip(".") + ".", text, refs)
            (current["senses"] if current else groups[-1]["senses"]).append(last)
        elif i > 0 and label and not re.search(r"\d", label) and len(label) <= 20:
            if len(groups) == 1 and not groups[0]["senses"]:
                groups.pop()
            roman = re.fullmatch(r"[IVX]+\.?", label)
            groups.append({"label": label.rstrip(".") + "." if roman else None,
                           "title": None if roman else label, "senses": []})
            current = None
            last = _sense(None, text, refs) if (text or refs) else None
            if last:
                groups[-1]["senses"].append(last)
        else:
            full_text, refs = split(para)
            if last is None:
                intro_parts.append(full_text)
                if refs:
                    last_intro = groups[-1]["senses"]
                    if last_intro and last_intro[0]["label"] is None:
                        last_intro[0]["refs"] = sorted_unique_refs(last_intro[0]["refs"] + refs)
                    else:
                        last_intro.insert(0, _sense(None, refs=refs))
            else:
                last["text"] = (last["text"] + " " + full_text).strip()
                last["refs"] = sorted_unique_refs(last["refs"] + refs)
    return {"headline": headline, "intro": " ".join(p for p in intro_parts if p),
            "groups": groups, "notes": None}


def _survey(path):
    entries = raised = refs = unknown = no_senses = 0
    samples = []
    for key, raw in load_bdb(path).items():
        entries += 1
        try:
            d = parse_bdb_definition(raw)
        except Exception as e:  # noqa: BLE001 - survey reports, doesn't stop
            raised += 1
            samples.append(f"{key} raised {e!r}")
            continue
        stack = [s for g in d["groups"] for s in g["senses"]]
        if not any(s["label"] for s in stack):
            no_senses += 1
        while stack:
            s = stack.pop()
            stack.extend(s["senses"])
            for r in s["refs"]:
                refs += 1
                if r["ref"] is None:
                    unknown += 1
                    if len(samples) < 5:
                        samples.append(f"{key} unknown ref {r['display']}")
    print(f"entries {entries}, raised {raised}, no numbered senses {no_senses}, refs {refs}, "
          f"refs with no book number {unknown}")
    for s in samples[:5]:
        print("  ", s)


if __name__ == "__main__" and "--survey" in sys.argv:
    import os
    _survey(os.path.join(os.path.dirname(__file__), "Hebrew", "DictBDB.json"))
