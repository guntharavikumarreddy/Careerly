"""Windows speech support for browsers without a working network recognizer.

Audio only crosses this boundary as PCM or a WAV file in memory. The script is
fixed, with all caller input passed as data on stdin and never evaluated.
"""

import io
import os
import subprocess
import sys
import wave
from pathlib import Path
from threading import BoundedSemaphore

AVAILABLE = sys.platform == "win32"
ENGINE = Path(__file__).resolve().parents[2] / "speech"
MODEL = ENGINE / "base.en.bin"
CLI = ENGINE / "whisper-cli.exe"
WHISPER = AVAILABLE and MODEL.is_file() and CLI.is_file()
_INFERENCE = BoundedSemaphore(1)


def recognize(pcm):
    if not WHISPER:
        return None
    import numpy as np
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
    samples -= samples.mean()
    if np.sqrt(np.mean(samples**2)) < 25:
        return ""
    samples *= min(8, 27000 / max(1, np.max(np.abs(samples))))
    with _INFERENCE:
        try:
            result = subprocess.run(
                [str(CLI), "-m", str(MODEL), "-nt", "-np", "-otxt", "-of", "-", "-f", "-"],
                cwd=ENGINE, input=wav(samples.astype("<i2").tobytes()), capture_output=True,
                timeout=24, creationflags=subprocess.CREATE_NO_WINDOW,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
    if result.returncode:
        return None
    text = result.stdout.decode("utf8", errors="replace").strip()
    return "" if text.startswith(("[", "(")) else text
_WORKERS = BoundedSemaphore(3)
_ENGINE = r"""
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech
$source = [Console]::OpenStandardInput()
$buffer = New-Object System.IO.MemoryStream
$source.CopyTo($buffer)
$buffer.Position = 0
$dest = [Console]::OpenStandardOutput()
if ($env:CAREERLY_SPEECH -eq "recognize") {
    $engine = New-Object System.Speech.Recognition.SpeechRecognitionEngine([System.Globalization.CultureInfo]::GetCultureInfo("en-US"))
    try {
        $engine.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
        $format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
        $engine.SetInputToAudioStream($buffer, $format)
        $match = $engine.Recognize()
        if ($match -and $match.Text) {
            $bytes = [Text.Encoding]::UTF8.GetBytes($match.Text)
            $dest.Write($bytes, 0, $bytes.Length)
        }
    } finally { $engine.Dispose() }
} else {
    $voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $result = New-Object System.IO.MemoryStream
    try {
        $choice = $voice.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq "en" -and $_.VoiceInfo.Gender.ToString() -eq $env:CAREERLY_SPEECH } | Select-Object -First 1
        if (!$choice) {throw "Voice unavailable"}
        $voice.SelectVoice($choice.VoiceInfo.Name)
        $voice.SetOutputToWaveStream($result)
        $voice.Speak([Text.Encoding]::UTF8.GetString($buffer.ToArray()))
        $voice.SetOutputToNull()
        $bytes = $result.ToArray()
        $dest.Write($bytes, 0, $bytes.Length)
    } finally { $voice.Dispose() }
}
"""


def run(mode, data):
    if not AVAILABLE or mode not in ("Female", "Male", "recognize") or not _WORKERS.acquire(False):
        return b""
    try:
        root = Path(os.environ["SystemRoot"])
        exe = root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        proc = subprocess.run(
            [str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _ENGINE],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
            env={
                "SystemRoot": str(root),
                "WINDIR": str(root),
                "TEMP": os.getenv("TEMP", ""),
                "TMP": os.getenv("TMP", ""),
                "CAREERLY_SPEECH": mode,
            },
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return proc.stdout if proc.returncode == 0 else b""
    except (OSError, subprocess.TimeoutExpired):
        return b""
    finally:
        _WORKERS.release()


def wav(pcm):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as file:
        file.setparams((1, 2, 16000, 0, "NONE", "NONE"))
        file.writeframes(pcm)
    return buf.getvalue()
