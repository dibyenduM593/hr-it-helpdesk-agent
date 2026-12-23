"""Speech to text with Whisper and text to speech with Orpheus, both on Groq."""
import io
import re
import textwrap
import wave

from groq import AsyncGroq

from app.config import GROQ_API_KEY, STT_MODEL, TTS_MODEL, TTS_VOICE

TTS_MAX_CHARS = 200  # Orpheus takes at most 200 characters in one request


async def speech_to_text(audio: bytes) -> str:
    async with AsyncGroq(api_key=GROQ_API_KEY) as client:
        result = await client.audio.transcriptions.create(
            model=STT_MODEL,
            file=("question.wav", audio),
            # An example of the words to expect, so Whisper spells employee ids correctly.
            prompt="How many leave days does E102 have left?",
        )
    return result.text.strip()


def split_for_speech(text: str) -> list[str]:
    """Pieces short enough for Orpheus, cut between sentences where possible."""
    # Source labels are left out because they sound odd aloud.
    text = re.sub(r"\s*\[[\w-]+-policy: [^\]]+\]", "", text)
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        for part in textwrap.wrap(sentence, TTS_MAX_CHARS):
            if pieces and len(pieces[-1]) + 1 + len(part) <= TTS_MAX_CHARS:
                pieces[-1] += " " + part
            else:
                pieces.append(part)
    return pieces


async def text_to_speech(text: str) -> bytes:
    """Returns one WAV file, joined from the pieces."""
    async with AsyncGroq(api_key=GROQ_API_KEY) as client:
        recordings = []
        for piece in split_for_speech(text):
            response = await client.audio.speech.create(
                model=TTS_MODEL, voice=TTS_VOICE, input=piece, response_format="wav"
            )
            recordings.append(await response.read())

    joined = io.BytesIO()
    with wave.open(joined, "wb") as output:
        for number, recording in enumerate(recordings):
            with wave.open(io.BytesIO(recording)) as part:
                if number == 0:
                    output.setparams(part.getparams())
                output.writeframes(part.readframes(part.getnframes()))
    return joined.getvalue()
