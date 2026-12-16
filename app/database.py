"""Every database connection the API uses. In prod the .db files are mounted at DATA_DIR."""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()
DATA_DIR = os.environ.get("DATA_DIR", ".")


def _engine(filename):
    return create_engine(f"sqlite:///{os.path.join(DATA_DIR, filename)}")


hebrew_engine = _engine("hebrew.db")
greek_engine = _engine("greek.db")
kjv_engine = _engine("kjv.db")

# Session makers for the original-language dbs (Hebrew OT / Greek NT). Open one per request
# with `with database.Hebrew() as hebrew:` so it closes when the request ends.
Hebrew = sessionmaker(bind=hebrew_engine)
Greek = sessionmaker(bind=greek_engine)
