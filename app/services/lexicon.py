"""One dictionary entry by id, for POST /lexicon. 'AS:' ids live in greek.db, 'BDB:' in hebrew.db."""
import json

from .. import database, schema
from ..model import Lexicon

SESSION_BY_SOURCE = {"AS": database.Greek, "BDB": database.Hebrew}


def get_entry(entry_id: str) -> schema.LexiconEntry | None:
    source = entry_id.split(":", 1)[0] if ":" in entry_id else None
    if source not in SESSION_BY_SOURCE:
        return None
    with SESSION_BY_SOURCE[source]() as session:
        row = session.get(Lexicon, entry_id)
        if row is None:
            return None
        return schema.LexiconEntry(
            id=row.id, source=row.source, entry=row.entry, headword=row.headword, definition=row.definition,
            definition_json=json.loads(row.definition_json) if row.definition_json else None,
        )
