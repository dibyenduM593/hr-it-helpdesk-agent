"""Web server: one page, one route for typed questions, one for spoken ones."""
import base64
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import policies, voice
from app.agent import ask
from app.config import GROQ_API_KEY

log = logging.getLogger("uvicorn.error")
EMPLOYEE_ID = r"^E\d{3}$"
MAX_QUESTION = 1000
MAX_AUDIO_BYTES = 5_000_000


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not GROQ_API_KEY:
        raise RuntimeError("Set GROQ_API_KEY in .env, then start again.")
    log.info("%s policy sections ready", await policies.ingest())
    yield


app = FastAPI(title="HR and IT helpdesk agent", lifespan=lifespan)


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION)
    employee_id: str = Field(pattern=EMPLOYEE_ID)
    session_id: str = Field(min_length=8, max_length=64)


async def safe_ask(question: str, employee_id: str, session_id: str) -> dict:
    try:
        return await ask(question, employee_id, session_id)
    except Exception:
        # If any check fails to run, the employee gets an error, never an unchecked answer.
        log.exception("The agent failed")
        raise HTTPException(503, "The assistant is not available right now. Please try again.")


@app.get("/")
def page():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.post("/api/ask")
async def ask_text(body: Question) -> dict:
    return await safe_ask(body.question, body.employee_id, body.session_id)


@app.post("/api/voice")
async def ask_voice(
    audio: Annotated[UploadFile, File()],
    employee_id: Annotated[str, Form(pattern=EMPLOYEE_ID)],
    session_id: Annotated[str, Form(min_length=8, max_length=64)],
) -> dict:
    recording = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(recording) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long.")
    try:
        question = await voice.speech_to_text(recording)
    except Exception:
        log.exception("Speech to text failed")
        raise HTTPException(503, "I couldn't process the recording. Please try again or type.")
    if not question:
        raise HTTPException(422, "I didn't hear anything. Please try again.")

    # From here a spoken question takes the same path as a typed one, guardrails included.
    result = await safe_ask(question[:MAX_QUESTION], employee_id, session_id)

    try:
        speech = base64.b64encode(await voice.text_to_speech(result["answer"])).decode()
    except Exception:
        log.exception("Text to speech failed")  # the page falls back to the browser's voice
        speech = None
    return {**result, "question": question, "audio": speech}
