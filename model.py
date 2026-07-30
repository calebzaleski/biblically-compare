import json


class Bible:
    def __init__(self, filepath):
        with open(filepath, encoding='utf-8') as f:
            data = json.load(f)

        self.translation = data.get('translation', 'Unknown')
        self.books = {}

        for book in data['books']:
            book_name = book['name'].lower()
            self.books[book_name] = {}

            for chapter_obj in book['chapters']:
                chapter_num = chapter_obj['chapter']
                self.books[book_name][chapter_num] = {}

                for verse in chapter_obj['verses']:
                    verse_num = verse['verse']
                    if 'words' in verse:
                        self.books[book_name][chapter_num][verse_num] = verse['words']
                    else:
                        self.books[book_name][chapter_num][verse_num] = verse['text']

    def get_verse(self, book, chapter, verse):
        """Get a verse by book, chapter, and verse number"""
        return self.books[book.lower()][int(chapter)][int(verse)]

    def get_chapter(self, book, chapter):
        """Get all verses in a chapter"""
        return self.books[book.lower()][int(chapter)]

    def get_book(self, book):
        """Get all chapters in a book"""
        return self.books[book.lower()]
