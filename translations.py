import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

DATA_DIR = os.environ.get("DATA_DIR", ".")

kjv_engine = create_engine(f"sqlite:///{os.path.join(DATA_DIR, 'kjv.db')}")

TRANSLATIONS = {
    "kjv": {
        "label": "King James Version",
        "engine": kjv_engine,
        "session": sessionmaker(bind=kjv_engine)(),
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
