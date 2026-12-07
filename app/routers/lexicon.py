import fastapi

from .. import schema
from ..services import lexicon

router = fastapi.APIRouter()


@router.post("/lexicon", response_model=schema.LexiconEntry)
def get_lexicon_entry(id: str):
    """One dictionary entry by lexicon_id (e.g. AS:G0025, BDB:H1254), loaded when a word is tapped."""
    entry = lexicon.get_entry(id)
    if entry is None:
        raise fastapi.HTTPException(status_code=404, detail="LEXICON_ENTRY_NOT_FOUND")
    return entry
