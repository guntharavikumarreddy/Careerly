"""On-device neural voices shared by interview questions and assistant replies."""

import io
import logging
import re
import wave
from functools import lru_cache
from pathlib import Path
from threading import Lock

DIRECTORY = Path(__file__).resolve().parents[2] / "voices"
MODELS = {"Male": "ryan", "Female": "ljspeech"}
LOCK = Lock()


def spoken(text):
    text = re.sub(r"https?://\S+", "the link on screen", text)
    text = re.sub(r"(?<=\d)%", " percent", text)
    text = re.sub(r"(?<=\w)\s*&\s*(?=\w)", " and ", text)
    text = re.sub(r"[•·|]| +[–—-] +", ", ", text)
    text = re.sub(r"[*_#\x60]+", " ", text.replace("C#", "C sharp").replace("C++", "C plus plus"))
    text = re.sub(
        r"\b(AWS|ETL|SQL|API|AI|ML|UI|UX|NLP|HTML|CSS|HR|CV|PDF|GCP|LLM|ATS|JS)(s?)\b",
        lambda m: " ".join(m[1]) + m[2],
        text,
    )
    text = re.sub(r"\b(Node|React|Next)\.js\b", r"\1 J S", text, flags=re.I)
    return " ".join(text.split())


@lru_cache(maxsize=2)
def model(name):
    from piper_tts import PiperVoice

    return PiperVoice.load(DIRECTORY / (name + ".onnx"))


def warm_up():
    for voice in ("Female", "Male"):
        render(voice, "Hello.")


def render(voice, text):
    try:
        from piper_tts import SynthesisConfig

        config = SynthesisConfig(
            length_scale=1.08 if voice == "Male" else 1.0,
            noise_scale=0.5,
            noise_w_scale=0.32,
            sentence_silence=0.09,
        )
        buf = io.BytesIO()
        with LOCK, wave.open(buf, "wb") as output:
            model(MODELS[voice]).synthesize_wav(spoken(text), output, syn_config=config)
        return buf.getvalue()
    except Exception as error:
        logging.getLogger("uvicorn.error").warning(
            "Neural voice unavailable (%s)", type(error).__name__
        )
        return b""
