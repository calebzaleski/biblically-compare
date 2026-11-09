from app.services import esv

def test_esv_api():
    payload = esv.get_esv("genesis", 1, 1)
    assert len(payload) == 1
    text = payload[0]
    assert text.chapter == 1
    assert text.verse == 1
    assert text.text == "In the beginning, God created the heavens and the earth."

def test_esv_verse():
    payload2 = esv.get_verse("jude", 2, 12)
    assert len(payload2) == 1
    text2 = payload2[0]
    assert text2.chapter == 2
    assert text2.verse == 12
    assert text2.text == 'These are hidden reefs at your love feasts, as they feast with you without fear, shepherds feeding themselves; waterless clouds, swept along by winds; fruitless trees in late autumn, twice dead, uprooted;'


def test_esv_verses():
    payload = esv.get_verses("john", 3, 16, 18)
    assert [(v.chapter, v.verse, v.text) for v in payload] == [
        (3, 16, '“For God so loved the world, that he gave his only Son, that whoever believes in him should not perish but have eternal life.'),
        (3, 17, 'For God did not send his Son into the world to condemn the world, but in order that the world might be saved through him.'),
        (3, 18, 'Whoever believes in him is not condemned, but whoever does not believe is condemned already, because he has not believed in the name of the only Son of God.'),
    ]


def test_esv_chapter():
    payload = esv.get_chapter("psalm", 117)
    assert [(v.chapter, v.verse, v.text) for v in payload] == [
        (117, 1, 'Praise the LORD, all nations!\n        Extol him, all peoples!'),
        (117, 2, 'For great is his steadfast love toward us,\n        and the faithfulness of the LORD endures forever.\n    Praise the LORD!'),
    ]


def test_esv_search():
    rows = esv.search("Melchizedek")
    assert rows == [
        {'book': 'Genesis', 'chapter': 14, 'verse': 18, 'text': 'And Melchizedek king of Salem brought out bread and wine. (He was priest of God Most High.)'},
        {'book': 'Psalms', 'chapter': 110, 'verse': 4, 'text': 'The LORD has sworn and will not change his mind, “You are a priest forever after the order of Melchizedek.”'},
        {'book': 'Hebrews', 'chapter': 5, 'verse': 6, 'text': 'as he says also in another place, “You are a priest forever, after the order of Melchizedek.”'},
        {'book': 'Hebrews', 'chapter': 5, 'verse': 10, 'text': 'being designated by God a high priest after the order of Melchizedek.'},
        {'book': 'Hebrews', 'chapter': 6, 'verse': 20, 'text': 'where Jesus has gone as a forerunner on our behalf, having become a high priest forever after the order of Melchizedek.'},
        {'book': 'Hebrews', 'chapter': 7, 'verse': 1, 'text': 'For this Melchizedek, king of Salem, priest of the Most High God, met Abraham returning from the slaughter of the kings and blessed him,'},
        {'book': 'Hebrews', 'chapter': 7, 'verse': 10, 'text': 'for he was still in the loins of his ancestor when Melchizedek met him.'},
        {'book': 'Hebrews', 'chapter': 7, 'verse': 11, 'text': 'Now if perfection had been attainable through the Levitical priesthood (for under it the people received the law), what further need would there have been for another priest to arise after the order of Melchizedek, rather than one named after the order of Aaron?'},
        {'book': 'Hebrews', 'chapter': 7, 'verse': 15, 'text': 'This becomes even more evident when another priest arises in the likeness of Melchizedek,'},
        {'book': 'Hebrews', 'chapter': 7, 'verse': 17, 'text': 'For it is witnessed of him, “You are a priest forever, after the order of Melchizedek.”'},
    ]
