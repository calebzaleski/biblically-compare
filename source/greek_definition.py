"""Turn an Abbott-Smith entry from STEPBible's TBESG (column 8, HTML) into structured JSON.

Markup in TBESG:
  __I. __II.        top-level groups (Roman numerals)
  __1. __2.         numbered senses
  __(a) __(i) __(α) sub-senses ('__(with)' is an OCR typo for '__(c)')
  <ref='Mat.5.43'>  verse refs, sometimes nested or broken
  <re>...</re>      trailing notes (SYN., etymology)

Run `python -m source.greek_definition --survey` to parse every entry and print a short summary.
"""
import html
import re
import sys

from .lexicon_common import parse_ref_list, sorted_unique_refs

TAG_RE = re.compile(r"<[^>]+>")
_RE_BLOCK_RE = re.compile(r"<re>(.*?)</re>", re.S)
_REF_TOKEN_RE = re.compile(r"<ref='([^']*)'>|</ref>")
_MARKER_RE = re.compile(r"__\s*(\([^)\s]{1,6}\)|[IVX]+\.|\d+\.?|[α-ω]\.?)")
_PLACEHOLDER_RE = re.compile(r"\x00(\d+)\x00")


def greek_plain_text(raw):
    """Exactly what build_greek_db.py has always stored in word_info.definition."""
    text = TAG_RE.sub(" ", raw)
    return re.sub(r"\s+", " ", text).strip()


def _clean(fragment):
    text = html.unescape(TAG_RE.sub(" ", fragment))
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,;:.)])", r"\1", text)
    text = re.sub(r"([,;:])(?:\s*[,;])+", r"\1", text)      # ", ," / ": ;" left by removed refs
    text = re.sub(r"\(\s*[,;]?\s*\)", "", text)              # "( )" left by removed refs
    text = re.sub(r"\(\s*[,;]\s*", "(", text)                  # "(, al.)" -> "(al.)"
    text = re.sub(r"[:;,]+\.", ".", text)                       # "):." -> ")."
    text = re.sub(r"\s+", " ", text)
    return text.strip(" ,;")


def _sense(label, text="", refs=None):
    return {"label": label, "text": text, "refs": sorted_unique_refs(refs or []), "senses": []}


def _kind(label):
    if re.fullmatch(r"[IVX]+\.", label):
        return "group"
    if re.fullmatch(r"\d+\.?", label):
        return "sense"
    return "sub"


def parse_greek_definition(raw, headline):
    notes = " ".join(_clean(m) for m in _RE_BLOCK_RE.findall(raw)) or None
    body = _RE_BLOCK_RE.sub(" ", raw)

    # Swap every ref element (nested ones included) for a placeholder holding its parsed refs;
    # the ref's own text is dropped, since the refs carry it.
    ref_lists, out, depth, pos = [], [], 0, 0
    for m in _REF_TOKEN_RE.finditer(body):
        if depth == 0:
            out.append(body[pos:m.start()])
        if m.group(1) is not None:
            if depth == 0:  # a link inside another link is a typo in the source; the outer one is right
                ref_lists.append(parse_ref_list(html.unescape(m.group(1))))
                out.append(f"\x00{len(ref_lists) - 1}\x00")
            depth += 1
        elif depth:
            depth -= 1
        pos = m.end()
    if depth == 0:
        out.append(body[pos:])
    body = "".join(out)

    def split(fragment):
        refs = [r for i in _PLACEHOLDER_RE.findall(fragment) for r in ref_lists[int(i)]]
        return _clean(_PLACEHOLDER_RE.sub(" ", fragment)), refs

    pieces = _MARKER_RE.split(body)          # [intro, label, text, label, text, ...]
    intro, intro_refs = split(pieces[0])
    groups = [{"label": None, "title": None, "senses": []}]
    if intro_refs:
        groups[0]["senses"].append(_sense(None, refs=intro_refs))
    current = None
    for label, fragment in zip(pieces[1::2], pieces[2::2]):
        text, refs = split(fragment)
        kind = _kind(label)
        if kind == "group":
            if not groups[-1]["senses"] and groups[-1]["label"] is None and len(groups) == 1:
                groups.pop()
            groups.append({"label": label, "title": text, "senses": []})
            if refs:
                groups[-1]["senses"].append(_sense(None, refs=refs))
            current = None
        elif kind == "sense":
            current = _sense(label if label.endswith(".") else label + ".", text, refs)
            groups[-1]["senses"].append(current)
        else:
            label = "(c)" if label == "(with)" else label
            sub = _sense(label, text, refs)
            (current["senses"] if current else groups[-1]["senses"]).append(sub)
    return {"headline": headline or None, "intro": intro, "groups": groups, "notes": notes}


def _survey(path):
    entries = raised = refs = unknown = 0
    samples = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < 8 or not re.match(r"^G\d+$", cols[0].strip()):
                continue
            entries += 1
            try:
                d = parse_greek_definition(cols[7], cols[6])
            except Exception as e:  # noqa: BLE001 - survey reports, doesn't stop
                raised += 1
                samples.append(f"{cols[0]} raised {e!r}")
                continue
            stack = [s for g in d["groups"] for s in g["senses"]]
            while stack:
                s = stack.pop()
                stack.extend(s["senses"])
                for r in s["refs"]:
                    refs += 1
                    if r["ref"] is None:
                        unknown += 1
                        if len(samples) < 5:
                            samples.append(f"{cols[0]} unknown ref {r['display']}")
    print(f"entries {entries}, raised {raised}, refs {refs}, refs with no book number {unknown}")
    for s in samples[:5]:
        print("  ", s)


if __name__ == "__main__" and "--survey" in sys.argv:
    import os
    _survey(os.path.join(os.path.dirname(__file__), "Greek",
                         "TBESG - Translators Brief lexicon of Extended Strongs for Greek - STEPBible.org CC BY.txt"))
