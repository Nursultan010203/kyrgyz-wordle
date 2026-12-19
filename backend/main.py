from pathlib import Path
from typing import Literal, Optional

from fastapi import Body, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.daily_word import get_today_date
from backend.game_logic import validate_word
from backend.game_sessions import get_game_state, start_game, submit_guess
from backend.auth import router as auth_router

from fastapi import Body, Depends, FastAPI, HTTPException, Response
from backend.auth import router as auth_router, get_optional_user
from backend.models import User

app = FastAPI(title="Kyrgyzcha Wordle API")

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
FRONTEND_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class StartGameRequest(BaseModel):
    mode: Literal["daily", "random"] = "daily"
    category: Optional[str] = None
    difficulty: Optional[str] = None


class GuessRequest(BaseModel):
    game_id: str
    word: str


class WordValidationRequest(BaseModel):
    word: str


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.get("/api/game/today")
def today_game():
    return {
        "date": str(get_today_date()),
        "word_length": 5,
        "attempts": 6,
        "message": "Бүгүнкү сөздү тап!",
    }


@app.post("/api/validate-word")
def validate_guess(request: WordValidationRequest):
    word = request.word.upper().strip()
    return {
        "word": word,
        "valid": validate_word(word),
    }


@app.post("/api/game/start")
def create_game(request: StartGameRequest = Body(default=StartGameRequest())):
    result = start_game(
        mode=request.mode,
        category=request.category,
        difficulty=request.difficulty,
    )
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.get("/api/game/{game_id}")
def read_game(game_id: str):
    result = get_game_state(game_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@app.post("/api/game/guess")
def make_guess(request: GuessRequest):
    result = submit_guess(request.game_id, request.word)
    if "error" in result:
        status_code = 404 if result["error"] == "Game not found" else 400
        raise HTTPException(status_code=status_code, detail=result["error"])
    return result


@app.get("/auth", include_in_schema=False)
def auth_page():
    return FileResponse(FRONTEND_DIR / "auth.html")

app.include_router(auth_router)


@app.post("/api/game/start")
def create_game(
    request: StartGameRequest = Body(default=StartGameRequest()),
    user: Optional[User] = Depends(get_optional_user),
):
    result = start_game(
        mode=request.mode,
        category=request.category,
        difficulty=request.difficulty,
        user_id=user.id if user else None,
    )
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result