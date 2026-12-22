import { useEffect, useState, useRef } from "react";
import { captureQuestion } from "./microphone";

// Mic recognition and playback are mutually exclusive. A generation number also
// invalidates late browser events after Stop, closing the chat or changing tabs.
export function useCareerlyVoice(onQuestion, connection) {
  const recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  const playback = Boolean(synth && window.SpeechSynthesisUtterance);
  const [voices, setVoices] = useState([]),
    [voice, setVoice] = useState(() => localStorage.getItem("careerly-speaker") || "Female"),
    [rate, setRate] = useState(() => Number(localStorage.getItem("careerly-rate")) || 1);
  useEffect(() => {
    localStorage.setItem("careerly-speaker", voice);
    localStorage.setItem("careerly-rate", String(rate));
  }, [voice, rate]);
  const [auto, setAuto] = useState(false),
    [loop, setLoop] = useState(false);
  const [playing, setPlaying] = useState(null),
    [listening, setListening] = useState(false);
  const [heard, setHeard] = useState(""),
    [issue, warn] = useState("");
  const session = useRef({ version: 0, reader: null, mic: null, timer: null, loop: false });
  const latest = useRef();
  latest.current = { onQuestion, listen };
  const gender = ["Male", "Female"].includes(voice) ? voice : null;
  const known =
    gender === "Male"
      ? /\b(david|mark|guy|ryan|george|daniel|alex|ravi|james|aaron|fred)\b/i
      : /\b(zira|jenny|aria|hazel|samantha|susan|veena|heera|sonia|ava|karen)\b/i;
  const selected = gender
    ? voices.find((v) => known.test(v.name))
    : voices.find((v) => v.voiceURI === voice);
  const language =
    selected?.lang || (navigator.language?.startsWith("en") ? navigator.language : "en-US");

  function reset() {
    const s = session.current;
    s.version++;
    clearTimeout(s.timer);
    s.task?.abort();
    s.task = null;
    s.finish = null;
    if (s.audio) {
      s.audio.pause();
      URL.revokeObjectURL(s.audio.src);
      s.audio = null;
    }
    const old = s.mic;
    s.mic = null;
    if (old) old.abort();
    if (s.reader) synth?.cancel();
    s.reader = null;
    setPlaying(null);
    setListening(false);
    setHeard("");
  }
  function stop(message = "") {
    reset();
    session.current.loop = false;
    setLoop(false);
    warn(message);
  }
  useEffect(() => {
    function refreshVoiceList() {
      setVoices(synth?.getVoices?.().filter((v) => /^en[-_]/i.test(v.lang)) || []);
    }
    function inactive() {
      if (document.hidden) stop();
    }
    refreshVoiceList();
    synth?.addEventListener?.("voiceschanged", refreshVoiceList);
    document.addEventListener("visibilitychange", inactive);
    window.addEventListener("pagehide", inactive);
    return () => {
      stop();
      synth?.removeEventListener?.("voiceschanged", refreshVoiceList);
      document.removeEventListener("visibilitychange", inactive);
      window.removeEventListener("pagehide", inactive);
    };
  }, []);

  function speak(text, id, version) {
    const s = session.current;
    if (version !== undefined && s.version !== version) return;
    if (!playback && !connection.windows && !gender) {
      stop("Speech playback isn’t available in this browser. You can read the reply here.");
      return;
    }
    if (document.hidden) {
      stop();
      return;
    }
    reset();
    warn("");
    const token = s.version;
    const complete = () => {
      if (token !== s.version) return;
      s.reader = null;
      setPlaying(null);
      if (s.loop) s.timer = setTimeout(() => latest.current.listen(true), 850);
    };
    async function neuralPlayback() {
      const task = new AbortController();
      s.task = task;
      try {
        const response = await fetch("/api/assistant/speak", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ voice: gender || "Female", text: text.slice(0, 3200) }),
          signal: task.signal,
        });
        if (!response.ok) throw Error();
        if (token !== s.version) return;
        if (response.headers.get("X-Speech-Engine") === "Windows")
          warn("Using the backup Windows voice.");
        const blob = await response.blob();
        if (token !== s.version) return;
        const player = new Audio(URL.createObjectURL(blob));
        s.audio = player;
        player.playbackRate = rate;
        player.onended = () => {
          URL.revokeObjectURL(player.src);
          if (token === s.version) {
            s.audio = null;
            complete();
          }
        };
        player.onerror = () => {
          if (token === s.version) stop("Audio playback failed. Check your browser sound settings.");
        };
        await player.play();
      } catch {
        if (token === s.version)
          stop("I couldn’t play this voice. Allow sound or choose a device voice in settings.");
      }
    }
    // Short phrases keep long generated documents playable across speech engines.
    const chunks =
      text
        .replace(/\s+/g, " ")
        .trim()
        .match(/.{1,180}(?:[.!?](?= )|(?= )|$)|\S+/g) || [];
    setPlaying(id);
    if ((gender && connection.windows) || !playback) {
      neuralPlayback();
      return;
    }
    function next() {
      if (token !== s.version) return;
      if (!chunks.length) {
        complete();
        return;
      }
      try {
        const utterance = new SpeechSynthesisUtterance(chunks.shift().trim());
        s.reader = utterance;
        utterance.lang = language;
        utterance.rate = rate;
        if (selected) utterance.voice = selected;
        utterance.onend = next;
        utterance.onerror = () => {
          if (token !== s.version) return;
          if (connection.windows) neuralPlayback();
          else stop("I couldn’t play that reply. Try a different voice or read the text here.");
        };
        synth.speak(utterance);
      } catch {
        stop("Speech playback couldn’t start. Try another voice.");
      }
    }
    next();
  }

  function listen(continuous = false) {
    const capture = !!(
      navigator.mediaDevices?.getUserMedia &&
      window.AudioWorkletNode &&
      window.AudioContext &&
      (connection.windows || connection.connected)
    );
    if (!recognition && !capture) {
      stop(
        "Voice input is unavailable here. Type a message or try Chrome or Edge with microphone access.",
      );
      return;
    }
    if (continuous && !playback && !connection.windows) {
      stop("Voice mode needs speech playback. You can still use the microphone for one question.");
      return;
    }
    if (document.hidden) {
      stop();
      return;
    }
    reset();
    warn("");
    const s = session.current;
    s.loop = continuous;
    setLoop(continuous);
    const version = s.version;
    function submit(finalText) {
      if (s.version !== version) return;
      s.finish = null;
      setListening(false);
      setHeard("");
      if (!finalText) {
        stop("I didn’t hear a question. Try again.");
        return;
      }
      if (
        !connection.dictation &&
        /^(?:(?:hey )?careerly[,.]? )?(?:stop(?: listening)?|end voice mode|cancel|quit|goodbye|bye)[.!?]?$/i.test(
          finalText,
        )
      ) {
        stop();
        return;
      }
      latest.current.onQuestion(finalText, version, continuous);
    }
    if (capture) {
      const task = new AbortController();
      s.task = task;
      setListening(true);
      setHeard("Starting microphone…");
      captureQuestion(
        task.signal,
        connection.connected,
        (text) => {
          if (version === s.version) setHeard(text);
        },
        (done) => {
          s.finish = done;
        },
      )
        .then(submit)
        .catch((error) => {
          if (version !== s.version) return;
          if (error.name === "NotAllowedError")
            stop(
              "Microphone permission was denied. Allow it in the browser and Windows privacy settings.",
            );
          else if (error.name === "NotFoundError" || error.name === "NotReadableError")
            stop("No available microphone. Check your device and close other recording apps.");
          else stop(error.message || "Microphone unavailable. Try typing your question.");
        });
      return;
    }
    try {
      const mic = new recognition();
      s.mic = mic;
      mic.lang = language;
      mic.continuous = false;
      mic.interimResults = true;
      let finalText = "";
      mic.onresult = (event) => {
        if (s.version !== version) return;
        const results = Array.from(event.results);
        setHeard(
          results
            .map((r) => r[0].transcript)
            .join(" ")
            .trim(),
        );
        finalText = results
          .filter((r) => r.isFinal)
          .map((r) => r[0].transcript)
          .join(" ")
          .trim();
      };
      mic.onerror = (event) => {
        if (s.version !== version) return;
        const errors = {
          "not-allowed":
            "Microphone permission was denied. Allow the mic in browser settings or type your question.",
          "service-not-allowed": "Speech recognition is blocked here. You can still type your question.",
          "audio-capture": "No microphone was found. Check your audio device or type a message.",
          "no-speech": "I didn’t hear a question. Try the microphone again.",
          network: "The browser’s speech service couldn’t connect. Try again or type a message.",
        };
        stop(errors[event.error] || "I couldn’t hear you. Try again or type your question.");
      };
      mic.onend = () => {
        if (s.version !== version) return;
        clearTimeout(s.timer);
        s.mic = null;
        submit(finalText);
      };
      setListening(true);
      s.timer = setTimeout(() => {
        if (s.version === version) stop("Listening timed out. Tap the mic to try again.");
      }, 30000);
      mic.start();
    } catch {
      stop("Couldn’t start the microphone. Check browser permissions or type instead.");
    }
  }
  return {
    listen,
    finish: () => session.current.finish?.(),
    canFinish: heard === "Listening…" && !!session.current.finish,
    stop,
    speak,
    issue,
    heard,
    playing,
    listening,
    loop,
    voices,
    voice,
    setVoice,
    rate,
    setRate,
    auto,
    setAuto,
    playback,
    version: () => session.current.version,
  };
}
