import fastapi

from .. import schema
from ..services import translations

router = fastapi.APIRouter()


@router.post("/translations", response_model=list[schema.TranslationInfo])
def get_translations():
    """List local-db translations (translations.TRANSLATIONS)."""
    return translations.list_translations()
