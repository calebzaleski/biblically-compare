from sqlalchemy.orm import sessionmaker

from ..database import kjv_engine

TRANSLATIONS = {
    "kjv": {
        "label": "King James Version",
        "engine": kjv_engine,
        "make_session": sessionmaker(bind=kjv_engine),
    },
}


class TranslationNotSupportedError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Translation not supported: {code}")


def resolve(code: str) -> dict:
    entry = TRANSLATIONS.get(code.lower())
    if entry is None:
        raise TranslationNotSupportedError(code)
    return entry


def list_translations() -> list[dict]:
    return [{"code": code, "label": v["label"]} for code, v in TRANSLATIONS.items()]
