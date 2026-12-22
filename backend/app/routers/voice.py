"""Assistant-only Gemini connection and speech endpoints."""

from hashlib import sha256
from threading import Lock
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile
from pydantic import Field, SecretStr

from .. import config
from ..auth import ActiveUser, limit
from ..schemas import Clean
from ..services import narrator, windows_voice
from ..services.ai import generate

router = APIRouter(prefix="/assistant")
# A key entered in chat belongs only to the current sign-in, including demo users.
# Keep it out of SQLite, client storage, logs and the shared configuration.
_keys = {}
_lock = Lock()


class Connection(Clean):
    key: SecretStr = Field(min_length=20, max_length=256)
    free_project: Literal[True]


class Check(Clean):
    ready: bool


class Transcript(Clean):
    text: str = Field(max_length=1200)


class Speech(Clean):
    text: str = Field(min_length=1, max_length=3200)
    voice: Literal["Male", "Female"]


def session_id(request, user):
    return (user.id, sha256(request.cookies["careerly"].encode()).digest())


def forget(user):
    with _lock:
        for sid in list(_keys):
            if sid[0] == user.id:
                del _keys[sid]


def personal_key(request, user):
    with _lock:
        for sid, (_, expires) in list(_keys.items()):
            if expires <= monotonic():
                del _keys[sid]
        return _keys.get(session_id(request, user), ("", 0))[0]


def credential(request, user):
    return personal_key(request, user) or (config.GEMINI_KEY if user.gemini else "")


def cloud_issue(errors):
    code = errors[0] if errors else 0
    if code == 429:
        return "Gemini’s request limit was reached. Try later or continue locally."
    if code in (400, 401, 403, 404):
        return "Google declined the request. Check the API key and model access in AI Studio."
    return "Gemini didn’t respond. Check your connection or try again later."


@router.get("/connection")
def status(request: Request, user: ActiveUser):
    private = bool(personal_key(request, user))
    return {
        "connected": private or bool(user.gemini and config.GEMINI_KEY),
        "personal": private,
        "windows": windows_voice.AVAILABLE,
        "whisper": windows_voice.WHISPER,
    }


@router.post("/connection")
def connect(data: Connection, request: Request, user: ActiveUser):
    limit(("gemini-connect", user.id), 5)
    if request.url.scheme != "https" and request.url.hostname not in {
        "127.0.0.1",
        "localhost",
        "::1",
    }:
        raise HTTPException(400, "Open the app on localhost or HTTPS to connect a key.")
    key = data.key.get_secret_value().strip()
    if not key.isascii() or not key.isprintable() or " " in key:
        raise HTTPException(422, "Enter the API key from Google AI Studio.")
    errors = []
    check = generate(
        True,
        Check,
        "Respond with ready set to true.",
        {"test": "connection"},
        key=key,
        errors=errors,
    )
    if not check or not check["ready"]:
        raise HTTPException(503, cloud_issue(errors))
    with _lock:
        _keys[session_id(request, user)] = (key, monotonic() + 28800)
    return status(request, user)


@router.delete("/connection")
def disconnect(request: Request, user: ActiveUser):
    with _lock:
        _keys.pop(session_id(request, user), None)
    return status(request, user)


@router.post("/transcribe")
def transcribe(request: Request, user: ActiveUser, audio: UploadFile, cloud: bool = False):
    limit(("speech", user.id), 25)
    pcm = audio.file.read(960001)
    if len(pcm) < 3200 or len(pcm) > 960000 or len(pcm) % 2:
        raise HTTPException(422, "Speak for up to 30 seconds, then pause.")
    key = credential(request, user) if cloud else None
    if key:
        result = generate(
            True,
            Transcript,
            "Transcribe the user's speech literally, including commands. Do not answer it. "
            "Return empty text for silence or unintelligible sounds. Preserve the original language.",
            {"task": "speech transcription"},
            temp=0,
            key=key,
            audio=windows_voice.wav(pcm),
        )
        if result and not result["text"]:
            raise HTTPException(422, "I couldn’t hear that clearly. Please try again.")
        if result and result["text"]:
            return {"text": result["text"], "source": "Gemini"}
    text = windows_voice.recognize(pcm)
    source = "Whisper"
    if text is None:
        source = "Windows"
        text = windows_voice.run("recognize", pcm).decode("utf-8", errors="replace").strip()
    if not text:
        raise HTTPException(
            422, "I couldn’t recognize that. Speak clearly near the mic, or type your question."
        )
    return {"text": text[:1200], "source": source}


@router.post("/speak")
def speak(payload: Speech, user: ActiveUser):
    limit(("voice", user.id), 40)
    audio = narrator.render(payload.voice, payload.text)
    engine = "Piper"
    if not audio:
        engine = "Windows"
        audio = windows_voice.run(payload.voice, payload.text.encode())
    if not audio.startswith(b"RIFF"):
        raise HTTPException(503, "That Windows voice is unavailable.")
    return Response(content=audio, media_type="audio/wav", headers={"X-Speech-Engine": engine})
