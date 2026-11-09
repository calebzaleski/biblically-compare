import fastapi

from ..services import quiz

router = fastapi.APIRouter()


@router.post("/quiz")
def get_quiz():
    """Generate a quiz payload (quiz.autor_quiz)."""
    payload = quiz.autor_quiz()
    return payload
